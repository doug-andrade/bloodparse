#!/usr/bin/env python3
"""Learns where paragraphs end and what is a title, and writes src/markdown/paragraph_trees.blood and title_trees.blood.

    train_paragraph_ends.py tagged WORK FOLDER       a page of each PDF in FOLDER whose own tags say what is a paragraph
    train_paragraph_ends.py marked WORK FILE...      the pages of parquet files of DocLayNet v1.2, whose blocks people marked
    train_paragraph_ends.py ends WORK BP             learns the ends from both, by what `BP dump --paragraph-ends` tells
    train_paragraph_ends.py titles WORK BP           learns the titles from the marked pages, with a BP that has the new ends

Build the program again after each of the last two. Needs lightgbm, numpy, pypdfium2, pikepdf and pyarrow, which nothing else here
does. Six tenths of the documents are learned from. `score_paragraphs.py` scores the others: two tenths, `b`, while working on
the rules, and two tenths, `c`, only for a final score.

The trees in the repository come from 2,701 random PDFs of the web, from CC-MAIN-2021-31-PDF-UNTRUNCATED
(https://digitalcorpora.org/corpora/file-corpora/cc-main-2021-31-pdf-untruncated/), and from the files 5, 15, 24, 37, 56 and 66 of the
72 for training of https://huggingface.co/datasets/docling-project/DocLayNet-v1.2. None of their text is in the trees, only numbers.
"""
import concurrent.futures
import ctypes
import hashlib
import json
import pathlib
import random
import re
import subprocess
import sys
import unicodedata

SOURCES = pathlib.Path(__file__).resolve().parent.parent / "src" / "markdown"
WORKERS = 4
# how many letters and digits on either side of an end tell where it is
NEAR = 12

# the kinds of DocLayNet
CAPTION, FOOTNOTE, FORMULA, ITEM, FOOTER, HEADER, PICTURE, SECTION, TABLE, TEXT, TITLE = range(1, 12)
TITLES = {SECTION, TITLE}
TEXTS = {CAPTION, FOOTNOTE, ITEM, SECTION, TEXT, TITLE}
EDGES = {FOOTER, HEADER}

# the facts that may only speak for an end as they grow (see `end_facts`), and those of titles for or against one
END_GROWS = {0, 1, 2, 9, 10, 11, 12, 44}
TITLE_GROWS, TITLE_FALLS = {0, 2, 3}, {18, 20}
END_FACTS, TITLE_FACTS = 47, 40


def letters(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if c.isalnum()).lower()


def part_of(name):
    """`a` to learn from, `b` to work with, `c` for the end. Pages of one document are in one part."""
    return "aaaaaabbcc"[int(hashlib.md5(name.encode()).hexdigest(), 16) % 10]


# ---- pages with tags

# tags within a line, whose text belongs to the block around it
INLINE = {"Span", "Link", "Reference", "Em", "Strong", "Quote", "Annot", "Lbl", "Sub", "Sup", "Code", "Formula", "Ruby", "Warichu",
          "NonStruct", "Private", "Note", "FENote", "BibEntry", "InlineShape", "LBody", "Hyperlink", "Artifact", "Footnote", "Endnote"}


def wide(function, *args):
    size = function(*args, None, 0)
    if size <= 2:
        return ""
    held = ctypes.create_string_buffer(size)
    function(*args, held, size)
    return held.raw[: size - 2].decode("utf-16le", "replace")


