#!/usr/bin/env python3
"""Compare what ./bp's table model reads of pages and finds in them with LiteParse's (fixtures/table_model).

The models are made up by scripts/make_table_model.py. NAME.json.gz holds, for a PDF of fixtures/ and each model, what
the model reads of each page, the tables, blocks, kinds of text and lines, and digests of the parses with
--table-model. It leaves out the scores behind them to stay small, which the other modes compare. To save them again
from a LiteParse build: compare_table_model.py --save LITEPARSE DUMP_TABLE_MODEL (see scripts/dump_table_model.rs).
To compare other PDFs: compare_table_model.py --with LITEPARSE DUMP_TABLE_MODEL PDF..., with --model FILE for a model
of your own. Where a parse differs on purpose (DIFFERENCES.md), fixtures/fixed/table_model.json has the digest that
./bp must match instead. To save those, by the name of the PDF: compare_table_model.py --save-fixed NAME...
-v shows the first differences of each page."""
import concurrent.futures, difflib, gzip, hashlib, json, os, pathlib, subprocess, sys, tempfile

import make_table_model

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "fixtures/table_model"
FIXED = ROOT / "fixtures/fixed/table_model.json"
# the pages after layout that differ, by PDF, model and page
FIXED_PAGES = ROOT / "fixtures/fixed/table_model_pages.json.gz"
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
FORMATS = ("json", "markdown", "text")
SAVED = ("complexity/ocr_signals_1.pdf", "markdown/made_up_pages.pdf", "pdf/diagonal_text.pdf", "pdf/filled_acroform.pdf",
         "pdf/receipt_scan.pdf", "pdf/sample.pdf", "pdf/sample_rotated_90cw.pdf", "pdf/tex_math_operators.pdf",
         "ruled_tables/made_up_tables.pdf", "text_tables/borderless_tables.pdf")
# sums of thousands of products, added in another order, and sines and exponents that differ in the last place
LOOSE = {"probs": 1e-4, "prec": 2e-3}


def tidy(page):
    """LiteParse's lists as the structs of bp's side."""
    for u in (page.get("read") or {}).get("units") or []:
        u["words"] = [dict(zip(("x0", "x1", "text"), w)) if isinstance(w, list) else w for w in u.get("words") or []]
    image = (page.get("read") or {}).get("image")
    if isinstance(image, list): page["read"]["image"] = dict(zip(("width", "height", "scale", "pixels"), image))
    for t in page["tables"]:
        t["cells"] = [dict(zip(("r0", "c0", "r1", "c1", "text", "bx"), c)) if isinstance(c, list) else c for c in t["cells"]]
    for key, names in ("classes", ("bbox", "chars", "probs")), ("blocks", ("bbox", "class", "text", "prec")), ("lines", ("text", "bbox")):
        page[key] = [dict(zip(names, x)) if isinstance(x, list) else x for x in page[key]]
    return page


def diffs(want, got, path="", slack=2e-6):
    if isinstance(want, bool) or isinstance(got, bool) or not want or not got:
        if (want or None) != (got or None) and not (isinstance(want, (int, float)) and isinstance(got, (int, float)) and abs(want - got) <= slack):
            yield path, want, got
    elif isinstance(want, (int, float)) and isinstance(got, (int, float)):
        if abs(want - got) > slack * max(1, abs(want), abs(got)):
            yield path, want, got
    elif isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got):
            yield path + ".length", len(want), len(got)
        for i, (a, b) in enumerate(zip(want, got)):
            yield from diffs(a, b, f"{path}[{i}]", slack)
    elif isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(want.keys() | got.keys()):
            yield from diffs(want.get(k), got.get(k), f"{path}.{k}" if path else k, LOOSE.get(k, slack))
    elif want != got:
        yield path, want, got


def brief(page):
    """A page without the scores."""
    page = dict(page)
    if page.get("read"): page["read"] = {**page["read"], "units": [{k: v for k, v in u.items() if k != "words"} for u in page["read"]["units"]]}
    page["classes"] = [{"chars": c["chars"], "best": max(range(len(c["probs"])), key=c["probs"].__getitem__)} for c in page["classes"]]
    page["blocks"] = [{k: v for k, v in b.items() if k != "prec"} for b in page["blocks"]]
    return page


def run(*command):
    p = subprocess.run([str(c) for c in command], capture_output=True, env=env, timeout=600)
    return p.returncode, p.stdout.decode()


def lines_of(answer): return [tidy(json.loads(l)) for l in answer[1].split("\n") if l]


def parses(program, pdf, model):
    return {f: run(program, "parse", pdf, "--no-ocr", "-q", "--format", f, "--table-model", model, *(["--old-paragraphs"] if program == ROOT / "bp" else [])) for f in FORMATS}


def digest(answer): return [answer[0], hashlib.sha256(answer[1].encode()).hexdigest()]


def compare(want_pages, got, want_parses, got_parses, saved):
    notes = [] if got[0] == 0 else [f"dump: exit {got[0]}"]
    pages = lines_of(got)
    if saved: pages = [brief(p) for p in pages]
    if len(pages) != len(want_pages): notes.append(f"{len(pages)} of {len(want_pages)} pages")
    for w, g in zip(want_pages, pages):
        found = list(diffs(w, g))
        notes += [f"page {w['page']}: {p} {str(b)[:90]!r} not {str(a)[:90]!r} ({len(found)} differences)" for p, a, b in found[:4]]
    for f in FORMATS:
        (wc, w), (gc, g) = want_parses[f], got_parses[f]
        if saved:
            if digest((gc, g)) != [wc, w]: notes.append(f"{f}: the parse differs")
            continue
        if f == "json" and w != g:
            # bp writes numbers as LiteParse does, but the model's may differ in the last place
            found = list(diffs(json.loads(w or "null"), json.loads(g or "null")))
            if found: notes.append(f"json: {found[0]}"[:300])
        elif w != g:
            notes.append(f"{f}: " + " | ".join(list(difflib.unified_diff(w.split("\n"), g.split("\n"), lineterm="", n=0))[3:7])[:300])
        if wc != gc: notes.append(f"{f}: exit {gc} not {wc}")
    return notes


