#!/usr/bin/env python3
"""Compare how ./bp reads files that are no PDFs with how LiteParse does (fixtures/office/cases.json.gz).

A stand-in for LibreOffice (scripts/office_stand_in.sh) gives both the same PDF, as the PDFs of LibreOffice depend on its
version and the fonts of the system. Compared are what it is asked, the output, the messages, the exit code, what
is left in the directory for temporary files, and which type each of about 900 made-up files on stdin is taken for.
Then bp gets signals while the stand-in works, after which nothing may run on or be left, and passwords for protected
files, which LiteParse can't open. LiteParse puts the password in LibreOffice's arguments, where others can read it, so
that one argument of its is left out here, and bp may give no program the password that way.
To save them again from a LiteParse build: compare_office.py --save LITEPARSE.
To compare files with a LiteParse build and the LibreOffice of this system: compare_office.py --with LITEPARSE FILE..."""
import concurrent.futures, difflib, gzip, hashlib, json, os, pathlib, re, shutil, signal, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
SAVED = ROOT / "fixtures/office/cases.json.gz"
lib = str(ROOT / "vendor/lib")
env = os.environ | {"LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
PDF = ROOT / "fixtures/pdf/outline.pdf"

OFFICE = "doc docx docm dot dotm dotx odt ott rtf pages ppt pptx pptm pot potm potx odp otp key xls xlsx xlsm xlsb ods ots csv tsv numbers".split()
# what the stand-in does, a file, and the arguments, where @ is that file
CASES = [("", f"a.{ext}", "parse @ --no-ocr -q") for ext in OFFICE]
CASES += [("", name, "parse @ --no-ocr -q") for name in ("A b (1).DOCX", "Ünï✓.xlsx", "a.pdf.docx", "a.b/c.csv", "a;b|c&d'$x.odt")]
CASES += [("", name, "parse @ --no-ocr -q") for name in ("a.xyz", "noext", ".docx", "a.txt", "a.docx/b", "a.")]
CASES += [(mode, "a.docx", "parse @ --no-ocr -q") for mode in ("fail", "nothing", "broken", "renamed", "missing")]
CASES += [("", "a.pptx", f"parse @ --no-ocr -q {more}") for more in (
    "--format json", "--format markdown", "--password se;cret", "--target-pages 1", "--target-pages 9-1", "--format json --extract-form-fields")]
CASES += [("", name, f"{command} @ -q") for name in ("a.xls", "a.md", "a.xyz") for command in ("screenshot -o OUT", "is-complex", "is-complex --compact")]
CASES += [("fail", "a.xls", "is-complex @ -q"), ("", "in/a.doc", "batch-parse in OUT --no-ocr"), ("fail", "in/a.doc", "batch-parse in OUT --no-ocr")]


def plain(text, places):
    """Messages without what differs from run to run, or on purpose."""
    for path, name in places:
        text = text.replace(str(path), name)
    # LiteParse writes the last message as Rust does for debugging
    m = re.search(r'^Error: (\w+)\((".*")\)$', text, flags=re.M)
    if m:
        kind = {"Conversion": "conversion error: ", "Other": "", "Pdf": "PDF error: "}[m[1]]
        text = text.replace(m[0], f"Error: {kind}{json.loads(m[2])}".rstrip("\n"))
    m = re.search(r"^Error: Pdf\((\w+)\)$", text, flags=re.M)
    if m:
        text = text.replace(m[0], "Error: PDF error: " + {"InvalidFormat": "invalid PDF format", "FileNotFound": "file not found"}[m[1]])
    text = text.replace("[liteparse]", "[bloodparse]")
    text = re.sub(r"^\[bloodparse\] \w+: \d.*\n", "", text, flags=re.M)  # times
    return re.sub(r"\d+\.\dms", "MS", text).rstrip("\n")


def run(program, mode, name, args, stdin=None):
    """What a program does with a file, or with bytes on stdin."""
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d).resolve()
        for sub in ("work", "tmp", "bin"):
            (d / sub).mkdir()
        (d / "bin/which").symlink_to(shutil.which("which"))
        for tool in ("sh", "cp"):
            (d / "bin" / tool).symlink_to(shutil.which(tool))
        if mode != "missing":
            (d / "bin/libreoffice").symlink_to(ROOT / "scripts/office_stand_in.sh")
        file = d / "work" / name
        if stdin is None:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("made up")
        more = {"PATH": str(d / "bin"), "TMPDIR": str(d / "tmp"), "STAND_IN": mode, "STAND_IN_PDF": str(PDF), "STAND_IN_LOG": str(d / "log")}
        words = [str(file) if a == "@" else a for a in args.split()]
        p = subprocess.run([str(pathlib.Path(program).resolve()), *words], input=stdin or b"", capture_output=True, env=env | more, cwd=d / "work", timeout=60)
        asked = (d / "log").read_bytes().decode().split("\0")[:-1] if (d / "log").exists() else None
        if asked:
            # temporary directories have random names, and bp puts them in one
            # bp puts ./ before a path that starts in the current directory, on purpose
            asked = [re.sub(rf"{re.escape(str(d / 'tmp'))}/[^/]*(/(in|out|profile)(?=/|$))?", "TMP", a).replace(str(d), "DIR").removeprefix("./") for a in asked]
        written = {str(f.relative_to(d / "work")): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((d / "work").rglob("*")) if f.is_file()}
        return {"asked": asked, "exit": p.returncode, "messages": plain(p.stderr.decode(), [(d, "DIR")]), "output": p.stdout.decode(),
                "written": written, "left": sorted(f.name for f in (d / "tmp").iterdir())}