def page_texts(raw, page, text_page, holder, out, depth=0):
    """The text of each number of marked content on a page."""
    count = (raw.FPDFPage_CountObjects if depth == 0 else raw.FPDFFormObj_CountObjects)(holder)
    for i in range(count):
        thing = (raw.FPDFPage_GetObject if depth == 0 else raw.FPDFFormObj_GetObject)(holder, i)
        kind = raw.FPDFPageObj_GetType(thing)
        if kind == raw.FPDF_PAGEOBJ_FORM and depth < 4:
            page_texts(raw, page, text_page, thing, out, depth + 1)
        elif kind == raw.FPDF_PAGEOBJ_TEXT:
            size = raw.FPDFTextObj_GetText(thing, text_page, None, 0)
            if size > 2:
                held = (ctypes.c_ushort * (size // 2 + 1))()
                raw.FPDFTextObj_GetText(thing, text_page, held, size)
                out.setdefault(raw.FPDFPageObj_GetMarkedContentID(thing), []).append(bytes(held)[: size - 2].decode("utf-16le", "replace"))


def walk_tags(raw, element, is_single, texts, blocks, above, used):
    role = wide(raw.FPDF_StructElement_GetType, element) or "?"
    is_inline = role in INLINE
    if not is_inline or not blocks:
        blocks.append({"role": role, "path": [*above, role], "text": ""})
    own = len(blocks) - 1
    if is_single:
        for i in range(raw.FPDF_StructElement_GetMarkedContentIdCount(element)):
            number = raw.FPDF_StructElement_GetMarkedContentIdAtIndex(element, i)
            if number >= 0 and number not in used:
                used.add(number)
                blocks[-1 if is_inline else own]["text"] += "".join(texts.get(number, []))
    for i in range(raw.FPDF_StructElement_CountChildren(element)):
        number = raw.FPDF_StructElement_GetChildMarkedContentID(element, i)
        if number >= 0:
            if number in used:
                continue
            used.add(number)
            # text of an element that goes on after a block within it is a block of its own
            if not is_inline and own != len(blocks) - 1:
                blocks.append({"role": role, "path": [*above, role], "text": ""})
                own = len(blocks) - 1
            blocks[-1]["text"] += "".join(texts.get(number, []))
        else:
            child = raw.FPDF_StructElement_GetChildAtIndex(element, i)
            if child:
                walk_tags(raw, child, is_single, texts, blocks, above if is_inline else [*above, role], used)


def tagged_page(job):
    """The blocks of a page of a PDF by its tags, and the page alone without them."""
    import pikepdf
    import pypdfium2
    import pypdfium2.raw as raw

    path, work = job
    try:
        document = pypdfium2.PdfDocument(path)
        count = len(document)
        for number in random.Random(path.stem).sample(range(count), min(count, 4)):
            page = document[number]
            text_page = page.get_textpage()
            texts = {}
            page_texts(raw, page, text_page.raw, page.raw, texts)
            total = sum(len(re.sub(r"\W", "", "".join(t))) for t in texts.values())
            tree = raw.FPDF_StructTree_GetForPage(page.raw) if total >= 250 else None
            if not tree:
                continue
            blocks, used = [], set()
            for i in range(raw.FPDF_StructTree_CountChildren(tree)):
                child = raw.FPDF_StructTree_GetChildAtIndex(tree, i)
                if child:
                    walk_tags(raw, child, count == 1, texts, blocks, [], used)
            blocks = [b for b in blocks if re.search(r"\w", b["text"])]
            if len(blocks) < 3 or sum(len(re.sub(r"\W", "", b["text"])) for b in blocks) < 0.6 * total:
                continue
            with pikepdf.open(path) as whole:
                alone = pikepdf.new()
                alone.pages.append(whole.pages[number])
                if "/StructParents" in alone.pages[0].obj:
                    del alone.pages[0].obj["/StructParents"]
                alone.save(work / "tagged" / f"{path.stem}.pdf")
            (work / "tagged" / f"{path.stem}.json").write_text(json.dumps(blocks, ensure_ascii=False))
            return 1
    except Exception:  # half of the files of the web are broken in some way
        pass
    return 0


LONE_MARK = re.compile(r"^\s*(\(?\w{1,4}[.)]|[^\w\s]|o)\s*$")


def tagged_blocks(path):
    """Blocks of `kind` x (tables and such), h (titles), l (items of lists) or p, with their letters."""
    blocks = []
    for b in json.loads(path.read_text()):
        text, role, above = b["text"], b["role"], b["path"]
        if {"Table", "TOC", "TOCI"} & set(above) or role in ("Figure", "Artifact"):
            kind = "x"
        elif re.match(r"H\d?$|Title", role):
            kind = "h"
        else:
            kind = "l" if "LI" in above else "p"
        # a bullet that has a tag of its own
        if blocks and blocks[-1]["is_mark"] and kind == blocks[-1]["kind"]:
            blocks[-1].update(text=blocks[-1]["text"] + " " + text, letters=blocks[-1]["letters"] + letters(text), is_mark=False)
        else:
            blocks.append({"kind": kind, "text": text, "letters": letters(text), "is_mark": kind == "l" and bool(LONE_MARK.match(text))})
    return [b for b in blocks if b["letters"]]


def ends_of(blocks):
    """All letters of the blocks, the places where one ends, and for each letter if it is in a table."""
    ends, tables, at = set(), [], 0
    for b in blocks:
        tables += [b["kind"] == "x"] * len(b["letters"])
        at += len(b["letters"])
        ends.add(at)
    return "".join(b["letters"] for b in blocks), ends, tables


def signs(bp, path):
    """What the program tells about each page of a PDF."""
    out = subprocess.run([bp, "dump", "--paragraph-ends", path], capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    return [json.loads(line) for line in out.split("\n") if line]


def tagged_ends(job):
    path, bp = job
    whole, ends, tables = ends_of(tagged_blocks(path))
    rows = []
    for page in signs(bp, path.with_suffix(".pdf")):
        for d in page["ends"]:
            above, below = letters(d["above"])[-NEAR:], letters(d["text"])[:NEAR]
            at = whole.find(above + below)
            if len(above) < 2 or len(below) < 2 or at < 0 or whole.find(above + below, at + 1) >= 0:
                continue
            at += len(above)
            if not tables[at - 1] and not tables[at]:
                rows.append((d["facts"], at in ends))
    # some tag each line as a paragraph: many lines that start with a small letter after one that is full
    cut = [is_end for facts, is_end in rows if facts[39] == 0 and facts[40] in (2, 3) and facts[1] < 0 and facts[22] > 25]
    return path.stem, [] if len(cut) > 2 and sum(cut) > 0.2 * len(cut) else rows


# ---- pages that people marked


def marked_pages(job):
    import pyarrow.parquet

    path, group, work = job
    out = []
    rows = pyarrow.parquet.ParquetFile(path).read_row_group(group, columns=["metadata", "pdf", "bboxes", "category_id"]).to_pylist()
    for i, row in enumerate(rows):
        about = row["metadata"]
        name = f"{path.stem[:11]}_{group}_{i}"
        across, down = about["original_width"] / about["coco_width"], about["original_height"] / about["coco_height"]
        (work / "marked" / f"{name}.pdf").write_bytes(row["pdf"])
        boxes = [[x * across, y * down, w * across, h * down, kind] for (x, y, w, h), kind in zip(row["bboxes"], row["category_id"])]
        out.append({"name": name, "document": about["original_filename"], "boxes": boxes})
    return out


def box_of(line, boxes):
    """The smallest box that a line is in, as its place in the list and its kind."""
    x, y, best = line["x"] + line["width"] / 2, line["y"] + line["height"] / 2, None
    for i, (left, top, width, height, kind) in enumerate(boxes):
        if left - 3 <= x <= left + width + 3 and top - 2 <= y <= top + height + 2 and (best is None or width * height < best[2]):
            best = (i, kind, width * height)
    return best


def marked_facts(job):
    """The facts of the lines and of the parts of a page, with what the boxes say of them."""
    page, bp, work = job
    ends, parts = [], []
    for told in signs(bp, work / "marked" / f"{page['name']}.pdf"):
        for d in told["ends"]:
            a, b = box_of(d["box_above"], page["boxes"]), box_of(d["box"], page["boxes"])
            if a and b and {a[1], b[1]} <= TEXTS | EDGES and not {a[1], b[1]} <= EDGES:
                ends.append((d["facts"], a[0] != b[0]))
        for d in told["parts"]:
            found = [box_of(b, page["boxes"]) for b in d["boxes"]]
            kinds = {b and b[1] for b in found}
            if kinds & TITLES and kinds - TITLES or not (kinds <= TEXTS or kinds <= EDGES):
                continue
            # a title in large print looks the same at the top of a page
            if kinds <= EDGES and d["facts"][0] > 1.2:
                continue
            parts.append((d["facts"], bool(kinds & TITLES)))
    return page["document"], ends, parts


# ---- learning


def table_of(pages, weight):
    """The rows of the part to learn from. A page with many lines counts for less than its share of them."""
    import numpy

    pages = [rows for name, rows in pages if rows and part_of(name) == "a"]
    share = numpy.array([1 / max(5, len(rows)) ** 0.5 for rows in pages for _ in rows])
    facts = numpy.array([facts for rows in pages for facts, _ in rows], dtype=numpy.float32)
    return facts, numpy.array([is_so for rows in pages for _, is_so in rows]), share * (2e4 * weight / share.sum())


def learned(tables, leaves, trees, rate, fewest, directions):
    import lightgbm
    import numpy

    model = lightgbm.LGBMClassifier(
        n_estimators=trees, num_leaves=leaves, learning_rate=rate, min_child_samples=fewest, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.5, monotone_constraints=directions, monotone_constraints_method="advanced", random_state=1, verbose=-1)
    facts, answers, shares = (numpy.concatenate(columns) for columns in zip(*tables))
    return model.fit(facts, answers, sample_weight=shares).booster_.dump_model()["tree_info"]


def number(x):
    import numpy

    if abs(x) < 1e-6:
        return "0.0"
    text = numpy.format_float_positional(numpy.float32(x), precision=5, unique=False, trim="0", fractional=False)
    return text if "." in text else text + ".0"


def write_trees(trees, name, prefix, about):
    nodes, leaves = [], []

    def place(node):
        if "leaf_value" in node:
            leaves.append(number(node["leaf_value"]))
            return -len(leaves)
        at = len(nodes)
        nodes.append(None)
        left, right = place(node["left_child"]), place(node["right_child"])
        nodes[at] = f"({node['split_feature']}, {number(node['threshold'])}, {left}, {right})"
        return at

    def rows(items, across):
        return ",\n".join("    " + ", ".join(items[i : i + across]) for i in range(0, len(items), across))

    roots = [str(place(tree["tree_structure"])) for tree in trees]
    (SOURCES / name).write_text(f"""/// Small decision trees that tell {about}.
/// Written by scripts/train_paragraph_ends.py; edit that instead.
namespace bloodparse;

/// The first node of each tree.
const {prefix}_ROOTS: [i16; {len(roots)}] = [
{rows(roots, 24)}
]

/// The number of a fact, what it may be at most to go on to the left, and the nodes to the left and right.
/// One below 0 is a leaf, counted from -1.
const {prefix}_NODES: [(u8, f32, i16, i16); {len(nodes)}] = [
{rows(nodes, 6)}
]

/// What each leaf adds to the score.
const {prefix}_LEAVES: [f32; {len(leaves)}] = [
{rows(leaves, 14)}
]
""")
    print(f"{name}: {len(roots)} trees, {len(nodes)} nodes")


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in ("tagged", "marked", "ends", "titles"):
        sys.exit(__doc__)
    step, work = sys.argv[1], pathlib.Path(sys.argv[2])
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        if step == "tagged":
            (work / "tagged").mkdir(parents=True, exist_ok=True)
            paths = sorted(pathlib.Path(sys.argv[3]).glob("*.pdf"))
            print(sum(pool.map(tagged_page, [(p, work) for p in paths], chunksize=4)), "of", len(paths), "PDFs have a page with good tags")
            return
        if step == "marked":
            import pyarrow.parquet

            (work / "marked").mkdir(parents=True, exist_ok=True)
            jobs = [(p, g, work) for p in map(pathlib.Path, sys.argv[3:]) for g in range(pyarrow.parquet.ParquetFile(p).num_row_groups)]
            pages = [page for group in pool.map(marked_pages, jobs) for page in group]
            (work / "marked.json").write_text(json.dumps(pages))
            print(len(pages), "pages")
            return
        bp = str(pathlib.Path(sys.argv[3]).resolve())
        marked = list(pool.map(marked_facts, [(p, bp, work) for p in json.loads((work / "marked.json").read_text())], chunksize=16))
        if step == "ends":
            tagged = list(pool.map(tagged_ends, [(p, bp) for p in sorted((work / "tagged").glob("*.json"))], chunksize=16))
            tables = [table_of(tagged, 1), table_of([(name, ends) for name, ends, _ in marked], 0.4)]
            directions = [int(i in END_GROWS) for i in range(END_FACTS)]
            write_trees(learned(tables, 12, 200, 0.1, 40, directions), "paragraph_trees.blood", "END", "where a paragraph ends, for `end_score`")
        else:
            directions = [int(i in TITLE_GROWS) - int(i in TITLE_FALLS) for i in range(TITLE_FACTS)]
            tables = [table_of([(name, parts) for name, _, parts in marked], 1)]
            write_trees(learned(tables, 10, 150, 0.08, 30, directions), "title_trees.blood", "TITLE",
                        "whether a part of the text is a title, for `title_score`")


if __name__ == "__main__":
    main()
