#!/usr/bin/env python3
"""Compare what the Python and Node packages give with what LiteParse's own give, field by field.

  compare_packages.py --with LITEPARSE [-v] [FILE...]     without a file, all PDFs of fixtures

LITEPARSE is a checkout with both of its packages built in place (packages/README.md says how). scripts/build_packages.sh
puts ./bp into ours, whose Node half needs `npm run build` after a change. The same calls are made of each: parses with many options, batches, complexity, screenshots,
searches, pages of the caller's own, options and wrong options. Each document and kind of call gets a process of its
own, because in LiteParse what PDFium drew before changes later pictures.

Where a bug of LiteParse is fixed here (DIFFERENCES.md), differences are expected; they are still shown."""
import argparse, json, os, pathlib, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ocr_stand_in import StandIn

ROOT = pathlib.Path(__file__).resolve().parent.parent
args = argparse.ArgumentParser()
args.add_argument("--with", dest="reference", type=pathlib.Path, required=True)
args.add_argument("-v", action="store_true", help="show the first difference of each call")
args.add_argument("pdfs", nargs="*", type=pathlib.Path)
args = args.parse_args()
theirs = args.reference.resolve() / "packages"
if list(theirs.glob("node/node_modules/@llamaindex/liteparse-*")):
    sys.exit("LiteParse's Node package would load the release in node_modules/@llamaindex, not the build: remove it")
env = {**os.environ, "LD_LIBRARY_PATH": str(ROOT / "vendor/lib")}

PARSES = {
    "json": {},
    "markdown": {"output_format": "markdown", "extract_images": True, "image_mode": "embed"},
    "extras": {
        "output_format": "markdown", "extract_annotations": True, "extract_form_fields": True,
        "extract_structure_tree": True, "extract_xfa_packets": True, "extract_document_metadata": True,
        "extract_content_bounds": True, "extract_vector_graphics": True, "extract_text_metadata": True,
        "emit_word_boxes": True, "include_complexity": True, "continue_on_page_error": True},
    "blocks": {"extract_blocks": True, "output_format": "markdown", "image_mode": "off"},
    "pictures": {
        "extract_screenshots": True, "detect_screenshot_rects": True, "render_form_fields": True, "dpi": 72.5},
    "cut": {
        "output_format": "text", "target_pages": "1-2", "skip_diagonal_text": True, "keep_clipped_text": True,
        "normalize_punctuation": False, "preserve_very_small_text": True, "keep_headers_footers": True,
        "extract_links": False},
}
CONFIGS = [
    {}, {"output_format": "md", "image_mode": "none", "dpi": 100.1, "num_workers": 7},
    {"ocr_backend": "OCRIA_NANO"}, {"ocr_backend": "ocria-nano", "ocr_server_url": "http://x"}, {"ocr_backend": "x"},
    {"output_format": "yaml"}, {"image_mode": "wrong", "max_pages": 0, "password": "p", "quiet": True},
    {"ocr_server_headers": {"A": "b", "C": "d"}, "ocr_request_fields": {"x": "y"}, "ocr_hedge_delays_ms": [0, 50]},
    {"ocr_server_headers": {}, "tessdata_path": "/t", "table_model": "/m", "image_output_dir": "/i"},
    {"parse_timeout": 5}, {"pool_size": 0}, {"pool_size": 1, "parse_timeout": 0},
]  # LiteParse without Tesseract has OCR off, so they all say whether it is on


# with the default LiteParse can't say
OWN_OPTIONS = {"svg_linked_pictures": "False", "svgLinkedPictures": False, "office_reader": "'auto'", "officeReader": "auto",
               "include_hidden_cells": "False", "includeHiddenCells": False,
               "pdf_reader": "'auto'", "pdfReader": "auto", "ocr_data": "'best'", "ocrData": "best",
               "ocr_cache": "None", "old_tables": "False", "oldTables": False,
               "old_paragraphs": "False", "oldParagraphs": False}


def camel(name):
    first, *rest = name.split("_")
    return first + "".join(part.capitalize() for part in rest)