def taken_for(program, data):
    """The type a program sees in some bytes: the name of the file it has the stand-in convert, or why it does not."""
    r = run(program, "nothing", "", "parse - --no-ocr -q", data)
    return r["asked"][-1].split("/")[-1] if r["asked"] else r["messages"]


def zip_of(*files, comment=b"", method=0):
    import io, zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as z:
        for name, text in files:
            z.writestr(zipfile.ZipInfo(name), text, method)
        z.comment = comment
    return out.getvalue()


def samples():
    """Made-up files for each rule about types."""
    table = (ROOT / "src/input/file_signatures.blood").read_text()
    def rows(name): return [l.strip() for l in table.split(f"const {name}: str")[1].split('"""')[1].splitlines() if l.strip()]
    for line in rows("FILE_SIGNATURES"):
        if line.split(" ")[0] in ("asf", "rm", "ebml", "id3", "exe"):
            continue  # LiteParse looks into these further, which only changes how the error calls them
        for value in line.split(" ")[1:]:
            data = bytearray()
            for part in value.split("+"):
                at, bytes_ = part.split(":")
                piece = bytes.fromhex(bytes_)
                data.extend(b"\0" * (int(at) + len(piece) - len(data)))
                data[int(at):int(at) + len(piece)] = piece
            yield bytes(data)
    classes = [l.split("=")[0] for l in rows("CFB_CLASSES")] + ["0" * 32]
    for version, sector in ((3, 512), (4, 4096)):
        for c in classes if version == 3 else classes[:9]:
            h = c.replace("-", "")
            b = bytes.fromhex(h)
            guid = b[3::-1] + b[5:3:-1] + b[7:5:-1] + b[8:]
            head = bytearray.fromhex("d0cf11e0a1b11ae1").ljust(sector, b"\0")
            head[26:28], head[48:52] = version.to_bytes(2, "little"), (1).to_bytes(4, "little")
            for second, third in ((b"", b""), ("MatOST".encode("utf-16le"), b""), (b"", "WksSSWorkBook".encode("utf-16le"))):
                yield bytes(head) + b"\0" * (sector + 80) + guid + b"\0" * 32 + second.ljust(128, b"\0") + third.ljust(200, b"\0")
    yield bytes(head)
    for line in rows("ZIP_ENTRIES"):
        yield zip_of((line.split("=")[0], "x"))
    for line in rows("ZIP_MIMETYPES"):
        yield zip_of(("mimetype", line.split("=")[0]), ("word/a", ""))
    for name in ("Fusion[Active]/a circuitdiagram/a dwf/a a.fb2 b/a.fb2 FusionAssetName[Active]/a Payload/x.app/a Payload/x word/a visio/a ppt/a xl/a "
                 "Documents/1/a.fpage Documents/a SpaceClaim/a 3D/a.model 3D/a a.usd a.usda b/a.usdc a.usdc META-INF/MANIFEST.MF xword/a").split():
        yield zip_of(("[Content_Types].xml", "x"), (name, "x"))
    word = ("word/document.xml", "x" * 99)
    yield zip_of(("META-INF/MANIFEST.MF", ""), word)
    yield zip_of(("mimetype", " application/epub+zip\n"))
    yield zip_of(("mimetype", "application/epub+zip" * 9), word, method=8)
    yield zip_of(word, comment=b"c" * 65535)
    yield zip_of(word) + b"after it"
    yield b"PK\3\4" + b"no list" * 9
    yield zip_of(word)[:-30]
    yield zip_of(*((f"n{i}", "") for i in range(1023)), word)
    yield zip_of(*((f"n{i}", "") for i in range(1024)), word)
    xml = re.findall(r'\("((?:<|uof)(?:[^"\\]|\\.)*)", "\w+"\)', (ROOT / "src/input/file_type.blood").read_text())
    assert len(xml) == 31
    for mark in xml:
        mark = mark.replace('\\"', '"')
        for text in (f'<?xml version="1.0"?>\n{mark}>', f'<?xml?>{mark} xmlns="http://www.w3.org/ns/ttml"><uof:UOF', f"<?xml?>{' ' * 8190}{mark}>"):
            yield text.encode()
    yield from (b"%PDF-AIPrivateData", b"%PDF-1.4" + b"x" * 99999 + b"AIPrivateData9", b" %PDF-1.4", b"\xef\xbb\xbf%PDF-1.4")
    yield from (b"a,b\r\n1,2\n", b"a\x1b[0m", b"\xff\xfe", "é\x85\x0b".encode(), "\x80".encode(), b"\x7f", b"x\n" * 16 + b"\1", b"x\n" * 15 + b"\1",
                b"x" * 65535 + "é".encode(), b"x" * 65536 + b"\1", b"\n", b"\0", b"\x1c", b"#!/bin/sh\n", b"{}", b"id\tname\n1\ta\n")


