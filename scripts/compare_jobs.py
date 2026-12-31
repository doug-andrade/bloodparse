#!/usr/bin/env python3
"""Checks that `batch-parse --jobs 3` gives what `--jobs 1` does: files, stdout, stderr and exit code, also when a file is
damaged or a result can't be written, and that with OCR each file gives what `parse` gives. Then that a job which is killed fails only its own file, and that jobs end with the
program that started them. Uses ./bp, and `ps` and `lsof` where there is no /proc, as on a Mac."""
import http.server, os, pathlib, re, shutil, signal, subprocess, sys, tempfile, threading, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
os.environ["LD_LIBRARY_PATH"] = f"{ROOT}/vendor/lib"
failed = 0


def check(name, good):
    global failed
    failed += not good
    print(("ok  " if good else "FAIL"), name)


def start(folder, out, *options):
    command = [ROOT / "bp", "batch-parse", folder, out, *options]
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)


def result(process, out):
    stdout, stderr = process.communicate(timeout=300)
    files = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    return process.returncode, stdout, re.sub(rb"[0-9.]+ms", b"", stderr), files


def lines(*command):
    return subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.splitlines()


def children(pid):
    return [int(c) for c, parent in (line.split() for line in lines("ps", "-A", "-o", "pid=,ppid=")) if int(parent) == pid]


def has_socket(pid):
    open_files = pathlib.Path(f"/proc/{pid}/fd")
    if open_files.is_dir():
        try:
            return any(os.readlink(f).startswith("socket:") for f in open_files.iterdir())
        except (PermissionError, FileNotFoundError, ProcessLookupError):
            return False  # it is ending: nobody but root may look then, or it has gone
    return len(lines("lsof", "-a", "-p", str(pid), "-i", "TCP", "-t")) > 0


def alive(pid):
    state = "".join(lines("ps", "-o", "stat=", "-p", str(pid))).strip()
    return state != "" and state[0] not in "ZX"  # it has ended, and is being removed


class Silent(http.server.BaseHTTPRequestHandler):
    """An OCR server that never answers, so that a job is certain to be in the middle of a file."""
    asked = threading.Event()

    def do_POST(self):
        self.asked.set()
        time.sleep(60)


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp)
    out = tmp / "out"
    many = tmp / "many"
    shutil.copytree(ROOT / "fixtures" / "pdf", many)
    (many / "damaged.pdf").write_bytes((many / "sample.pdf").read_bytes()[:300])

    def compare(name, folder, *options, blocked=None):
        runs = []
        for jobs in "1", "3":
            shutil.rmtree(out, ignore_errors=True)
            # a folder where a result should go can't be written, for root neither
            if blocked: (out / blocked).mkdir(parents=True)
            runs.append(result(start(folder, out, "--jobs", jobs, *options), out))
        check(name, runs[0] == runs[1])

    for form in "text", "json", "markdown":
        compare(form, many, "--no-ocr", "--format", form, "--recursive")
    compare("a table model that can't be read", many, "--no-ocr", "--table-model", "missing.bin")
    compare("a result that can't be written", many, "--no-ocr", blocked="sample.txt")

    # what PDFium drew for the files before changes these pages a little in a batch of one job, so that isn't the measure
    scans = tmp / "scans"
    scans.mkdir()
    for i in range(1, 7): shutil.copy(ROOT / "fixtures" / "complexity" / f"ocr_signals_{i}.pdf", scans)
    options = "--format", "json", "--tessdata-path", ROOT / "vendor" / "tessdata"
    shutil.rmtree(out, ignore_errors=True)
    files = result(start(scans, out, "--jobs", "3", *options), out)[3]
    alone = {p.with_suffix(".json").name: subprocess.run([ROOT / "bp", "parse", p, *options, "-q"], capture_output=True).stdout.rstrip(b"\n")
             for p in scans.iterdir()}
    check("each file as `parse` gives it, with OCR", {str(f): data.rstrip(b"\n") for f, data in files.items()} == alone)

    two = tmp / "two"
    two.mkdir()
    for name in "receipt_scan.pdf", "sample.pdf": shutil.copy(many / name, two)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Silent)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    options = "--jobs", "2", "--ocr-server-url", f"http://127.0.0.1:{server.server_port}/"

    shutil.rmtree(out, ignore_errors=True)
    batch = start(two, out, *options)
    Silent.asked.wait(60)
    os.kill(next(c for c in children(batch.pid) if has_socket(c)), signal.SIGKILL)
    code, _, stderr, files = result(batch, out)
    check("a job that is killed", code == 1 and [str(f) for f in files] == ["sample.txt"]
          and b"receipt_scan.pdf: the process that read it ended early, by signal 9\n" in stderr and b"1 succeeded, 1 failed" in stderr)

    Silent.asked.clear()
    batch = start(two, out, *options)
    Silent.asked.wait(60)
    jobs = children(batch.pid)
    batch.kill()
    batch.wait()
    end = time.monotonic() + 5
    while any(map(alive, jobs)) and time.monotonic() < end: time.sleep(0.05)
    check("jobs end with the program", len(jobs) > 0 and not any(map(alive, jobs)))

sys.exit(failed > 0)