def cases_of(pdf, url):
    """Groups of calls of the Python packages; those of one group share a process."""
    quiet = {"quiet": True, "ocr_enabled": False}
    parse = lambda options, **more: {"call": "parse", "options": {**quiet, **options}, "file": pdf, **more}
    for name, options in PARSES.items():
        yield name, [parse(options)]
    crop = {"crop_box": [0.1, 0.05, 0.2, 0.333], "page_orientation_corrections": [[1, 90], [2, 180]]}
    ocr = {
        "ocr_enabled": True, "ocr_server_url": url, "ocr_server_headers": {"X-A": "1"}, "num_workers": 1,
        "ocr_request_fields": {"mode": "fast"}, "ocr_page_request_fields": {1: {"mode": "slow"}}}
    yield "crop", [parse(crop, bytes=True)]
    yield "ocr", [parse(ocr)]
    batches = lambda options, **more: parse(options, call="parse_batches", **more)
    yield "batches", [
        batches({}, argument={"batch_size": 1}), batches({"output_format": "markdown"}, bytes=True),
        batches({"target_pages": "1"}), batches({}, argument={"batch_size": 0})]
    yield "complexity", [parse({}, call="is_complex"), parse({"max_pages": 1}, call="is_complex", bytes=True)]
    shots = lambda **more: parse({"dpi": 50.5, "detect_screenshot_rects": True}, call="screenshot", **more)
    yield "screenshot", [shots()]
    yield "screenshot 1", [shots(argument={"page_numbers": [1, 99]}, bytes=True)]


def without_document(folder):
    rng = random.Random(1)
    words = ["Total", "total due", "İstanbul", "0°C", "to", "70°C", "ß", "a", "", " ", "naïve", "ΣΑΣ"]
    broken = folder / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 not a pdf")
    yield "options", [{"call": "config", "options": {"ocr_enabled": True, **options}} for options in CONFIGS]
    for name in [broken, folder / "missing.pdf"]:
        yield f"error {name.name}", [
            {"call": call, "options": {"quiet": True}, "file": str(name)}
            for call in ["parse", "parse_batches", "is_complex", "screenshot"]]
    searches = []
    for _ in range(3000):
        items, x = [], 0.0
        for _ in range(rng.randrange(7)):
            x += rng.choice([0, 0.1, 3.6, 3.7, 9])
            item = {"text": rng.choice(words), "x": x, "y": rng.choice([0, 5.9, 6.1]), "width": 9.7, "height": 11.3}
            if rng.random() < 0.7:
                item |= {"font_name": "F", "font_size": rng.choice([12, 11.9])}
            x += 9.7
            items.append(item)
        joined = rng.choice(["", " "]).join(item["text"] for item in items[1:4])
        phrase = rng.choice([joined, joined.upper(), joined[1:-1], rng.choice(words)])
        searches.append({"call": "search", "argument": {
            "items": items, "phrase": phrase, "case_sensitive": rng.random() < 0.3}})
    yield "search", searches


def to_node(case):
    """The same call of the Node packages."""
    case = json.loads(json.dumps(case))
    options = {camel(name): value for name, value in case.get("options", {}).items()}
    if "cropBox" in options:
        options["cropBox"] = dict(zip(["top", "right", "bottom", "left"], options["cropBox"]))
    if "pageOrientationCorrections" in options:
        options["pageOrientationCorrections"] = [
            {"page": page, "angle": angle} for page, angle in options["pageOrientationCorrections"]]
    if "parseTimeout" in options:
        options["parseTimeoutMs"] = options.pop("parseTimeout") * 1000
    call = "config" if case["call"] == "config" else camel(case["call"])
    out = {**case, "call": call, "options": options}
    argument = case.get("argument")
    if call == "search":
        # LiteParse's Node package insists on `words`
        items = [{"words": [], **{camel(name): value for name, value in item.items()}} for item in argument["items"]]
        options = {"phrase": argument["phrase"], "caseSensitive": argument["case_sensitive"]}
        out["argument"] = {"items": items, "options": options}
    elif argument is not None:
        out["argument"] = argument.get("page_numbers") or {camel(name): value for name, value in argument.items()}
    return out


def pages_of_the_caller():
    rng = random.Random(2)
    number = lambda top: round(rng.uniform(0, top), rng.choice([0, 1, 3, 9]))
    for output_format in ["json", "markdown", "text"]:
        cases = []
        for _ in range(60):
            pages = []
            for page in range(rng.randrange(4)):
                items = []
                for row in range(rng.randrange(25)):
                    for column in range(rng.randrange(1, 4)):
                        item = {"text": rng.choice(["Total", "1.", "•", "Heading", "12.50", "x" * 30, "the end."]),
                                "x": 40 + column * 150 + number(1), "y": 40 + row * 14 + number(1), "width": number(120),
                                "height": 10.1, "words": []}
                        more = {"fontName": "Arial-Bold", "fontSize": 9.9, "rotation": 90, "confidence": 0.3,
                                "mcid": 4, "fillColor": "ff0000", "fontWeight": 700, "charCodes": [1, 2]}
                        items.append(item | {k: v for k, v in more.items() if rng.random() < 0.2})
                graphics = []
                for _ in range(rng.randrange(9)):
                    y = number(700)
                    graphics.append(rng.choice([
                        {"kind": "stroke", "x1": 40, "y1": y, "x2": 500, "y2": y, "lineWidth": 1.1},
                        {"kind": "stroke", "x1": 40, "y1": 40, "x2": 40, "y2": y, "strokeColor": "000000"},
                        {"kind": "rect", "x": 40, "y": y, "width": 400, "height": number(90), "hasFill": True},
                        {"kind": "rect", "x": 40, "y": y, "width": 99, "hasStroke": True, "strokeColor": "00ff00"},
                        {"kind": "rect", "fillColor": "0000ff"}, {"kind": "other", "x": 1}]))
                pages.append({"pageNumber": page + rng.randrange(1, 3), "pageWidth": 612, "pageHeight": 792.1,
                              "textItems": items, **({"graphics": graphics} if graphics else {})})
            cases.append({"call": "parsePages", "options": {"outputFormat": output_format, "quiet": True}, "argument": pages})
        yield f"parsePages {output_format}", cases


