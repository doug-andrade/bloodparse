#!/usr/bin/env python3
"""Compare what ./bp makes of pages with OCR on with what LiteParse made (fixtures/ocr).

Both ask a stand-in for an OCR server (scripts/ocr_stand_in.py), which runs here and answers with made-up text. Compared
are the requests, with the picture in each, the output, the messages about failed pages and the exit code. NAME.json.gz
holds that for each case of a PDF of fixtures/. To save them again from a LiteParse build: compare_ocr.py --save LITEPARSE.
To compare other PDFs with a LiteParse build: compare_ocr.py --with LITEPARSE PDF...

Where a bug of LiteParse is fixed here (DIFFERENCES.md), fixtures/fixed/ocr has the file that ./bp must match instead.
To save those from ./bp, by the name of the PDF: compare_ocr.py --save-fixed NAME..."""
import concurrent.futures, difflib, gzip, json, os, pathlib, re, subprocess, sys, tempfile

import make_table_model
from ocr_stand_in import StandIn

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/ocr"
FIXED = ROOT / "fixtures/fixed/ocr"
lib = str(ROOT / "vendor/lib")
# LiteParse would ask a proxy for the stand-in
env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
env |= {"LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}

# how the stand-in answers, and more arguments
EVERY_PDF = [
    ("/lines", "--format json"),
    ("/worker", "--format json --num-workers 1"),
    ("/skewed", "--format text --dpi 100"),
    ("/lines", "--format markdown --num-workers 8"),
    ("/half", "--format text"),
]
# with ocr_signals_1.pdf only
ONE_PDF = [
    ("/lines?v=1#part", "--format json --ocr-language deu --ocr-server-header X-Key:one --ocr-server-header X-Key:two"),
    ("/lines", "--format json --target-pages 2,4-9 --complexity"),
    ("/flaky", "--format text"),
    ("/status/404", ""), ("/status/418", ""), ("/truncate", ""), ("/html", ""),
    ("/redirect/302", ""), ("/redirect/307", ""),
]
# with ocr_signals_2.pdf only. MODEL: names a made-up table model. The model's picture of a page is drawn between those
# for OCR, which changes them a little, so with several workers LiteParse's own requests depend on the timing.
WITH_MODEL = [
    ("/lines", "--format markdown --num-workers 1 --table-model MODEL:layout"),
    ("/skewed", "--format json --num-workers 1 --table-model MODEL:picture"),
]
MODELS = tempfile.TemporaryDirectory()
models = make_table_model.write(MODELS.name)


def run(program, pdf, case):
    """What a program does with a PDF. The order of requests may differ, as several are sent at once."""
    path, more = case
    more = re.sub(r"MODEL:(\w+)", lambda m: str(models[m[1]]), more)
    server = StandIn()
    try:
        p = subprocess.run([program, "parse", pdf, "-q", "--ocr-server-url", server.url(path), *more.split(), *(["--old-paragraphs"] if program == ROOT / "bp" else [])],
                           capture_output=True, env=env, timeout=120)
        log = server.take_log()
    finally:
        server.shutdown()
        server.server_close()
    requests = []
    for r in log:
        kept = {k: v for k, v in r["headers"].items() if k.startswith("x-") or k in ("accept", "authorization")}
        requests.append([r["path"], r["image"], r["parts"], kept])
    messages = p.stderr.decode().replace(f"127.0.0.1:{server.server_port}", "SERVER")
    # LiteParse writes the last message as Rust does for debugging
    messages = re.sub(r'^Error: (?:Ocr\("|OCR failed: )(.*?)(?:"\))?$', r"Error: \1", messages, flags=re.M)
    # the stand-in's address is part of what the first match of a page in the log says, so sort without it
    return {"requests": sorted(requests, key=json.dumps), "exit": p.returncode, "messages": messages, "output": p.stdout.decode()}


def cases_of(pdf): return EVERY_PDF + {"ocr_signals_1.pdf": ONE_PDF, "ocr_signals_2.pdf": WITH_MODEL}.get(pdf.name, [])


def differences(want, got):
    out = []
    for k in want:
        if want[k] == got[k]:
            continue
        a, b = (v.splitlines() if isinstance(v, str) else [json.dumps(x, ensure_ascii=False) for x in v] if isinstance(v, list) else [str(v)]
                for v in (want[k], got[k]))
        out.append(f"  {k}:")
        out += ["    " + line[:300] for line in list(difflib.unified_diff(a, b, "LiteParse", "bp", lineterm="", n=0))[2:12]]
    return out


def each(work, jobs):
    # the stand-in and the programs share the processors; more at once would only make requests time out
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        yield from zip(jobs, pool.map(lambda j: work(*j), jobs))


def pack(all): return gzip.compress(json.dumps(all, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--save-fixed"] and len(args) > 1:
        FIXED.mkdir(parents=True, exist_ok=True)
        for pdf in (p for p in ROOT.glob("fixtures/*/*.pdf") if p.stem in args[1:]):
            (FIXED / f"{pdf.stem}.json.gz").write_bytes(pack([run(ROOT / "bp", pdf, c) for c in cases_of(pdf)]))
        return 0
    if args[:1] == ["--save"] and len(args) == 2:
        DIR.mkdir(exist_ok=True)
        saved = {}
        jobs = [(p, c) for p in sorted(ROOT.glob("fixtures/*/*.pdf")) for c in cases_of(p)]
        for (pdf, case), did in each(lambda p, c: run(args[1], p, c), jobs):
            saved.setdefault(pdf, []).append(did)
        for pdf, all in saved.items():
            if any(d["requests"] for d in all):
                (DIR / f"{pdf.stem}.json.gz").write_bytes(pack(all))
        return 0
    bad = fixed = 0
    if args[:1] == ["--with"] and len(args) > 2:
        jobs = [(pathlib.Path(p), c) for p in args[2:] for c in EVERY_PDF]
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
            pdf = pdfs[file.name.removesuffix(".json.gz")]
            jobs += [(pdf, c) for c in cases_of(pdf)]
            ours = FIXED / file.name
            want += json.loads(gzip.decompress((ours if ours.exists() else file).read_bytes()))
        assert len(jobs) == len(want)
        found = ((job, (w, got)) for w, (job, got) in zip(want, each(lambda p, c: run(ROOT / "bp", p, c), jobs)))
    else:
        sys.exit(__doc__)
    runs = requests = 0
    for (pdf, case), (want, got) in found:
        runs += 1
        requests += len(want["requests"])
        if diff := differences(want, got):
            bad += 1
            print(f"{pdf.name} {' '.join(case)}", *diff, sep="\n")
    note = f" ({fixed} of them as fixed here, not as LiteParse)" if fixed else ""
    print(f"{runs - bad} of {runs} runs as they should be{note}, with {requests} requests to an OCR server")
    return bad > 0


sys.exit(main())
