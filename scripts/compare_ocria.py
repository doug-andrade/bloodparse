#!/usr/bin/env python3
"""Compare what ./bp's OCR engine ocria-nano reads in pictures, and parses with it, with LiteParse's (fixtures/ocria).

The models and pictures are made up by scripts/make_ocria_models.py. MODEL.json.gz holds what LiteParse reads with that
model in each picture, and its parses of PARSED. The engine needs ONNX Runtime: the one of scripts/setup.sh, or the file
that ORT_DYLIB_PATH names. To save them again from a LiteParse build with the feature ocria-nano:
compare_ocria.py --save LITEPARSE DUMP_OCRIA (see scripts/dump_ocria.rs).
To compare other files: compare_ocria.py --with LITEPARSE DUMP_OCRIA FILE..., where FILE is a PDF or a picture (.pnm),
with --models DIR for the folder that has ocria-nano with models of your own. -v shows the first differences.

Where the output differs on purpose (DIFFERENCES.md), fixtures/fixed/ocria.json.gz has the parses that ./bp must give
instead. To save those from ./bp, by the name of the PDF: compare_ocria.py --save-fixed NAME..."""
import concurrent.futures, gzip, json, os, pathlib, subprocess, sys, tempfile

import make_ocria_models, make_table_model

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/ocria"
FIXED = ROOT / "fixtures/fixed/ocria.json.gz"
lib = str(ROOT / "vendor/lib")
RUNTIME = os.environ.get("ORT_DYLIB_PATH") or str(ROOT / "vendor/onnxruntime" / ("libonnxruntime.dylib" if sys.platform == "darwin" else "libonnxruntime.so"))
# models, PDF and options of the parses that are saved
PARSED = [
    ("latin", "pdf/receipt_scan.pdf", ()),
    ("latin", "complexity/ocr_signals_1.pdf", ("--with-tiling", "--dpi", "300")),
    ("latin", "complexity/ocr_signals_2.pdf", ("--num-workers", "1")),
    ("mixed", "pdf/receipt_scan.pdf", ("--ocr-backend", "ocria-nano")),
    ("mixed", "complexity/ocr_signals_3.pdf", ()),
    ("right_to_left", "complexity/ocr_signals_4.pdf", ()),
    ("wrong_lines", "complexity/ocr_signals_5.pdf", ()),
    ("unsure", "complexity/ocr_signals_6.pdf", ()),
    # made for this check
    ("small_print", "dense_scan.pdf", ("--with-tiling",)),
]
FORMATS = ("json", "markdown")
# picture settings for the two programs
SETTINGS = {"": ((), ()), "tiling": (("tiling",), ("--with-tiling",)), "native": (("native",), ("--native-text",))}


def run(models, *command):
    env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib, "ORT_DYLIB_PATH": RUNTIME, "LITEPARSE_MODEL_DIR": str(models)}
    p = subprocess.run([str(c) for c in command], capture_output=True, env=env, timeout=600)
    return p.returncode, p.stdout.decode()


def results_of(answer):
    """The results of a picture, without what is empty."""
    if answer[0]: return f"exit {answer[0]}"
    return [{k: v for k, v in r.items() if v not in (None, [], False)} for r in json.loads(answer[1])]


def parses(program, models, pdf, options):
    out = {}
    for f in FORMATS:
        code, text = run(models, program, "parse", pdf, "-q", "--format", f, *options, *(["--old-paragraphs"] if program == ROOT / "bp" else []))
        out[f] = [code, json.loads(text) if f == "json" and code == 0 else text]
    return out


def diffs(want, got, path=""):
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if number(want) and number(got):
        # the last digits of what a model gives depend on the processor
        if abs(want - got) > 1e-4 * max(1, abs(want) / 100): yield path, want, got
    elif isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got): yield path + ".length", len(want), len(got)
        for i, (a, b) in enumerate(zip(want, got)): yield from diffs(a, b, f"{path}[{i}]")
    elif isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(want.keys() | got.keys()): yield from diffs(want.get(k), got.get(k), f"{path}.{k}" if path else k)
    elif want != got: yield path, want, got


