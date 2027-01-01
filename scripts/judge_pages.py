#!/usr/bin/env python3
"""Helps to judge by eye whether pages are read as a person would read them, and remembers the verdicts, so that each output is judged once.

    judge_pages.py changed OLD_BP NEW_BP OUT FILE...   finds the pages of these PDFs that NEW_BP reads in another way than OLD_BP,
                                                       and puts --pick 40 of them into OUT to be judged
    judge_pages.py set FOLDER --bp BP OUT              puts those pages of a set into OUT whose output nobody has judged yet.
                                                       With --against OLD_BP, those of both programs, side by side
    judge_pages.py add OUT                             says what the verdicts in OUT amount to, and keeps those of a set in its folder
    judge_pages.py score FOLDER BP...                  how many pages of a set each program reads right

OUT has a folder for each page: page.png, a.md, and for changed pages a-to-b.diff. Which of a and b is the new one differs from page
to page and stands in key.json: don't look there before the verdicts are written. The verdicts go into OUT/verdicts.tsv, by the
rules at its top. The judge has to look at the picture first.

`changed` takes half of its pages from those with the clearest signs of a fault: rows of tables gone, running text in tables, words gone or
new, order changed, titles changed. The other half is drawn at random from the pages that changed, and only that half says how
often a change is for the better.

A set is a folder with pages.tsv and judged.jsonl. The first is a table with tabs between, whose first line has to be `name file page kind`;
page is 0 for the whole file. The second is written by `add`, which has the verdicts by the digest of
the output. A program that fails on a page is named, and the exit code is 1 then. For a set in a folder whose name begins with `held`, nothing says which pages fail: whoever changes how
bloodparse reads must not look into it. The pictures need `pdftoppm` of Poppler. The sets are not in this repository, as most of their files may not be passed on."""
import argparse, collections, concurrent.futures, difflib, hashlib, json, os, pathlib, random, re, shutil, subprocess, sys
from accuracy import tables_in
from check_pages import cell_key, key

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERDICTS = ("right", "small", "serious")
RULES = """\
# Look at page.png first and say to yourself what a reader sees: titles, order, paragraphs, lists, tables with their column names.
# Then read a.md, and for changed pages a-to-b.diff. One verdict for each output, by what stands on the page, not by the other output:
#   right    a person would call the text, its order, paragraphs, titles, lists and tables right. A lost page number is no fault
#   small    readable and complete, but a paragraph, title, list or table is cut or joined wrongly, or a minor line is missing or junk
#   serious  words, numbers or their meaning are lost, mixed or wrong: a table that is loose text, text that is torn into a table
# why: a few words. For a serious fault also write facts for scripts/check_pages.py, read off the picture.
"""


def digest(text):
    return hashlib.sha256("\n".join(line.rstrip() for line in text.strip().split("\n")).encode()).hexdigest()[:16]


def run(program, file, *options):
    """The Markdown of a file, or None if the program fails."""
    if not pathlib.Path(program).is_file() or not pathlib.Path(file).is_file():
        sys.exit(f"there is no {file if pathlib.Path(program).is_file() else program}")
    program = pathlib.Path(program).resolve()
    lib = os.pathsep.join(str(p) for p in (program.parent, ROOT / "vendor/lib") if list(p.glob("libpdfium.*")))
    done = subprocess.run([program, "parse", file, "--quiet", "--format", "markdown", *options], capture_output=True,
                          env={**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib})
    return done.stdout.decode(errors="replace") if done.returncode == 0 else None


def stop_if_silent(program, texts):
    """A program that reads nothing at all can't be compared."""
    if not any((text or "").strip() for text in texts):
        sys.exit(f"{program} fails on every file or prints nothing: it can't be compared")


def picture(file, page, out):
    if pathlib.Path(file).suffix.lower() == ".pdf":
        subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-scale-to", "1450", "-png", "-singlefile", file, out.with_suffix("")],
                       stderr=subprocess.DEVNULL, check=True)
    else:
        shutil.copy(file, out.with_name("original" + pathlib.Path(file).suffix))


# ---- What changed on a page

