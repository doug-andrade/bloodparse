#!/usr/bin/env python3
"""Compare the text, JSON and Markdown ./bp prints with the saved LiteParse outputs, byte for byte.

This and the other checks that compare Markdown or layout blocks with LiteParse's read with --old-paragraphs, as LiteParse
cuts text into paragraphs, titles and lists in another way than ./bp does by default. That way is compared here too, with
ours in fixtures/paragraphs, which has the PDFs where it differs. For all others it must give the same as --old-paragraphs,
and for all, its layout blocks must hold the same text. To save those after looking at each: compare.py --save-paragraphs

The PDFs in fixtures/shapes are read with the glyph shapes in fixtures/shapes/db, which scripts/dump_shapes.rs made; only
their text and JSON are saved. fixtures/markdown has the Markdown of generated PDFs, those of the other checks included.
On a Mac, scripts/without_mac_fonts.sh has to run this, as the saved outputs are those without its fonts.
Where the output differs on purpose (DIFFERENCES.md), fixtures/fixed/markdown has the file that ./bp must match instead. To
save those from ./bp, by the name of the PDF: compare.py --save-fixed NAME...
To compare with a LiteParse build instead of the saved outputs, with the fonts of this system: compare.py --with LITEPARSE [PDF...]"""
import difflib, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXED = ROOT / "fixtures/fixed/markdown"
PARAGRAPHS = ROOT / "fixtures/paragraphs"
lib = str(ROOT / "vendor/lib")
env = {**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
bad = 0
env.pop("LITEPARSE_FONT_DB_DIR", None)
with_shapes = {**env, "LITEPARSE_FONT_DB_DIR": str(ROOT / "fixtures/shapes/db")}
ALL = {"text": "txt", "json": "json", "markdown": "md"}
MARKDOWN = {"markdown": "md"}
cases = [(pdf, ROOT / "fixtures/expected", env, ALL) for pdf in sorted((ROOT / "fixtures/pdf").glob("*.pdf"))]
cases += [(pdf, pdf.parent, with_shapes, {"text": "txt", "json": "json"}) for pdf in sorted((ROOT / "fixtures/shapes").glob("*.pdf"))]
for folder in ("markdown", "text_tables", "ruled_tables", "extras"):
    cases += [(pdf, ROOT / "fixtures/markdown", env, MARKDOWN) for pdf in sorted((ROOT / "fixtures" / folder).glob("*.pdf"))]


def blocks_hold(pdf, *options):
    """The places of the text items in the layout blocks of each page."""
    run = subprocess.run([ROOT / "bp", "parse", pdf, "--no-ocr", "--quiet", "--format", "json", "--extract-blocks", *options], capture_output=True, env=env)
    return [{i for block in page["blocks"] for i in block["text_item_indices"]} for page in json.loads(run.stdout)["pages"]]


def check_paragraphs(pdf, old):
    """Whether the default way gives what is saved, or else the same as LiteParse's way, `old`, and loses no text."""
    saved = PARAGRAPHS / f"{pdf.stem}.md"
    run = subprocess.run([ROOT / "bp", "parse", pdf, "--no-ocr", "--quiet", "--format", "markdown"], capture_output=True, env=env)
    if save_paragraphs:
        if run.stdout == old: saved.unlink(missing_ok=True)
        else: saved.write_bytes(run.stdout)
    want = saved.read_bytes() if saved.exists() else old
    is_same = run.returncode == 0 and run.stdout == want
    is_whole = blocks_hold(pdf) == blocks_hold(pdf, "--old-paragraphs")
    print(f"{'ok  ' if is_same and is_whole else 'FAIL'} {pdf.stem}.md, paragraphs cut in our way{' (saved)' if saved.exists() else ''}{'' if is_whole else ': its blocks lack text'}")
    if not is_same:
        a, b = (s.decode(errors="replace").splitlines() for s in (want, run.stdout))
        print("\n".join(list(difflib.unified_diff(a, b, "saved", "bp", n=0, lineterm=""))[:20]), run.stderr.decode(errors="replace")[-300:])
    return is_same and is_whole


reference = None
save_paragraphs = sys.argv[1:] == ["--save-paragraphs"]
if save_paragraphs: PARAGRAPHS.mkdir(exist_ok=True)
save_fixed = sys.argv[2:] if sys.argv[1:2] == ["--save-fixed"] else []
if sys.argv[1:2] == ["--with"]:
    reference = pathlib.Path(sys.argv[2]).resolve()
    if sys.argv[3:]:
        cases = [(pathlib.Path(pdf), None, env, ALL) for pdf in sys.argv[3:]]
for pdf, saved, env, formats in cases:
    for name, extension in formats.items():
        args = ["parse", pdf, "--no-ocr", "--quiet", "--format", name]
        run = subprocess.run([ROOT / "bp", *args, "--old-paragraphs"], capture_output=True, env=env)
        want = subprocess.run([reference, *args], capture_output=True, env=env).stdout if reference else (saved / f"{pdf.stem}.{extension}").read_bytes()
        fixed = FIXED / f"{pdf.stem}.{extension}"
        is_fixed = not reference and saved.name == "markdown"
        if is_fixed and pdf.stem in save_fixed:
            FIXED.mkdir(parents=True, exist_ok=True)
            fixed.write_bytes(run.stdout)
        is_fixed = is_fixed and fixed.exists()
        if is_fixed:
            if fixed.read_bytes() == want:
                bad += 1
                print(f"{fixed.name} in fixtures/fixed says what LiteParse's says, so it has no reason to be there")
            want = fixed.read_bytes()
        ok = run.returncode == 0 and run.stdout == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pdf.stem}.{extension}: {len(want)} bytes, exit {run.returncode}{' (fixed here, not as LiteParse)' if is_fixed else ''}")
        if not ok:
            a, b = (s.decode(errors="replace").splitlines() for s in (want, run.stdout))
            print("\n".join(list(difflib.unified_diff(a, b, "LiteParse", "bp", n=0, lineterm=""))[:20]), run.stderr.decode(errors="replace")[-300:])
        if name == "markdown" and not reference: bad += not check_paragraphs(pdf, run.stdout)
sys.exit(bool(bad))
