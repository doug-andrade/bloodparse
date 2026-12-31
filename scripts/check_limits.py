#!/usr/bin/env python3
"""Checks the limits on time and memory (program/limits.blood) with a page that takes PDFium minutes to draw: `parse`,
`screenshot`, batches, and `serve`, which the packages run. Works on Linux and macOS."""
import json, os, pathlib, signal, struct, subprocess, sys, tempfile, time

from check_draw_guard import BP, made_pdf

LATE = "stopped, as the document takes longer than 1 s (--timeout or BLOODPARSE_TIMEOUT sets the limit)"
FULL = "stopped, as the document needs more than 1 MB of memory (--max-memory or BLOODPARSE_MAX_MEMORY sets the limit)"
PLAIN, ENDLESS = made_pdf(["text"]), made_pdf(["text", "endless"])


def run(arguments, data=None, **variables):
    begin = time.time()
    done = subprocess.run([BP, *arguments], input=data, stdin=subprocess.DEVNULL if data is None else None, capture_output=True,
                          timeout=100, env={**os.environ, **variables})
    return done.returncode, done.stdout.decode(), done.stderr.decode(), time.time() - begin


def check_stopped(found, why):
    code, out, errors, took = found
    assert (code, out, errors) == (1, "", f"Error: {why}\n"), found
    assert took < 5, f"took {took:.1f} s"


