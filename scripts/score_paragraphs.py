#!/usr/bin/env python3
"""Scores how Markdown is cut into paragraphs, titles and items of lists, on the pages of `train_paragraph_ends.py`.

    score_paragraphs.py WORK BP [--part b] [--pages 900] [OPTION ...]      such as --old-paragraphs, for `bp parse`

Of the pages set aside: the tagged ones of the web, whose tags are often wrong, and those of DocLayNet, whose blocks people marked. An
end counts if the letters around it stand once in the text, outside tables. A page is cut right if no end is missed and none is
too many; people cut some pages in other ways than we do on purpose, such as a paragraph that goes on in the next column.
"""
import argparse
import collections
import concurrent.futures
import json
import pathlib
import random
import re
import subprocess

from train_paragraph_ends import ITEM, NEAR, TEXTS, TITLES, WORKERS, box_of, ends_of, letters, part_of, signs, tagged_blocks


def marked_blocks(path, boxes, bp):
    """The lines of a page by the boxes they are in."""
    blocks, last = [], None
    for told in signs(bp, path):
        for part in told["parts"]:
            for text, line in zip(part["text"].split("\n"), part["boxes"]):
                box = box_of(line, boxes)
                kind = "x" if not box or box[1] not in TEXTS else "h" if box[1] in TITLES else "l" if box[1] == ITEM else "p"
                if blocks and box and box[0] == last:
                    blocks[-1]["letters"] += letters(text)
                else:
                    blocks.append({"kind": kind, "text": text, "letters": letters(text)})
                last = box and box[0]
    return [b for b in blocks if b["letters"]]


def markdown_blocks(text):
    text = re.sub(r"<table.*?</table>", lambda m: "\n|" + re.sub(r"<[^>]*>", " ", m[0]).replace("\n", " ") + "\n", text, flags=re.S)
    blocks, in_code, is_open = [], False, False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code, is_open = not in_code, False
            continue
        line = re.sub(r"</?[a-z][^>]*>", "", re.sub(r"\]\([^)]*\)", "]", line))
        line = line.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        if not letters(line):
            is_open = is_open and bool(line.strip())
            continue
        if line.startswith("|") or in_code:
            kind = "x"
        elif re.match(r"#+ ", line):
            kind = "h"
        else:
            kind = "l" if re.match(r"\s*([-*+]|\d+[.)]) ", line) else "p"
        if kind == "p" and is_open:
            blocks[-1]["letters"] += letters(line)
            continue
        blocks.append({"kind": kind, "text": line, "letters": letters(line)})
        is_open = kind in "pl"
    return blocks


def unlike(blocks, other):
    """How many ends of `blocks` can be looked for in `other`, and how many of them are none there."""
    whole, _, tables = ends_of(blocks)
    text, ends, other_tables = ends_of(other)
    at, seen, missed = 0, 0, 0
    for b in blocks[:-1]:
        at += len(b["letters"])
        above, below = whole[max(0, at - NEAR) : at], whole[at : at + NEAR]
        place = text.find(above + below)
        if tables[at - 1] or tables[at] or len(above) < 4 or len(below) < 4 or place < 0 or text.find(above + below, place + 1) >= 0:
            continue
        place += len(above)
        if not other_tables[place - 1] and not other_tables[place]:
            seen += 1
            missed += place not in ends
    return seen, missed


def score(job):
    path, boxes, bp, options = job
    try:
        true = marked_blocks(path, boxes, bp) if boxes is not None else tagged_blocks(path.with_suffix(".json"))
        if len(true) < 2 or sum(len(b["letters"]) for b in true if b["kind"] != "x") < 250:
            return None
        run = subprocess.run([bp, "parse", path, "--format", "markdown", "--no-ocr", *options], capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    ours = markdown_blocks(run.stdout.decode("utf-8", "replace"))
    counts = collections.Counter(pages=1)
    counts["ends"], counts["missed"] = unlike(true, ours)
    _, counts["false"] = unlike(ours, true)
    counts["right"] = counts["missed"] + counts["false"] == 0
    text = "".join(b["letters"] for b in ours)
    titles = "|".join(b["letters"] for b in ours if b["kind"] == "h")
    named = "|".join(b["letters"] for b in true if b["kind"] == "h")
    others = [b["letters"] for b in true if b["kind"] in "pl"]
    for b in true:
        if b["kind"] == "h" and len(b["letters"]) > 3 and b["letters"] in text:
            counts["titles"] += 1
            counts["titles missed"] += b["letters"] not in titles
    for b in ours:
        if b["kind"] == "h" and len(b["letters"]) > 3 and b["letters"] not in named:
            counts["wrong titles"] += any(b["letters"] in o for o in others)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=pathlib.Path)
    parser.add_argument("bp", type=pathlib.Path)
    parser.add_argument("--part", default="b", choices=["a", "b", "c"], help="`c` only for a final score")
    parser.add_argument("--pages", type=int, default=900, help="at most so many of each kind")
    known, options = parser.parse_known_args()
    bp = str(known.bp.resolve())
    marked = known.work / "marked.json"
    kinds = {
        "tagged pages of the web": [(p.with_suffix(".pdf"), None) for p in sorted((known.work / "tagged").glob("*.json")) if part_of(p.stem) == known.part],
        "pages marked by people": [(known.work / "marked" / f"{p['name']}.pdf", p["boxes"]) for p in (json.loads(marked.read_text()) if marked.exists() else [])
                                   if part_of(p["document"]) == known.part],
    }
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for about, pages in kinds.items():
            random.Random(1).shuffle(pages)
            total = sum(filter(None, pool.map(score, [(*p, bp, options) for p in pages[: known.pages]])), collections.Counter())
            print(f"{about}: {total['right']} of {total['pages']} cut right; of {total['ends']} ends {total['missed']} missed, {total['false']} too many; "
                  f"of {total['titles']} titles {total['titles missed']} missed, {total['wrong titles']} too many")


if __name__ == "__main__":
    main()
