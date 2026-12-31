#!/usr/bin/env python3
"""Checks that a page which PDFium can't draw for OCR costs only its own OCR (program/draw_guard.blood), with a PDF made
here: it has pages that take minutes to draw. While PDFium is at one, this sends ./bp the signal of a crash, for the
command line, batches, and `serve`, which the packages run. For the time limit, that is a second here.

It also crashes a batch while it reads files ahead (program/batch_ahead.blood): that must lose and repeat nothing."""
import ctypes, json, os, pathlib, platform, signal, struct, subprocess, sys, tempfile, time

BP = str(pathlib.Path(__file__).resolve().parent.parent / "bp")
PAGES = ["text", "endless", "text", "endless", "text"]
CRASHED = "PDFium crashed on it"
TGKILL = {"x86_64": 234, "aarch64": 131}  # the number of this system call
MANY = "PDFium failed on others, or took too long for them"


def made_pdf(pages):
    """Text on every page. An endless one has a single line, so that it needs OCR, and a pattern that repeats a million times a point."""
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
               "<</PatternType 1/PaintType 1/TilingType 1/BBox[0 0 10 10]/XStep 0.001/YStep 0.001/Resources<<>>/Length 19>>stream\nq 0 0 10 10 re f Q\nendstream"]
    kids = []
    for i, kind in enumerate(pages):
        lines = "".join(f"BT /F 12 Tf 50 {700 - 20 * n} Td (Page {i + 1} says line {n} of its own text) Tj ET " for n in range(19 if kind == "endless" else 0, 20))
        if kind == "endless":
            lines += "q /Pattern cs /P scn 0 0 600 200 re f Q"
        objects.append(f"<</Length {len(lines)}>>stream\n{lines}\nendstream")
        objects.append(f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Resources<</Font<</F 3 0 R>>/Pattern<</P 4 0 R>>>>/Contents {len(objects)} 0 R>>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<</Type/Pages/Count {len(kids)}/Kids[{' '.join(kids)}]>>"
    out, places = b"%PDF-1.7\n", []
    for i, body in enumerate(objects):
        places.append(len(out))
        out += f"{i + 1} 0 obj\n{body}\nendobj\n".encode()
    table = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode() + b"".join(b"%010d 00000 n \n" % p for p in places)
    return out + f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{table}\n%%EOF\n".encode()


def processor_time(pid):
    try:
        fields = pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError):
        return 0


def busy_ones(pid):
    """This process and those it started."""
    out = [pid]
    for p in pathlib.Path("/proc").glob("[0-9]*/stat"):
        try:
            if int(p.read_text().rsplit(")", 1)[1].split()[1]) == pid:
                out.append(int(p.parent.name))
        except OSError:
            pass
    return out


def disturb(process, sign, times):
    """Sends the signal each time the process has been at one page for half a second."""
    for _ in range(times):
        start = {}
        deadline = time.time() + 60
        while True:
            if process.poll() is not None or time.time() > deadline:
                raise SystemExit("bp didn't draw an endless page")
            for pid in busy_ones(process.pid):
                now = processor_time(pid)
                if now - start.setdefault(pid, now) > 0.5:
                    os.kill(pid, sign)
                    break
            else:
                time.sleep(0.02)
                continue
            break
        time.sleep(0.1)


def start(arguments, data=None, **variables):
    process = subprocess.Popen([BP, *arguments], stdin=subprocess.PIPE if data else subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env={**os.environ, **variables})
    if data:
        process.stdin.write(data)
        process.stdin.close()
        process.stdin = None
    return process


def run(arguments, sign, times, data=None, **variables):
    process = start(arguments, data, **variables)
    disturb(process, sign, times)
    out, errors = process.communicate(timeout=60)
    return process.returncode, out.decode(), errors.decode()


