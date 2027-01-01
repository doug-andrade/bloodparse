#!/usr/bin/env python3
"""Compare the layout blocks that ./bp lists for each page (--extract-blocks) with LiteParse's (fixtures/blocks).

NAME.json.gz holds, for a PDF of fixtures/ and each case, the exit code, the blocks of each page and a digest of the whole
JSON. Some PDFs are also read with the made-up table models of scripts/make_table_model.py, and with OCR by the stand-in
for a server. To save them again from a LiteParse build: compare_blocks.py --save LITEPARSE. To compare other PDFs with a
LiteParse build: compare_blocks.py --with LITEPARSE PDF...

These are read with --old-paragraphs. Each parse is made in the default way too, whose blocks must hold the same letters and
the same text items on each page, with OCR and table models as well.

Where a bug of LiteParse is fixed here (DIFFERENCES.md), fixtures/fixed/blocks has the file that ./bp must match instead.
To save those from ./bp, by the name of the PDF: compare_blocks.py --save-fixed NAME..."""
import collections, concurrent.futures, gzip, hashlib, json, os, pathlib, re, subprocess, sys, tempfile

import make_table_model
from ocr_stand_in import StandIn

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/blocks"
FIXED = ROOT / "fixtures/fixed/blocks"
lib = str(ROOT / "vendor/lib")
# LiteParse would ask a proxy for the stand-in
env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy") and k != "LITEPARSE_FONT_DB_DIR"}
env |= {"LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
PLAIN = ["--no-ocr", "--no-ocr --image-mode off --keep-headers-footers"]
WITH_MODEL = {"receipt_scan", "sample", "sample_rotated_90cw", "tex_math_operators", "made_up_tables", "borderless_tables"}
# answers of the stand-in; one is the text of a scan that lies at a slant
WITH_OCR = {"receipt_scan": ["skewed", "lines"], "ocr_signals_1": ["skewed", "lines"], "sample_rotated_90cw": ["skewed"]}
MODELS = tempfile.TemporaryDirectory()
models = make_table_model.write(MODELS.name)


def cases_of(pdf, everything=False):
    out = list(PLAIN)
    if everything or pdf.stem in WITH_MODEL: out += [f"--no-ocr MODEL:{m}" for m in sorted(models)]
    return out + [f"OCR:{path}" for path in (["skewed"] if everything else WITH_OCR.get(pdf.stem, []))]


def run(program, pdf, case, is_old=True):
    server = None
    args = []
    for word in case.split():
        if word.startswith("MODEL:"): args += ["--table-model", str(models[word[6:]])]
        elif word.startswith("OCR:"):
            server = StandIn()
            args += ["--ocr-server-url", server.url("/" + word[4:]), "--num-workers", "1"]
        else: args.append(word)
    try:
        p = subprocess.run([program, "parse", pdf, "-q", "--format", "json", "--extract-blocks", *args, *(["--old-paragraphs"] if is_old and program == ROOT / "bp" else [])], capture_output=True, env=env, timeout=120)
    except subprocess.TimeoutExpired:
        return {"exit": "timeout", "blocks": None, "digest": ""}
    finally:
        if server: server.shutdown(); server.server_close()
    pages = json.loads(p.stdout)["pages"] if p.returncode == 0 else []
    return {"exit": p.returncode, "blocks": [page["blocks"] for page in pages], "digest": hashlib.sha256(p.stdout).hexdigest()}


def difference(want, got, path=""):
    """The first place where two results differ."""
    if type(want) is type(got) and isinstance(want, dict):
        for k in sorted(want.keys() | got.keys()):
            if found := difference(want.get(k), got.get(k), f"{path}.{k}"): return found
    elif type(want) is type(got) and isinstance(want, list):
        for i, (a, b) in enumerate(zip(want, got)):
            if found := difference(a, b, f"{path}[{i}]"): return found
        if len(want) != len(got): return f"{path}: {len(got)} not {len(want)}"
    elif json.dumps(want) != json.dumps(got): return f"{path}: {json.dumps(got)[:150]} not {json.dumps(want)[:150]}"


def letters(value, with_markers=True):
    """The letters in blocks, without the marks of their print."""
    if isinstance(value, list):
        # a name over several columns of a table stands in each of them
        once = [v for i, v in enumerate(value) if not (i and isinstance(v, dict) and v.get("text_item_indices") and v.get("text_item_indices") == value[i - 1].get("text_item_indices"))]
        return sum((letters(v, with_markers) for v in once), collections.Counter())
    if not isinstance(value, dict): return collections.Counter()
    text = f"{with_markers and value.get('marker') or ''} {value.get('text') or ''}"
    out = collections.Counter(c for c in re.sub("</?(?:u|sup|sub)>", "", text) if c.isalnum())
    return sum((letters(v, with_markers) for v in value.values()), out)


def places(value):
    """The text items that blocks are made of."""
    if isinstance(value, list): return set().union(*map(places, value))
    return set(value.get("text_item_indices") or []).union(*map(places, value.values())) if isinstance(value, dict) else set()


def lost(old, new):
    """What the blocks of the default way lack or repeat of those of LiteParse's way, on the first page that differs."""
    if old["exit"] != new["exit"]: return f"exit {new['exit']}"
    for n, (a, b) in enumerate(zip(old["blocks"], new["blocks"], strict=True)):
        # LiteParse's way drops the number of an item that it takes for a title
        lacks, more = letters(a) - letters(b), letters(b, False) - letters(a)
        if lacks or more or places(a) != places(b): return f"page {n + 1}: lacks {str(dict(lacks))[:150]}, has more {str(dict(more))[:150]}, items {places(a) ^ places(b) or 'the same'}"


def pack(all): return gzip.compress(json.dumps(all, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)


def main():
    args = sys.argv[1:]
    pdfs = {p.stem: p for p in sorted(ROOT.glob("fixtures/*/*.pdf"))}
    mode = args[0] if args else ""
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        each = lambda work, jobs: zip(jobs, pool.map(lambda j: work(*j), jobs))
        if mode == "--save" and len(args) == 2 or mode == "--save-fixed" and len(args) > 1:
            program, folder = (args[1], DIR) if mode == "--save" else (ROOT / "bp", FIXED)
            folder.mkdir(parents=True, exist_ok=True)
            saved = {}
            jobs = [(pdf, c) for name, pdf in pdfs.items() if mode == "--save" or name in args[1:] for c in cases_of(pdf)]
            for (pdf, case), did in each(lambda p, c: run(program, p, c), jobs): saved.setdefault(pdf.stem, {})[case] = did
            for name, all in saved.items(): (folder / f"{name}.json.gz").write_bytes(pack(all))
            return 0
        bad = blocks = 0
        if mode == "--with" and len(args) > 2:
            jobs = [(pathlib.Path(p), c) for p in args[2:] for c in cases_of(pathlib.Path(p), True)]
            found = each(lambda p, c: (run(args[1], p, c), run(ROOT / "bp", p, c)), jobs)
        elif not mode:
            read = lambda file: json.loads(gzip.decompress(file.read_bytes()))
            want = {}
            for file in sorted(DIR.glob("*.json.gz")):
                ours = FIXED / file.name
                want[file.name.removesuffix(".json.gz")] = read(ours if ours.exists() else file)
                if ours.exists() and read(ours) == read(file):
                    bad += 1
                    print(f"{file.name} in fixtures/fixed says what LiteParse's says, so it has no reason to be there")
            jobs = [(pdfs[name], case) for name, all in want.items() for case in all]
            assert set(jobs) == {(p, c) for p in pdfs.values() for c in cases_of(p)}, "a PDF of fixtures has no saved blocks"
            found = ((job, (want[job[0].stem][job[1]], got)) for job, got in each(lambda p, c: run(ROOT / "bp", p, c), jobs))
        else: sys.exit(__doc__)
        ways = {}
        if not mode:
            found = list(found)
            ways = dict(each(lambda p, c: run(ROOT / "bp", p, c, False), jobs))
        for (pdf, case), (theirs, got) in found:
            if ways and (why := lost(got, ways[pdf, case])):
                bad += 1
                print(f"FAIL {pdf.name} {case}, paragraphs cut in our way\n  {why}")
                continue
            blocks += sum(map(len, theirs["blocks"] or []))
            if why := difference(theirs, got):
                bad += 1
                print(f"FAIL {pdf.name} {case}\n  {why}")
        print(f"{len(jobs) - bad} of {len(jobs)} parses equal, with {blocks} blocks")
        return 1 if bad else 0


sys.exit(main())