def stopped(how, sent, ignored=False, mode="slow"):
    """What stays when a signal comes while the stand-in works, which would take a minute and starts a program too."""
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d).resolve()
        for sub in ("tmp", "bin"):
            (d / sub).mkdir()
        (d / "bin/libreoffice").symlink_to(ROOT / "scripts/office_stand_in.sh")
        (d / "a.docx").write_text("made up")
        more = {"PATH": f"{d / 'bin'}:{env['PATH']}", "TMPDIR": str(d / "tmp"), "STAND_IN": "quick" if ignored else mode, "STAND_IN_PDF": str(PDF), "STAND_IN_LOG": str(d / "log")}
        stdin = open(d / "a.docx", "rb") if how != "stdin" else subprocess.PIPE
        # a shell has programs in the background ignore SIGINT
        p = subprocess.Popen([str(ROOT / "bp"), "parse", "a.docx" if how != "stdin" else "-", "--no-ocr", "-q", "--password", "open sesame", "--office-reader", "libreoffice"], stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=env | more, cwd=d, start_new_session=True, preexec_fn=None if sent == signal.SIGKILL else lambda: signal.signal(sent, signal.SIG_IGN if ignored else signal.SIG_DFL))
        if how == "stdin":
            p.stdin.write(b"{\\rtf1 made up}")
            p.stdin.close()
            p.stdin = None
        pids, end = d / "log.pids", time.time() + 20
        while not (pids.exists() and pids.read_text().endswith("\n")) and time.time() < end:
            time.sleep(0.02)
        (os.killpg if how == "group" else os.kill)(p.pid, sent)
        out, err = p.communicate(timeout=30)
        # GUARD in office_files.blood looks a second time after a second, for what a program wrote while it was stopped
        end = time.time() + 5
        while True:
            alive = []
            for pid in map(int, pids.read_text().split() if pids.exists() else []):
                state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout
                if state and state[0] not in "ZX":  # it has ended, and is being removed
                    alive.append(pid)
            if not alive and not any((d / "tmp").iterdir()) or time.time() > end:
                break
            time.sleep(0.1)
        for pid in alive:
            os.kill(pid, signal.SIGKILL)
        wrong = [f"exit {p.returncode}"] if p.returncode != (0 if ignored else -sent) else []
        wrong += [] if pids.exists() else ["the stand-in never got to work"]
        wrong += [f"{len(alive)} programs run on"] if alive else []
        wrong += [f"left {f.name}" for f in (d / "tmp").iterdir()]
        wrong += [f"wrote {(out + err)[:99]}"] if not ignored and out + err else []
        return wrong