class Service:
    def __init__(self):
        self.process = subprocess.Popen([BP, "serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def ask(self, request, data=b"", sign=None, times=0, wrong=False):
        text = json.dumps(request).encode()
        self.process.stdin.write(struct.pack(">QQ", len(text), len(data)) + text + data)
        self.process.stdin.flush()
        disturb(self.process, sign, times)
        head = self.process.stdout.read(16)
        assert len(head) == 16, "serve ended"
        sizes = struct.unpack(">QQ", head)
        answer = json.loads(self.process.stdout.read(sizes[0]))
        self.process.stdout.read(sizes[1])
        if wrong:
            return answer
        assert "error" not in answer, answer
        return answer["result"]


def shared_memory(pid):
    """Bytes in memory files that the process has open."""
    total = 0
    for fd in pathlib.Path(f"/proc/{pid}/fd").iterdir():
        try:
            if "memfd:" in os.readlink(fd):
                total += fd.stat().st_size
        except OSError:
            pass
    return total


def check_pages(pages, warnings, numbers, *why):
    assert [p.get("page", p.get("page_num")) for p in pages] == numbers
    for p, n in zip(pages, numbers):
        assert f"Page {n} says line 19 of its own text" in p["text"], n
    endless = [n for n in numbers if PAGES[n - 1] == "endless"]
    want = [(n, f"OCR left out the page, as {w}") for n, w in zip(endless, why or [CRASHED] * len(endless))]
    assert [(w.get("page", w.get("page_num")), w["message"]) for w in warnings] == want, warnings


def crash_a_thread(pid, n, sign):
    """Sends the signal to the n-th of the threads that take it, and says if that is the main one, or gives None if the process is gone."""
    call = ctypes.CDLL(None).syscall
    while True:
        try:
            threads = []
            for t in sorted(int(t) for t in os.listdir(f"/proc/{pid}/task")):
                try:
                    blocked = int(pathlib.Path(f"/proc/{pid}/task/{t}/status").read_text().split("SigBlk:")[1].split()[0], 16)
                except OSError:
                    continue
                if not blocked >> (sign - 1) & 1:  # the one that looks at the limits blocks all
                    threads.append(t)
        except (OSError, IndexError):
            return None
        if not threads:
            return None
        thread = threads[n % len(threads)]
        if call(TGKILL[platform.machine()], pid, thread, int(sign)) == 0:  # that thread can have ended just now
            return thread == pid


def slow_down(thread, core):
    """Has a thread wait for all others on that core."""
    try:
        os.sched_setaffinity(thread, {core})
        os.sched_setscheduler(thread, os.SCHED_IDLE, os.sched_param(0))
    except OSError:
        pass  # it has ended


def check_reading_ahead(folder, signals):
    """A crash in any thread, while tasks read files before their turn. In every other batch the thread that writes the results gets little
    of the processor, and the crash comes when it has just said that a file is done."""
    source = folder / "ahead"
    source.mkdir()
    for i in range(400):
        # from time to time one that the others wait for
        (source / f"{i:03}.pdf").write_bytes(made_pdf(["text"] * (400 if i % 100 == 50 else 5 + i % 7)))
    command = ["batch-parse", "--no-ocr", "--format", "text", str(source)]
    want = folder / "ahead-want"
    subprocess.run([BP, *command, "--num-workers", "1", str(want)], check=True, capture_output=True, timeout=100)
    assert len(list(want.iterdir())) == 400
    core = min(os.sched_getaffinity(0))
    busy = subprocess.Popen([sys.executable, "-c", "while True: pass"])
    crashed = 0
    try:
        busy.send_signal(signal.SIGSTOP)
        os.sched_setaffinity(busy.pid, {core})
        for n, sign in enumerate(signals):
            to, said = folder / f"ahead-{n}", folder / f"ahead-{n}.log"
            # into a file: nobody reads a pipe while this looks at the process
            with open(said, "wb") as log:
                process = subprocess.Popen([BP, *command, str(to)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=log)
            deadline = time.time() + 100
            while process.poll() is None and time.time() < deadline and (not to.exists() or len(list(to.iterdir())) < 10 + 37 * n % 300):
                time.sleep(0.001)
            if n % 2:
                busy.send_signal(signal.SIGCONT)
                slow_down(process.pid, core)
                time.sleep(0.05)
                length = said.stat().st_size
                while process.poll() is None and time.time() < deadline and said.stat().st_size == length:
                    pass  # until it has just said that a file is done
            in_main = crash_a_thread(process.pid, n, sign)
            alone, sent = False, time.time()
            while process.poll() is None:
                if alone or time.time() > sent + 1:
                    busy.send_signal(signal.SIGSTOP)  # the new program may be as slow
                if time.time() > deadline:
                    process.kill()
                    raise SystemExit("a batch didn't end after a crash")
                try:
                    alone = alone or b"BLOODPARSE_ONE_BY_ONE" in pathlib.Path(f"/proc/{process.pid}/environ").read_bytes()
                except OSError:
                    pass
                time.sleep(0.001)
            crashed += alone
            errors = said.read_text()
            assert process.returncode == 0 and "400 succeeded, 0 failed" in errors and errors.count("found 400 files") == 1, errors[-2000:]
            names = [line.split("/")[-1].split(" ")[0][:3] for line in errors.splitlines() if "→" in line]
            if in_main:
                # A signal from outside can come when this thread has said that a file is done and nothing else, where nothing crashes by itself. The file is read again then.
                again = [i for i in range(1, len(names)) if names[i] == names[i - 1]]
                assert len(again) <= 1, again
                for i in again:
                    del names[i]
            assert names == [f"{i:03}" for i in range(400)], (sign.name, in_main, [a for a, b in zip(names, names[1:]) if int(b) != int(a) + 1])
            for f in want.iterdir():
                assert (to / f.name).read_bytes() == f.read_bytes(), f.name
    finally:
        busy.kill()
        busy.wait()
    assert crashed > len(signals) / 2, crashed
    print(f"ok   {crashed} crashes while files are read ahead")


def main():
    if not sys.platform.startswith("linux"):
        sys.exit("this check needs /proc")
    data = made_pdf(PAGES)
    all_pages = [1, 2, 3, 4, 5]
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        path = folder / "in" / "b.pdf"
        path.parent.mkdir()
        path.write_bytes(data)
        plain = made_pdf(["text"])
        for name in ("a.pdf", "c.pdf"):
            (folder / "in" / name).write_bytes(plain)
        for sign in (signal.SIGSEGV, signal.SIGTRAP):
            for source, given in ((str(path), None), ("-", data)):
                code, out, errors = run(["parse", "-q", "--format", "json", source], sign, 2, given)
                assert code == 0, errors
                found = json.loads(out)
                check_pages(found["pages"], found["warnings"], all_pages)
            print(f"ok   {sign.name}: a file, and stdin")
        second = {"BLOODPARSE_DRAWING_SECONDS": "1"}
        code, out, errors = run(["parse", "-q", "--format", "json", "--target-pages", "1-3", str(path)], None, 0, None, **second)
        assert code == 0, errors
        found = json.loads(out)
        late = "PDFium took longer than 1 s for it"
        check_pages(found["pages"], found["warnings"], [1, 2, 3], late)
        # twice the limit of a page is that of a file: only the pages after that are left out, not those before
        code, out, errors = run(["parse", "-q", "--format", "json", str(path)], None, 0, None, **second)
        assert code == 0, errors
        found = [(w["page"], w["message"].removeprefix("OCR left out the page, as ")) for w in json.loads(out)["warnings"]]
        assert found == [(2, late), (4, late), (5, MANY)], found
        many = folder / "many.pdf"
        many.write_bytes(made_pdf(["endless"] * 18))
        code, out, errors = run(["parse", "-q", "--format", "json", str(many)], None, 0, None, **second)
        assert code == 0, errors
        found = [w["message"].removeprefix("OCR left out the page, as ") for w in json.loads(out)["warnings"]]
        assert found == [late] * 2 + [MANY] * 16, found
        # time in which the program is stopped doesn't count
        process = start(["parse", "-q", str(path)], None, BLOODPARSE_DRAWING_SECONDS="3")
        while processor_time(process.pid) < 0.5:
            time.sleep(0.02)
        os.kill(process.pid, signal.SIGSTOP)
        time.sleep(4)
        os.kill(process.pid, signal.SIGCONT)
        time.sleep(0.5)
        # a new start would have the list of pages in its environment
        assert b"BLOODPARSE_UNDRAWN" not in pathlib.Path(f"/proc/{process.pid}/environ").read_bytes()
        process.kill()
        process.communicate()
        print("ok   the time limits")
        # what came from stdin is kept once, however many restarts there are
        process = start(["parse", "-q", "--format", "json", "-"], made_pdf(["endless"] * 5) + b"%" + b" " * 8_000_000)
        for _ in range(4):
            disturb(process, signal.SIGSEGV, 1)
            assert shared_memory(process.pid) == 0, "stdin is kept more than once"
        disturb(process, signal.SIGSEGV, 1)
        assert len(json.loads(process.communicate(timeout=60)[0])["warnings"]) == 5
        print("ok   stdin is kept once")
        for jobs in ("1", "2"):
            to = folder / f"out{jobs}"
            code, _, errors = run(["batch-parse", "--jobs", jobs, "--format", "text", str(folder / "in"), str(to)], signal.SIGSEGV, 2)
            assert code == 0 and "3 succeeded, 0 failed" in errors, errors
            # those before and after it are read once, and with nothing left out
            assert errors.count("a.pdf →") == errors.count("b.pdf →") == errors.count("c.pdf →") == errors.count("found 3 files") == errors.count("OCR left out") == 1, errors
            assert "Page 5 says line 19" in (to / "b.txt").read_text()
            assert (to / "a.txt").read_text() == (to / "c.txt").read_text() != ""
            print(f"ok   a batch with --jobs {jobs}")
        # the file it is at goes away: the others are still read, with nothing left out
        gone = folder / "gone"
        gone.mkdir()
        for name in ("a.pdf", "c.pdf"):
            (gone / name).write_bytes(plain)
        (gone / "b.pdf").write_bytes(made_pdf(["endless"]))
        process = start(["batch-parse", "--format", "text", str(gone), str(folder / "gone-out")])
        while processor_time(process.pid) < 0.5:
            time.sleep(0.02)
        (gone / "b.pdf").unlink()
        os.kill(process.pid, signal.SIGSEGV)
        errors = process.communicate(timeout=60)[1].decode()
        assert process.returncode == 0 and errors.count("a.pdf →") == errors.count("c.pdf →") == 1 and "OCR left out" not in errors, errors
        print("ok   a batch whose file goes away")
        service = Service()
        service.ask({"op": "configure", "config": {"quiet": True}})
        for request, given in (({"op": "parse", "path": str(path)}, b""), ({"op": "parse"}, data)):
            found = service.ask(request, given, signal.SIGSEGV, 2)
            check_pages(found["pages"], found["warnings"], all_pages)
        # nothing of that is left for the next document
        assert service.ask({"op": "parse"}, plain)["warnings"] == []
        assert service.ask({"op": "open", "batch_size": 2}, data)["total_pages"] == 5
        for numbers in ([1, 2], [3, 4], [5]):
            if numbers == [3, 4]:
                # an open that fails changes nothing
                assert "error" in service.ask({"op": "open", "batch_size": 2}, b"%PDF-1.4 nothing", wrong=True)
            found = service.ask({"op": "next"}, b"", signal.SIGSEGV, sum(PAGES[n - 1] == "endless" for n in numbers))["result"]
            check_pages(found["pages"], found["warnings"], numbers)
        assert service.ask({"op": "next"}) is None
        service.process.stdin.close()
        assert service.process.wait(10) == 0
        print("ok   serve: documents and batches of pages")
        if (os.cpu_count() or 1) > 1 and platform.machine() in TGKILL:
            check_reading_ahead(folder, [signal.SIGSEGV, signal.SIGTRAP, signal.SIGABRT] * 5)
        code, out, errors = run(["parse", "-q", "--format", "json", str(many)], signal.SIGSEGV, 16)
        found = json.loads(out)
        assert code == 0 and len(found["pages"]) == len(found["warnings"]) == 18, errors
        assert found["warnings"][17]["message"].endswith(MANY)
        print("ok   a file with many such pages")


if __name__ == "__main__":
    main()