PYTHON = [sys.executable, str(ROOT / "scripts/dump_package.py")]
NODE = ["node", str(ROOT / "scripts/dump_package.mjs")]
PROGRAMS = {
    "python": ([*PYTHON, str(theirs / "python"), "liteparse"], [*PYTHON, str(ROOT / "packages/python"), "bloodparse"]),
    "node": ([*NODE, str(theirs / "node/dist/lib.js")], [*NODE, str(ROOT / "packages/node/dist/lib.js")]),
}


def difference(a, b, path=""):
    """The first place where two results differ."""
    if type(a) is type(b) and isinstance(a, dict):
        for key in [*a, *(key for key in b if key not in a)]:
            if a.get(key, "(none)") != b.get(key, "(none)"):
                return difference(a.get(key, "(none)"), b.get(key, "(none)"), f"{path}.{key}")
    if type(a) is type(b) and isinstance(a, list) and len(a) == len(b):
        i = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
        return difference(a[i], b[i], f"{path}[{i}]")
    return f"{path}: {str(a)[:200]!r} is {str(b)[:200]!r} here"


def compare(job):
    language, name, cases = job
    # ours cuts text into paragraphs in LiteParse's way for this, where it parses
    old = {"oldParagraphs" if language == "node" else "old_paragraphs": True}
    is_parse = lambda case: case["call"].startswith("parse")
    ours = [{**case, "options": {**(case.get("options") or {}), **old}} if is_parse(case) else case for case in cases]
    texts = ["".join(json.dumps(case) + "\n" for case in some) for some in (cases, ours)]
    runs = [subprocess.run(program, input=text, capture_output=True, text=True, env=env) for program, text in zip(PROGRAMS[language], texts)]
    lines = [run.stdout.splitlines() for run in runs]
    if not len(lines[0]) == len(lines[1]) == len(cases):
        return [f"{len(lines[0])} and {len(lines[1])} answers to {len(cases)} calls: {runs[0].stderr[-300:]} {runs[1].stderr[-300:]}"]
    pairs = [(json.loads(a), without_own_parts(json.loads(b))) for a, b in zip(*lines)]
    return [
        f"{case['call']} {i}{difference(a, b)}" for i, (case, (a, b)) in enumerate(zip(cases, pairs)) if a != b]


def without_own_parts(answer):
    """The answer without what LiteParse doesn't have, if it is as it should be: options of `config`, and no warnings."""
    def strip(value):
        if isinstance(value, list):
            return [strip(v) for v in value]
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if k != "warnings" or v != []}
        return value
    answer = strip(answer)
    result = answer.get("result")
    if isinstance(result, dict):
        answer["result"] = {k: v for k, v in result.items() if k not in OWN_OPTIONS or v != OWN_OPTIONS[k]}
    return answer


server = StandIn()
url = f"http://127.0.0.1:{server.server_address[1]}"
pdfs = [pdf.resolve() for pdf in args.pdfs] or sorted((ROOT / "fixtures").rglob("*.pdf"))
folder = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / f"compare-packages-{os.getpid()}"
folder.mkdir()
groups = [(f"{pdf.stem} {name}", cases) for pdf in pdfs for name, cases in cases_of(str(pdf), url + "/lines")]
groups += without_document(folder)
jobs = [job for name, cases in groups for job in (
    ("python", name, cases), ("node", name, [to_node(case) for case in cases]))]
jobs += [("node", name, cases) for name, cases in pages_of_the_caller()]
bad = 0
with ThreadPoolExecutor(os.cpu_count()) as pool:
    for (language, name, _), found in zip(jobs, pool.map(compare, jobs)):
        bad += len(found)
        for text in found if args.v else found[:1]:
            print(f"{language} {name}: {text}")
calls = sum(len(cases) for _, _, cases in jobs)
print(f"{calls - bad} of {calls} calls give what LiteParse's packages give")
(folder / "broken.pdf").unlink()
folder.rmdir()
sys.exit(bad > 0)