# LiteParse leaves its temporary directories in all of these, so they are not compared with it
STOPS = [("group", signal.SIGINT), ("one", signal.SIGINT), ("one", signal.SIGTERM), ("one", signal.SIGHUP), ("one", signal.SIGKILL), ("stdin", signal.SIGTERM), ("one", signal.SIGHUP, True),
         ("one", signal.SIGTERM, False, "protected_slow"), ("one", signal.SIGKILL, False, "protected_slow")]


def protected(password):
    """What is wrong when bp gets a file that opens only with the password "open sesame", in a directory with an odd name."""
    with tempfile.TemporaryDirectory(prefix="a b") as d:
        d = pathlib.Path(d).resolve()
        for sub in ("tmp", "bin"):
            (d / sub).mkdir()
        (d / "bin/libreoffice").symlink_to(ROOT / "scripts/office_stand_in.sh")
        (d / "a.docx").write_text("made up")
        more = {"PATH": f"{d / 'bin'}:{env['PATH']}", "TMPDIR": tempfile.gettempdir(), "STAND_IN": "protected", "STAND_IN_PDF": str(PDF), "STAND_IN_LOG": str(d / "log")}
        def bp(*args): return subprocess.run([str(ROOT / "bp"), "parse", *args, "--no-ocr", "-q"], capture_output=True, env=env | more, cwd=d, timeout=60)
        p = bp("a.docx", *(["--password", password] if password else []))
        if password == "open sesame":
            want = (0, bp(str(PDF)).stdout, b"")
        else:
            why = "LibreOffice can't open the file with this password, or not with this kind of protection" if password else "LibreOffice conversion succeeded but output PDF not found"
            want = (1, b"", f"Error: conversion error: {why}\n".encode())
        got = (p.returncode, p.stdout, p.stderr)
        wrong = [] if got == want else [f"{got} not {want}"[:600]]
        if password and password in (d / "log.seen").read_text():
            wrong.append("a program got the password as an argument or in its environment")
        return wrong


def without_password(want):
    """What LiteParse asks of LibreOffice, but for the password, which bp must not show (DIFFERENCES.md)."""
    asked = want["asked"] and [a for a in want["asked"] if not a.startswith("--infilter=:")]
    return want | {"asked": asked}


def differences(want, got):
    out = []
    for k in want:
        if want[k] != got[k]:
            a, b = (v.splitlines() if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=1).splitlines() for v in (want[k], got[k]))
            out += [f"  {k}:"] + ["    " + line[:300] for line in list(difflib.unified_diff(a, b, "LiteParse", "bp", lineterm="", n=0))[2:12]]
    return out