class Service:
    def __init__(self, *options, **variables):
        self.process = subprocess.Popen([BP, "serve", *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        env={**os.environ, **variables})

    def ask(self, request, data=b""):
        text = json.dumps(request).encode()
        self.process.stdin.write(struct.pack(">QQ", len(text), len(data)) + text + data)
        self.process.stdin.flush()
        head = self.process.stdout.read(16)
        assert len(head) == 16, "serve ended"
        sizes = struct.unpack(">QQ", head)
        answer = json.loads(self.process.stdout.read(sizes[0]))
        self.process.stdout.read(sizes[1])
        return answer


def check_batch(folder, jobs):
    to = folder / f"out{jobs}"
    code, _, errors, _ = run(["batch-parse", "--jobs", jobs, "--timeout", "1", str(folder / "in"), str(to)])
    assert code == 1 and "2 succeeded, 2 failed" in errors and errors.count("found 4 files") == 1, errors
    for name in ("b", "d"):
        assert errors.count(f"error parsing {folder / 'in' / name}.pdf: {LATE}\n") == 1 and not (to / f"{name}.txt").exists(), errors
    for name in ("a", "c"):
        assert errors.count(f"{name}.pdf →") == 1 and "says line 19" in (to / f"{name}.txt").read_text(), errors


def check_batch_ahead(folder):
    """A batch of so many files reads some at once on Linux, where the memory is that of all of them."""
    into, to = folder / "many", folder / "many_out"
    into.mkdir()
    for i in range(320):
        (into / f"{i:03}.csv").write_text(f"file,{i}\n")
    (into / "005x.pdf").write_bytes(ENDLESS)
    (into / "100.csv").write_text("".join(f"{i},some text,{i * 7},more\n" for i in range(1500000)))
    code, _, errors, _ = run(["batch-parse", "--num-workers", "4", "--timeout", "2", "--max-memory", "60", str(into), str(to)])
    assert code == 1 and "319 succeeded, 2 failed" in errors and errors.count("found 321 files") == 1, errors
    assert errors.count(f"error parsing {into}/005x.pdf: {LATE.replace('1 s', '2 s')}\n") == 1, errors
    assert errors.count(f"error parsing {into}/100.csv: {FULL.replace('1 MB', '60 MB')}\n") == 1, errors
    said = [line.split()[1] for line in errors.split("\n") if " \u2192 " in line]
    assert said == [f"{into}/{i:03}.csv" for i in range(320) if i != 100], errors
    for i in range(320):
        assert (to / f"{i:03}.txt").exists() == (i != 100) and (i == 100 or str(i) in (to / f"{i:03}.txt").read_text()), i


def check_children(folder):
    office = folder / "libreoffice"
    office.write_text("#!/bin/sh\nsleep 20\n")
    office.chmod(0o755)
    (folder / "a.rtf").write_text("{\\rtf1 text}")
    service = Service("--timeout=1", PATH=f"{folder}:{os.environ['PATH']}")
    assert service.ask({"op": "configure", "config": {"office_reader": "libreoffice"}}) == {"result": True}
    counts = []
    for _ in range(4):
        assert service.ask({"op": "parse", "path": str(folder / "a.rtf")}) == {"error": LATE}
        time.sleep(0.5)
        listed = subprocess.run(["ps", "-A", "-o", "ppid=,stat="], capture_output=True, text=True).stdout.split("\n")
        counts.append(sum(line.split()[0] == str(service.process.pid) and "Z" in line.split()[1] for line in listed if line))
    service.process.stdin.close()
    assert service.process.wait(10) == 0
    # those of the last stop may still be there, but no more with each
    assert max(counts[2:]) <= 2, f"dead children after each stop: {counts}"


def main():
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / "in").mkdir()
        for name, data in (("a", PLAIN), ("b", ENDLESS), ("c", PLAIN), ("d", ENDLESS)):
            (folder / "in" / f"{name}.pdf").write_bytes(data)
        path = str(folder / "in" / "b.pdf")
        late, full = ["--timeout", "1"], ["--max-memory", "1"]
        check_stopped(run(["parse", "-q", *late, path]), LATE)
        check_stopped(run(["parse", "-q", *late, "-"], ENDLESS), LATE)
        check_stopped(run(["parse", "-q", *full, path]), FULL)
        check_stopped(run(["screenshot", "-q", *late, "-o", str(folder / "shots"), path]), LATE)
        assert list((folder / "shots").iterdir()) == []
        print("ok   parse and screenshot")
        check_stopped(run(["parse", "-q", path], BLOODPARSE_TIMEOUT="1"), LATE)
        check_stopped(run(["parse", "-q", path], BLOODPARSE_MAX_MEMORY="1"), FULL)
        # an option comes before the environment
        check_stopped(run(["parse", "-q", *late, path], BLOODPARSE_TIMEOUT="50"), LATE)
        code, _, errors, _ = run(["parse", "-q", path], BLOODPARSE_TIMEOUT="1m")
        assert code == 2 and "invalid value '1m' for the environment variable BLOODPARSE_TIMEOUT" in errors, errors
        # without limits the page is given up as before, and the rest is there
        code, out, errors, took = run(["parse", "-q", "--timeout", "0", "--max-memory", "0", path], BLOODPARSE_DRAWING_SECONDS="2")
        assert code == 0 and took > 2 and "Page 1 says line 19" in out and "OCR left out the page" in errors, errors
        # what a page took that was given up counts for its document
        check_stopped(run(["parse", "-q", "--timeout", "3", str(path)], BLOODPARSE_DRAWING_SECONDS="50"), LATE.replace("1 s", "3 s"))
        print("ok   the environment, and no limits")
        # time in which the program is stopped doesn't count
        process = subprocess.Popen([BP, "parse", "-q", "--timeout", "3", path], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(0.5)
        os.kill(process.pid, signal.SIGSTOP)
        time.sleep(4)
        os.kill(process.pid, signal.SIGCONT)
        time.sleep(0.5)
        assert process.poll() is None, process.stderr.read()
        assert process.wait(10) == 1
        print("ok   a program that was stopped for a while")
        for jobs in ("1", "2"):
            check_batch(folder, jobs)
            print(f"ok   a batch with --jobs {jobs}")
        check_batch_ahead(folder)
        print("ok   a batch of many files")
        service = Service("--timeout=1")
        assert service.ask({"op": "configure", "config": {"quiet": True, "output_format": "markdown"}}) == {"result": True}
        plain = service.ask({"op": "parse"}, PLAIN)["result"]
        assert plain["text"] != Service().ask({"op": "parse"}, PLAIN)["result"]["text"], "no Markdown"
        for request, data in (({"op": "parse", "path": path}, b""), ({"op": "parse"}, ENDLESS), ({"op": "screenshot"}, ENDLESS)):
            assert service.ask(request, data) == {"error": LATE}
            # it goes on, with the same configuration
            assert service.ask({"op": "parse"}, PLAIN)["result"] == plain
        assert service.ask({"op": "open", "batch_size": 1}, ENDLESS)["result"] == {"total_pages": 2}
        assert "result" in service.ask({"op": "next"})["result"]
        assert service.ask({"op": "next"}) == {"error": LATE}
        assert service.ask({"op": "next"}) == {"error": "session is closed"}
        # waiting for a request takes no time
        time.sleep(1.5)
        assert "error" not in service.ask({"op": "parse"}, PLAIN)
        service.process.stdin.close()
        assert service.process.wait(10) == 0
        print("ok   serve")
        check_children(folder)
        print("ok   serve leaves no dead LibreOffice behind")


if __name__ == "__main__":
    main()