def main():
    args = sys.argv[1:]
    verbose = "-v" in args
    if verbose: args.remove("-v")
    own = None
    if "--model" in args:
        i = args.index("--model")
        own = args[i + 1]
        del args[i:i + 2]
    mode = args[0] if args else ""
    with tempfile.TemporaryDirectory() as tmp:
        models = {pathlib.Path(own).stem: pathlib.Path(own)} if own else make_table_model.write(tmp)
        if mode == "--with": pdfs = [pathlib.Path(p) for p in args[3:]]
        else: pdfs = sorted(ROOT / "fixtures" / p for p in SAVED)
        jobs = [(p, m) for p in pdfs for m in models]

        def theirs(pdf, m):
            dump = run(args[2], pdf, models[m])
            return {"pages": lines_of(dump), "exit": dump[0], "parses": parses(args[1], pdf, models[m])}

        if mode == "--save":
            DIR.mkdir(exist_ok=True)
            with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
                found = dict(zip(jobs, pool.map(lambda j: theirs(*j), jobs)))
            for p in pdfs:
                # models read the same of a page, so that is kept once
                reads, by_model = [], {}
                for m in models:
                    t = found[p, m]
                    pages = [brief(x) for x in t["pages"]]
                    for x in pages:
                        if x["read"] not in reads: reads.append(x["read"])
                        x["read"] = reads.index(x["read"])
                    by_model[m] = {"pages": pages, "parses": {f: digest(a) for f, a in t["parses"].items()}}
                text = json.dumps({"reads": reads, "models": by_model}, ensure_ascii=False, separators=(",", ":"))
                (DIR / f"{p.stem}.json.gz").write_bytes(gzip.compress(text.encode(), 9, mtime=0))
            print(f"saved {len(pdfs)} files")
            return

        fixed = json.loads(FIXED.read_text()) if FIXED.exists() else {}
        fixed_pages = json.loads(gzip.decompress(FIXED_PAGES.read_bytes())) if FIXED_PAGES.exists() else {}

        def saved_pages(pdf, m):
            s = json.loads(gzip.decompress((DIR / f"{pdf.stem}.json.gz").read_bytes()))
            pages = s["models"][m]["pages"]
            for x in pages: x["read"] = s["reads"][x["read"]]
            return pages

        if mode == "--save-fixed":
            for pdf, m in jobs:
                if pdf.stem not in args[1:]: continue
                theirs_saved = json.loads(gzip.decompress((DIR / f"{pdf.stem}.json.gz").read_bytes()))["models"][m]["parses"]
                ours = {f: digest(a) for f, a in parses(ROOT / "bp", pdf, models[m]).items()}
                if differ := {f: d for f, d in ours.items() if d != theirs_saved[f]}: fixed.setdefault(pdf.stem, {})[m] = differ
                else: fixed.get(pdf.stem, {}).pop(m, None)
                ours_pages = [brief(x) for x in lines_of(run(ROOT / "bp", "dump", pdf, "--table-model", models[m]))]
                differ = {str(w["page"]): g for w, g in zip(saved_pages(pdf, m), ours_pages) if any(diffs(w, g))}
                fixed_pages.setdefault(pdf.stem, {})[m] = differ
            FIXED.write_text(json.dumps(fixed, indent=1) + "\n")
            fixed_pages = {p: found for p, found in fixed_pages.items() if any(found.values())}
            if fixed_pages: FIXED_PAGES.write_bytes(gzip.compress(json.dumps(fixed_pages, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
            return

        def saved(pdf, m):
            s = json.loads(gzip.decompress((DIR / f"{pdf.stem}.json.gz").read_bytes()))
            t = s["models"][m]
            ours = fixed_pages.get(pdf.stem, {}).get(m, {})
            t["pages"] = [ours.get(str(x["page"]), x) for x in saved_pages(pdf, m)]
            t["parses"].update(fixed.get(pdf.stem, {}).get(m, {}))
            return t

        def check(job):
            pdf, m = job
            want = theirs(pdf, m) if mode == "--with" else saved(pdf, m)
            got = run(ROOT / "bp", "dump", pdf, "--table-model", models[m])
            return compare(want["pages"], got, want["parses"], parses(ROOT / "bp", pdf, models[m]), mode != "--with"), want

        bad = tables = blocks = 0
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            for (pdf, m), (notes, want) in zip(jobs, pool.map(check, jobs)):
                bad += bool(notes)
                t, b = (sum(len(p[k]) for p in want["pages"]) for k in ("tables", "blocks"))
                tables, blocks = tables + t, blocks + b
                if notes or verbose: print(f"{'DIFF' if notes else 'ok  '} {pdf.stem} with {m}: {len(want['pages'])} pages, {t} tables, {b} blocks")
                for n in notes[:12] if verbose else []: print("       " + n)
        print(f"{len(jobs) - bad} of {len(jobs)} the same, with {tables} tables and {blocks} blocks")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