def other_words(want, got):
    """Most pictures here are cut off, and what LiteParse says of that comes from its libraries. bp uses words of its own."""
    return want.startswith("Error: Image(") and got.startswith("Error: image error: ") \
        or got == "Error: conversion error: SVG data parsing failed" and want.startswith(got)


def through_libreoffice(case):
    """The case for bp. It reads RTF files, old Word files, old PowerPoint files, OpenDocument texts and presentations, CSV and TSV files itself unless it is asked to do as LiteParse does."""
    mode, name, args = case
    return (mode, name, args + " --office-reader libreoffice") if name.endswith((".rtf", ".doc", ".ppt", ".odt", ".ott", ".odp", ".otp", ".csv", ".tsv")) else case


def main():
    args = sys.argv[1:]
    pool = concurrent.futures.ThreadPoolExecutor(os.cpu_count())
    if args[:1] == ["--with"] and len(args) > 2:
        # one after the other for each file, as LibreOffice takes much memory
        jobs = [(f, a) for f in args[2:] for a in ("--format json", "--format markdown")]  # JSON has the text too
        def both(job):
            return [subprocess.run([program, "parse", os.path.abspath(job[0]), "--no-ocr", "-q", *job[1].split()], capture_output=True, env=env) for program in (args[1], str(ROOT / "bp"))]
        bad = 0
        for (f, a), (w, g) in zip(jobs, concurrent.futures.ThreadPoolExecutor(3).map(both, jobs)):
            want, got = ({"exit": p.returncode, "messages": plain(p.stderr.decode(), []), "output": p.stdout.decode()} for p in (w, g))
            bad += want != got
            print(f"{'equal' if want == got else 'DIFFERS'}: {f} {a}, {len(w.stdout)} bytes, exit {w.returncode}")
            print("\n".join(differences(want, got)), end="\n" if want != got else "")
        return bad > 0
    if args[:1] == ["--save"] and len(args) == 2:
        files = list(dict.fromkeys(samples()))
        cases = list(pool.map(lambda c: run(args[1], *c), CASES))
        types = list(pool.map(lambda s: taken_for(args[1], s), files))
        SAVED.parent.mkdir(exist_ok=True)
        data = json.dumps({"cases": cases, "types": [[s.hex(), t] for s, t in zip(files, types)]}, ensure_ascii=False, indent=0)
        SAVED.write_bytes(gzip.compress(data.encode(), mtime=0))
        return 0
    if args:
        sys.exit(__doc__)
    saved = json.loads(gzip.decompress(SAVED.read_bytes()))
    assert len(saved["cases"]) == len(CASES)
    bad = words = 0
    for case, want, got in zip(CASES, map(without_password, saved["cases"]), pool.map(lambda c: run(ROOT / "bp", *c), map(through_libreoffice, CASES))):
        if want != got:
            bad += 1
            print("DIFFERS:", *case)
            print("\n".join(differences(want, got)))
    types = saved["types"]
    for (data, want), got in zip(types, pool.map(lambda t: taken_for(ROOT / "bp", bytes.fromhex(t[0])), types)):
        if want != got and other_words(want, got):
            words += 1
        elif want != got:
            bad += 1
            print(f"DIFFERS: {bytes.fromhex(data)[:80]}\n  LiteParse: {want[:200]}\n  bp: {got[:200]}")
    print(f"{len(CASES) + len(types) - bad - words} of {len(CASES) + len(types)} equal, {words} damaged pictures refused in other words")
    for stop, wrong in zip(STOPS, pool.map(lambda s: stopped(*s), STOPS)):
        if wrong:
            bad += 1
            print(f"WRONG after a signal {stop}: {', '.join(wrong)}")
    for password in ("open sesame", "wrong password", None):
        if wrong := protected(password):
            bad += 1
            print(f"WRONG with the password {password}: {', '.join(wrong)}")
    return bad > 0


sys.exit(main())
