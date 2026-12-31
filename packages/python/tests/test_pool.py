"""Pool mode. Ported from LiteParse packages/python/tests/test_pool_e2e.py; a parse that is too slow is one whose OCR
server never answers, so that no test depends on the speed of the machine."""

import gc
import multiprocessing
import os
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from bloodparse import LiteParse, ParseError, ParseTimeoutError
from bloodparse._engine import Document
from bloodparse._pool import WorkerPool
from conftest import address, processes_of_mac

CFG = dict(quiet=True, ocr_enabled=False, output_format="text")


def test_pool_matches_a_program_of_its_own(sample_pdf):
    expected = LiteParse(**CFG).parse(sample_pdf)
    with LiteParse(**CFG, pool_size=2) as pooled:
        assert pooled.parse(sample_pdf) == expected
        assert pooled.parse(sample_pdf.read_bytes()) == expected


def test_wrong_pool_options():
    with pytest.raises(ValueError, match="pool_size"):
        LiteParse(parse_timeout=5)
    with pytest.raises(ValueError, match="pool_size must be >= 1"):
        LiteParse(pool_size=0)
    with pytest.raises(ValueError, match="parse_timeout must be > 0"):
        LiteParse(pool_size=1, parse_timeout=0)


@pytest.mark.parametrize("as_bytes", [True, False])
def test_timeout_kills_worker_and_pool_recovers(sample_pdf, never_answers, as_bytes):
    options, scan = never_answers
    with LiteParse(**options, pool_size=1, parse_timeout=1) as pooled:
        pooled.warm_up()
        (worker,) = pooled._pool._workers
        with pytest.raises(ParseTimeoutError) as excinfo:
            pooled.parse(scan.read_bytes() if as_bytes else scan)
        assert excinfo.value.timeout == 1
        name = f"<{scan.stat().st_size} bytes>" if as_bytes else str(scan)
        assert excinfo.value.source == name
        assert worker._process.returncode == -signal.SIGKILL
        # The replacement worker must serve subsequent parses.
        assert pooled.parse(sample_pdf).text


def test_parse_error_propagates_from_worker(sample_pdf):
    with LiteParse(**CFG, pool_size=1) as pooled:
        workers = set(pooled._pool._workers)
        with pytest.raises(ParseError):
            pooled.parse(b"%PDF-1.4 not actually a pdf")
        assert pooled.parse(sample_pdf).text
        assert pooled._pool._workers == workers


def test_limits_of_the_program(sample_pdf, never_answers, monkeypatch):
    """What a document takes too much of is an error of its own, and the program goes on."""
    options, scan = never_answers
    monkeypatch.setenv("BLOODPARSE_TIMEOUT", "1")
    with pytest.raises(ParseError, match="takes longer than 1 s"):
        LiteParse(**options).parse(scan)
    with LiteParse(**options, pool_size=1) as pooled:
        workers = set(pooled._pool._workers)
        with pytest.raises(ParseError, match="takes longer than 1 s"):
            pooled.parse(scan)
        assert pooled.parse(sample_pdf).text
        assert pooled._pool._workers == workers
    # a deadline of the caller holds in its place
    with LiteParse(**options, pool_size=1, parse_timeout=2) as pooled:
        with pytest.raises(ParseTimeoutError):
            pooled.parse(scan)


def test_worker_that_dies_is_replaced(sample_pdf, never_answers):
    options, scan = never_answers
    with LiteParse(**options, pool_size=1) as pooled, ThreadPoolExecutor(1) as threads:
        pooled.warm_up()
        (worker,) = pooled._pool._workers
        parse = threads.submit(pooled.parse, scan)
        while pooled._pool._idle:
            time.sleep(0.01)
        worker._process.kill()
        with pytest.raises(ParseError, match=f"died while parsing {scan}: exit status -9"):
            parse.result(timeout=30)
        assert pooled.parse(sample_pdf).text
        # one that dies without work is replaced before anybody notices
        (worker,) = pooled._pool._workers
        worker._process.kill()
        worker._process.wait()
        assert pooled.parse(sample_pdf).text


def test_worker_that_cannot_start_leaves_its_place(sample_pdf, never_answers, monkeypatch):
    options, scan = never_answers
    with LiteParse(**options, pool_size=1, parse_timeout=1) as pooled:
        pooled.warm_up()
        with monkeypatch.context() as patch:
            patch.setattr("bloodparse._engine.PROGRAM", "/nonexistent/bloodparse")
            with pytest.raises(ParseTimeoutError):
                pooled.parse(scan)
            for _ in range(2):
                with pytest.raises(FileNotFoundError):
                    pooled.parse(sample_pdf)
        assert pooled.parse(sample_pdf).text


def test_configuration_that_the_program_refuses(sample_pdf):
    document = Document(str(sample_pdf), b"", str(sample_pdf))
    pool = WorkerPool({"max_pages": "many"}, 1, 5)
    for _ in range(3):
        with pytest.raises(ParseError, match="max_pages"):
            pool.request({"op": "parse"}, document)
    pool.close()


def parse_all(pooled, names, expected):
    """In a forked process: whether every document gives its own text."""
    os._exit(0 if [pooled.parse(name).text for name in names * 10] == expected * 10 else 1)