def view(markdown):
    """Its words in order, the words in tables, the rows as pairs of neighbours, and its titles."""
    flat = re.sub(r"</?(?:table|tr|td|th)(?:\s[^<>]*)?>", " ", re.sub(r"(?m)^\|[\s:|-]*$", " ", markdown)).replace("|", " ")
    words = [k for k in (key(w) for w in re.sub(r"(\w)-\s*(\w)", r"\1\2", flat).split()) if k]
    in_tables, rows = collections.Counter(), []
    for table in tables_in(markdown):
        for row in table:
            cells = [c for c in (cell_key(text) for text, _, _ in row) if c]
            in_tables.update(w for text, _, _ in row for w in map(key, re.sub(r"(\w)-\s*(\w)", r"\1\2", text).split()) if w)
            if len(cells) > 1:
                rows.append(list(zip(cells, cells[1:])))
    return words, in_tables, rows, {key(m) for m in re.findall(r"(?m)^#{1,6}\s+(.*)$", markdown)}


def signs(old, new):
    """How much each kind of fault may have come in, from 0 on."""
    (old_words, old_in, old_rows, old_titles), (new_words, new_in, new_rows, new_titles) = view(old), view(new)
    pairs = {p for row in new_rows for p in row}
    threes = lambda words: collections.Counter(zip(words, words[1:], words[2:]))
    a, b = collections.Counter(old_words), collections.Counter(new_words)
    into = new_in - old_in
    text_words = sum(n for w, n in into.items() if w.isalpha() and len(w) < 5)  # running text has many short words
    return {
        "rows gone": sum(not pairs & set(row) for row in old_rows),
        "text in a table": text_words,
        "words gone": sum((a - b).values()),
        "new words": sum((b - a).values()),
        "order": sum((threes(old_words) - threes(new_words)).values()) - 2 * sum((a - b).values()),
        "titles": len(old_titles ^ new_titles),
    }