def main():
    args = sys.argv[1:]
    verbose = "-v" in args
    if verbose: args.remove("-v")
    own = None
    if "--models" in args:
        i = args.index("--models")
        own = pathlib.Path(args[i + 1])
        del args[i:i + 2]
    if not pathlib.Path(RUNTIME).exists(): sys.exit(f"ONNX Runtime not found at {RUNTIME}; run scripts/setup.sh or set ORT_DYLIB_PATH")
    mode = args[0] if args else ""
    if mode not in ("", "--save", "--save-fixed", "--with") or mode in ("--save", "--with") and len(args) < 3: sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as tmp:
        models = {own.name: own} if own else make_ocria_models.write_models(tmp)
        # LiteParse uses the package's table model too
        if not own: make_table_model.write(models["mixed"] / "ocria-nano", ["plain"])["plain"].rename(models["mixed"] / "ocria-nano/tablenet.bin")
        if mode == "--with":
            files = [pathlib.Path(f) for f in args[3:]]
            jobs = [(m, f, s) for m in models for f in files for s in ([()] if f.suffix.lower() == ".pdf" else SETTINGS)]
        else:
            pictures = make_ocria_models.write_pictures(tmp)
            jobs = [(m, f, s) for m in models for f, s in pictures.values()] + [(m, ROOT / "fixtures" / p, o) for m, p, o in PARSED[:-1]]
            scan = pathlib.Path(tmp) / PARSED[-1][1]
            make_ocria_models.dense_page().write_pdf(scan, 250)
            jobs.append((PARSED[-1][0], scan, PARSED[-1][2]))

        def theirs(job):
            m, f, setting = job
            if f.suffix.lower() == ".pdf": return parses(args[1], models[m], f, setting)
            return results_of(run(models[m], args[2], *SETTINGS[setting][0], f))

        def ours(job):
            m, f, setting = job
            if f.suffix.lower() == ".pdf": return parses(ROOT / "bp", models[m], f, setting)
            return results_of(run(models[m], ROOT / "bp", "dump", f, "--ocria", *SETTINGS[setting][1]))

        if mode == "--save":
            DIR.mkdir(exist_ok=True)
            by_model = {m: {} for m in models}
            with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
                for (m, f, _), found in zip(jobs, pool.map(theirs, jobs)): by_model[m][f.stem] = found
            tiled = by_model["small_print"]
            if tiled["dense"] == tiled["dense_in_tiles"]: sys.exit("no page was read in tiles, so there would be no check of that")
            for m, found in by_model.items():
                text = json.dumps(found, ensure_ascii=False, separators=(",", ":"))
                (DIR / f"{m}.json.gz").write_bytes(gzip.compress(text.encode(), 9, mtime=0))
            print(f"saved {len(jobs)} answers")
            return
        fixed = json.loads(gzip.decompress(FIXED.read_bytes())) if FIXED.exists() and mode != "--with" else {}
        if mode == "--save-fixed":
            for job in jobs:
                if job[1].suffix.lower() == ".pdf" and job[1].stem in args[1:]: fixed.setdefault(job[0], {})[job[1].stem] = ours(job)
            text = json.dumps(fixed, ensure_ascii=False, separators=(",", ":"))
            FIXED.write_bytes(gzip.compress(text.encode(), 9, mtime=0))
            return
        saved = {} if mode else {m: json.loads(gzip.decompress((DIR / f"{m}.json.gz").read_bytes())) for m in models}
        for m, found in fixed.items(): saved.get(m, {}).update(found)

        def check(job): return theirs(job) if mode else saved[job[0]][job[1].stem], ours(job)

        bad = lines = 0
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            for (m, f, setting), (want, got) in zip(jobs, pool.map(check, jobs)):
                found = list(diffs(want, got))
                bad += bool(found)
                if isinstance(want, list): lines += len(want)
                if found or verbose: print("DIFF" if found else "ok  ", f.stem, *([setting] if isinstance(setting, str) else setting), "with", m)
                for p, a, b in found[:6] if verbose else []: print(f"       {p}: {str(b)[:100]!r} not {str(a)[:100]!r}")
        print(f"{len(jobs) - bad} of {len(jobs)} the same, with {lines} lines read in pictures")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