def test_forked_processes_have_workers_of_their_own(pdfs):
    names = [pdfs / f"{name}.pdf" for name in ("sample", "outline", "page_labels", "filled_acroform")]
    with LiteParse(**CFG, pool_size=2) as pooled:
        expected = [pooled.parse(name).text for name in names]
        fork = multiprocessing.get_context("fork")
        children = [fork.Process(target=parse_all, args=(pooled, names, expected)) for _ in range(4)]
        for child in children:
            child.start()
        assert [pooled.parse(name).text for name in names * 10] == expected * 10
        for child in children:
            child.join(60)
        assert [child.exitcode for child in children] == [0] * 4
        assert pooled.parse(names[0]).text == expected[0]


def go_on(batches):
    try:
        next(batches)
    except ParseError as e:
        os._exit(0 if "before a fork" in str(e) else 1)
    os._exit(2)


def test_batches_stay_with_the_process_that_opened_them(pdfs):
    batches = LiteParse(**CFG).parse_batches(pdfs / "outline.pdf", batch_size=1)
    child = multiprocessing.get_context("fork").Process(target=go_on, args=(batches,))
    child.start()
    child.join(30)
    assert child.exitcode == 0
    assert [batch.start_page for batch in batches] == [1, 2]


def programs_of(caller):
    if sys.platform == "darwin":
        return [pid for pid, (parent, _, name) in processes_of_mac().items() if parent == str(caller) and name == "bloodparse"]
    children = Path(f"/proc/{caller}/task/{caller}/children").read_text().split()
    return [pid for pid in children if Path(f"/proc/{pid}/comm").read_text() == "bloodparse\n"]


def runs(pid):
    if sys.platform == "darwin":
        return processes_of_mac().get(pid, ("", "Z", ""))[1] != "Z"
    try:
        # one that has ended is "Z", and then "X" for a moment while it is removed
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] not in ("Z", "X")
    except (FileNotFoundError, ProcessLookupError):  # the second when it goes while the file is read
        return False


CALLER = """
import os, sys, time
from bloodparse import LiteParse
parser = LiteParse(ocr_server_url=sys.argv[1], quiet=True, pool_size=int(sys.argv[3]) or None)
parser.warm_up()
if sys.argv[4] == "fork" and os.fork() == 0:
    time.sleep(8)
    os._exit(0)
parser.parse(sys.argv[2])
"""


@pytest.mark.parametrize("pool_size, how", [("0", "alone"), ("1", "alone"), ("1", "fork")])
@pytest.mark.parametrize("number", [signal.SIGKILL, signal.SIGTERM])
def test_program_ends_when_its_caller_is_gone(pdfs, pool_size, how, number):
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.settimeout(30)
        command = [sys.executable, "-c", CALLER, address(server), pdfs / "receipt_scan.pdf", pool_size, how]
        caller = subprocess.Popen(command)
        connection, _ = server.accept()  # now the program waits for the text of a page
        with connection:
            (program,) = programs_of(caller.pid)
            assert runs(program)
            caller.send_signal(number)
            caller.wait(10)
            deadline = time.monotonic() + 5
            while runs(program) and time.monotonic() < deadline:
                time.sleep(0.01)
            assert not runs(program)


def test_close_shuts_down_workers(sample_pdf):
    pooled = LiteParse(**CFG, pool_size=2)
    pooled.parse(sample_pdf)
    processes = [worker._process for worker in pooled._pool._workers]
    pooled.close()
    assert pooled._pool._workers == set()
    assert [process.returncode for process in processes] == [0, 0]
    with pytest.raises(ParseError, match="closed"):
        pooled.parse(sample_pdf)
    pooled.close()  # idempotent


def test_dropped_parser_shuts_down_workers(sample_pdf):
    pooled = LiteParse(**CFG, pool_size=1)
    pooled.parse(sample_pdf)
    process = next(iter(pooled._pool._workers))._process
    del pooled
    gc.collect()
    assert process.returncode is not None


def test_many_threads_share_a_pool(sample_pdf, pdfs):
    names = [sample_pdf, pdfs / "outline.pdf", pdfs / "page_labels.pdf"] * 8
    alone = {name: LiteParse(**CFG).parse(name).text for name in set(names)}
    with LiteParse(**CFG, pool_size=3) as pooled, ThreadPoolExecutor(8) as threads:
        results = list(threads.map(pooled.parse, names))
        assert len(pooled._pool._workers) == 3
    assert [result.text for result in results] == [alone[name] for name in names]


def test_close_while_others_wait(never_answers):
    """Whoever waits for a worker is told that the pool is closed; one at work ends by its deadline."""
    options, scan = never_answers
    pooled = LiteParse(**options, pool_size=1, parse_timeout=1)
    pooled.warm_up()
    with ThreadPoolExecutor(3) as threads:
        parses = [threads.submit(pooled.parse, scan) for _ in range(3)]
        while pooled._pool._idle:
            os.sched_yield()
        pooled.close()
        errors = [parse.exception(timeout=30) for parse in parses]
    assert sorted(type(error).__name__ for error in errors) == ["ParseError", "ParseError", "ParseTimeoutError"]
    assert pooled._pool._workers == set()
