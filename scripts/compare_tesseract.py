#!/usr/bin/env python3
"""Compare what ./bp makes of pages with its built-in OCR with what LiteParse made (fixtures/tesseract).

Compared are the output, the messages and the exit code. NAME.json.gz holds that for each case of a PDF of fixtures/
that has a page for OCR. To save them again from a LiteParse build with Tesseract: compare_tesseract.py --save LITEPARSE.
To compare other PDFs with a LiteParse build: compare_tesseract.py --with LITEPARSE PDF...
The language data is vendor/tessdata, from scripts/setup.sh.

Where a bug of LiteParse is fixed here (DIFFERENCES.md), fixtures/fixed/tesseract has the file that ./bp must match
instead. To save those from ./bp, by the name of the PDF: compare_tesseract.py --save-fixed NAME..."""
import concurrent.futures, difflib, gzip, json, os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/tesseract"
FIXED = ROOT / "fixtures/fixed/tesseract"
lib = str(ROOT / "vendor/lib")
# Tesseract adds up numbers in the order that suits the processor, which changes their last digits. This keeps to one.
env = os.environ | {"LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib, "DOTPRODUCT": "generic"}

CASES = ["--format json", "--format markdown --dpi 200 --num-workers 1", "--format text --ocr-language en --dpi 100"]


def run(program, pdf, case):
    p = subprocess.run([program, "parse", pdf, "-q", "--tessdata-path", ROOT / "vendor/tessdata", *case.split(), *(["--old-paragraphs"] if program == ROOT / "bp" else [])],
                       capture_output=True, env=env, timeout=600)
    # LiteParse writes the last message as Rust does for debugging
    messages = re.sub(r'^Error: (?:Ocr\("|OCR failed: )(.*?)(?:"\))?$', r"Error: \1", p.stderr.decode(), flags=re.M)
    return {"exit": p.returncode, "messages": sorted(messages.splitlines()), "output": p.stdout.decode()}


def differences(want, got):
    out = []
    for k in want:
        if want[k] == got[k]:
            continue
        a, b = (v.splitlines() if isinstance(v, str) else v if isinstance(v, list) else [str(v)] for v in (want[k], got[k]))
        out.append(f"  {k}:")
        out += ["    " + line[:300] for line in list(difflib.unified_diff(a, b, "LiteParse", "bp", lineterm="", n=0))[2:12]]
    return out


def each(work, jobs):
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        yield from zip(jobs, pool.map(lambda j: work(*j), jobs))


def pack(all): return gzip.compress(json.dumps(all, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--save-fixed"] and len(args) > 1:
        FIXED.mkdir(parents=True, exist_ok=True)
        for pdf in (p for p in ROOT.glob("fixtures/*/*.pdf") if p.stem in args[1:]):
            (FIXED / f"{pdf.stem}.json.gz").write_bytes(pack([run(ROOT / "bp", pdf, c) for c in CASES]))
        return 0
    if args[:1] == ["--save"] and len(args) == 2:
        DIR.mkdir(exist_ok=True)
        # those that need no OCR would only repeat the other checks
        pdfs = [p for p in sorted(ROOT.glob("fixtures/*/*.pdf"))
                if subprocess.run([args[1], "is-complex", p, "-q"], capture_output=True, env=env).returncode == 1]
        saved = {}
        for (pdf, _), did in each(lambda p, c: run(args[1], p, c), [(p, c) for p in pdfs for c in CASES]):
            saved.setdefault(pdf, []).append(did)
        for pdf, did in saved.items():
            (DIR / f"{pdf.stem}.json.gz").write_bytes(pack(did))
        return 0
    bad = fixed = 0
    if args[:1] == ["--with"] and len(args) > 2:
        jobs = [(pathlib.Path(p), c) for p in args[2:] for c in CASES]
        found = each(lambda p, c: (run(args[1], p, c), run(ROOT / "bp", p, c)), jobs)
    elif not args:
        pdfs = {p.stem: p for p in ROOT.glob("fixtures/*/*.pdf")}
        jobs, want = [], []
        for file in FIXED.glob("*.json.gz"):
            ours, theirs = (json.loads(gzip.decompress((d / file.name).read_bytes())) for d in (FIXED, DIR))
            fixed += sum(a != b for a, b in zip(ours, theirs))
            if ours == theirs:
                bad += 1
                print(f"{file.name} in fixtures/fixed says what LiteParse's says, so it has no reason to be there")
        for file in sorted(DIR.glob("*.json.gz")):
            jobs += [(pdfs[file.name.removesuffix(".json.gz")], c) for c in CASES]
            ours = FIXED / file.name
            want += json.loads(gzip.decompress((ours if ours.exists() else file).read_bytes()))
        assert jobs and len(jobs) == len(want)
        found = ((job, (w, got)) for w, (job, got) in zip(want, each(lambda p, c: run(ROOT / "bp", p, c), jobs)))
    else:
        sys.exit(__doc__)
    runs = 0
    for (pdf, case), (want, got) in found:
        runs += 1
        if diff := differences(want, got):
            bad += 1
            print(f"{pdf.name} {case}", *diff, sep="\n")
    note = f" ({fixed} of them as fixed here, not as LiteParse)" if fixed else ""
    print(f"{runs - bad} of {runs} runs with built-in OCR as they should be{note}")
    return bad > 0


sys.exit(main())