def changed(args):
    spoke = [False, False]

    def both(file):
        options = ["--max-pages", "5000", "--num-workers", "1"] + ([] if args.ocr else ["--no-ocr"])
        found = [run(program, file, *options) for program in (args.old, args.new)]
        for side, text in enumerate(found):
            spoke[side] |= bool((text or "").strip())
        if None in found:
            return file, [text is None for text in found], []
        pages = [text.rstrip("\n").split("\n\n-----\n\n") for text in found]
        if len(pages[0]) != len(pages[1]):
            return file, "another number of pages", []
        return file, len(pages[0]), [(file, i, a, b) for i, (a, b) in enumerate(zip(*pages), 1) if digest(a) != digest(b)]

    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        results = list(pool.map(both, args.files))
    for side, program in enumerate((args.old, args.new)):
        stop_if_silent(program, ["text" if spoke[side] else ""])
    says = {(True, True): "neither program can read it", (True, False): "only the new program can read it", (False, True): "FAIL the new program can't read it"}
    for file, count, _ in results:
        if not isinstance(count, int):
            print(f"{file}: {says[tuple(count)] if isinstance(count, list) else count}")
    pages = [page for _, _, found in results for page in found]
    with concurrent.futures.ProcessPoolExecutor() as pool:
        found = list(pool.map(signs, [p[2] for p in pages], [p[3] for p in pages], chunksize=16))
    total = sum(count for _, count, _ in results if isinstance(count, int))
    print(f"{len(pages)} of {total} pages changed. With a sign of a fault: " +
          ", ".join(f"{kind} {sum(s[kind] > 0 for s in found)}" for kind in (found[0] if found else ())))
    # the clearest of each sign in turns, no more than two of a sign from one file, then as many at random from the rest
    chosen, taken = {}, collections.Counter()
    ranked = {kind: iter(sorted((i for i in range(len(pages)) if found[i][kind] > 0), key=lambda i: -found[i][kind])) for kind in (found[0] if found else ())}
    while len(chosen) < args.pick // 2 and ranked:
        for kind in list(ranked):
            for i in ranked[kind]:
                if i not in chosen and taken[kind, pages[i][0]] < 2:
                    chosen[i] = f"{kind}: {found[i][kind]}"
                    taken[kind, pages[i][0]] += 1
                    break
            else:
                del ranked[kind]
    chosen = dict(list(chosen.items())[: args.pick // 2])
    draw = random.Random(args.seed)
    for i in draw.sample([i for i in range(len(pages)) if i not in chosen], min(args.pick - len(chosen), len(pages) - len(chosen))):
        chosen[i] = "random"
    cases = []
    for i, why in chosen.items():
        file, page, old, new = pages[i]
        cases.append({"file": str(file), "page": page, "why": why, "outputs": {"old": old, "new": new}})
    draw.shuffle(cases)
    packet(args.out, cases, draw)
    return any(count == [False, True] for _, count, _ in results)


def packet(out, cases, draw):
    if (out / "verdicts.tsv").exists():
        sys.exit(f"{out} has verdicts already: take another folder")
    keys, lines = {}, [RULES + "number\ta\tb\twhy"]
    for number, case in enumerate(cases, 1):
        folder = out / f"{number:03}"
        folder.mkdir(parents=True)
        sides = list(case["outputs"].items())
        draw.shuffle(sides)
        (folder / "a.md").write_text(sides[0][1], encoding="utf-8")
        if len(sides) > 1:
            a, b = (side[1].split("\n") for side in sides)
            (folder / "a-to-b.diff").write_text("\n".join(difflib.unified_diff(a, b, "a", "b", n=1, lineterm="")), encoding="utf-8")
        picture(case["file"], case["page"] or 1, folder / "page.png")
        keys[f"{number:03}"] = {**case, "outputs": {name: digest(text) for name, text in sides}, "sides": [name for name, _ in sides]}
        lines.append(f"{number:03}\t\t{'' if len(sides) > 1 else '-'}\t")
    out.mkdir(parents=True, exist_ok=True)
    (out / "key.json").write_text(json.dumps(keys, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "verdicts.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(cases)} pages to judge in {out}")


# ---- Sets of pages, and verdicts

def read_set(folder):
    first, *lines = (folder / "pages.tsv").read_text(encoding="utf-8").splitlines() or [""]
    pages = [line.split("\t") for line in lines if line.strip()]
    if first.split("\t") != ["name", "file", "page", "kind"] or any(len(page) != 4 for page in pages):
        sys.exit(f"{folder / 'pages.tsv'}: the first line has to be name, file, page, kind with tabs between, and each other line a page with these four")
    judged = {}
    if (folder / "judged.jsonl").exists():
        for line in (folder / "judged.jsonl").read_text(encoding="utf-8").splitlines():
            verdict = json.loads(line)
            judged[verdict["name"], verdict["output"]] = verdict["verdict"]
    return pages, judged


def outputs(folder, pages, program):
    """What the program prints for each page of a set, None where it fails."""
    with concurrent.futures.ThreadPoolExecutor(max(1, os.cpu_count() // 2)) as pool:
        texts = list(pool.map(lambda p: run(program, folder / p[1], *(["--target-pages", p[2]] if p[2] != "0" else [])), pages))
    failed = [page[0] for page, text in zip(pages, texts) if text is None]
    stop_if_silent(program, texts)
    if failed:
        print(f"FAIL {program} can't read {len(failed)} pages" + ("" if is_held(folder) else ": " + ", ".join(failed)))
    return texts


def is_held(folder):
    return pathlib.Path(folder).resolve().name.startswith("held")


def judge_set(args):
    pages, judged = read_set(args.folder)
    texts = {"new": outputs(args.folder, pages, args.bp)}
    if args.against:
        texts["old"] = outputs(args.folder, pages, args.against)
    cases = []
    for i, (name, file, page, _) in enumerate(pages):
        got = {side: texts[side][i] for side in texts if texts[side][i] is not None}
        new = {digest(text): side for side, text in got.items() if (name, digest(text)) not in judged}
        if new:
            cases.append({"file": str(args.folder / file), "page": int(page), "name": name, "set": str(args.folder.resolve()),
                          "outputs": {side: texts[side][i] for side in new.values()}})
    packet(args.out, cases, random.Random(args.seed))
    return any(None in got for got in texts.values())


def add(args):
    keys = json.loads((args.out / "key.json").read_text(encoding="utf-8"))
    kept, sides, bad, ways, seen = [], collections.Counter(), [], collections.Counter(), set()
    for line in (args.out / "verdicts.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith(("#", "number")) or not line.strip():
            continue
        number, a, b, why = (line.split("\t") + ["", "", ""])[:4]
        if number not in keys or number in seen:
            sys.exit(f"{number}: {'it has two lines' if number in seen else 'key.json has no such page'}")
        seen.add(number)
        case, given = keys[number], [v for v in (a.strip(), b.strip()) if v != "-"]
        if len(given) != len(case["sides"]) or any(v not in VERDICTS for v in given):
            sys.exit(f"{number}: give each output one of {', '.join(VERDICTS)}")
        verdict = dict(zip(case["sides"], given))
        if "set" in case:
            reason = {} if is_held(case["set"]) else {"why": why}
            kept += [(case["set"], {"name": case["name"], "output": case["outputs"][side], "verdict": verdict[side], **reason}) for side in verdict]
            continue
        half = "drawn at random" if case["why"] == "random" else "with the clearest signs"
        way = VERDICTS.index(verdict["old"]) - VERDICTS.index(verdict["new"])
        ways[half, "better" if way > 0 else "worse" if way < 0 else "level"] += 1
        sides[half, "serious before"] += verdict["old"] == "serious"
        sides[half, "serious now"] += verdict["new"] == "serious"
        if way < 0:
            bad.append((verdict["new"] != "serious", f"{verdict['old']} to {verdict['new']}: {case['file']} page {case['page']} ({case['why']}): {why}"))
    if missing := sorted(set(keys) - seen):
        sys.exit(f"no verdict for {', '.join(missing)}: nothing is kept until each page has one")
    for half in dict.fromkeys(h for h, _ in ways):
        print(f"{half}: " + ", ".join(f"{ways[half, w]} {w}" for w in ("better", "level", "worse")) +
              f"; serious {sides[half, 'serious before']} before, {sides[half, 'serious now']} now")
    for _, line in sorted(bad):
        print(line)
    for folder, verdict in kept:
        with open(pathlib.Path(folder) / "judged.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(verdict, ensure_ascii=False) + "\n")
    if kept:
        print(f"kept {len(kept)} verdicts")


def score(args):
    pages, judged = read_set(args.folder)
    held, failed = is_held(args.folder), False
    verdicts = []
    for program in args.programs:
        texts = outputs(args.folder, pages, program)
        failed |= None in texts
        got = ["serious" if text is None else judged.get((page[0], digest(text)), "not judged") for page, text in zip(pages, texts)]  # a failure is no reading at all
        verdicts.append(got)
        print(program)
        for kind in dict.fromkeys(["all"] + [p[3] for p in pages]):
            count = collections.Counter(v for p, v in zip(pages, got) if kind in ("all", p[3]))
            print(f"  {kind}: " + ", ".join(f"{count[v]} {v}" for v in (*VERDICTS, "not judged") if count[v]))
    if len(verdicts) == 2:
        worse = [(p[0], a, b) for p, a, b in zip(pages, *verdicts) if a in VERDICTS and b in VERDICTS and VERDICTS.index(b) > VERDICTS.index(a)]
        better = sum(a in VERDICTS and b in VERDICTS and VERDICTS.index(b) < VERDICTS.index(a) for a, b in zip(*verdicts))
        print(f"the second reads {better} pages better and {len(worse)} worse" + ("" if held else "".join(f"\n  {n}: {a} to {b}" for n, a, b in worse)))
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("changed")
    c.add_argument("old"), c.add_argument("new"), c.add_argument("out", type=pathlib.Path), c.add_argument("files", nargs="+", type=pathlib.Path)
    c.add_argument("--pick", type=int, default=40), c.add_argument("--ocr", action="store_true", help="read scans too, which takes long")
    s = commands.add_parser("set")
    s.add_argument("folder", type=pathlib.Path), s.add_argument("--bp", default=ROOT / "bp"), s.add_argument("--against"), s.add_argument("out", type=pathlib.Path)
    for p in (c, s):
        p.add_argument("--seed", type=int, default=1)
    commands.add_parser("add").add_argument("out", type=pathlib.Path)
    r = commands.add_parser("score")
    r.add_argument("folder", type=pathlib.Path), r.add_argument("programs", nargs="+")
    args = parser.parse_args()
    sys.exit(bool({"changed": changed, "set": judge_set, "add": add, "score": score}[args.command](args)))


if __name__ == "__main__":
    main()
