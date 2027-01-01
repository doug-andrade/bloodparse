#!/usr/bin/env python3
"""Checks ./bp against facts that a person read off the picture of a page: this text is there, this comes first, these are one row.

    scripts/check_pages.py [FOLDER...] [-v]                 the folder pages of this repository, or others
    scripts/check_pages.py --against OTHER_BP [FOLDER...]   what ./bp reads worse and better than another program, such as the last release
    scripts/check_pages.py --totals [FOLDER...]             only how many hold, for pages set aside, so that nobody tunes on them

Unlike the other checks this one doesn't compare with LiteParse or with an earlier version, so an old fault doesn't pass because it
is old. It reads FOLDER/facts.txt, which names each page's file and then its facts:

    == cfr29-p217.pdf                     the file, in FOLDER. `page 5` after it: only that page. `ocr`: with OCR
    # 29 CFR volume 5 (2023), page 217    a remark, such as where the page is from
    has | TEXT                            a paragraph, title, list item or cell has these words in one piece
    lacks | TEXT                          it hasn't: text that a program made up
    once | TEXT                           it has them, but not twice
    order | A | B | C                     they come one after the other
    same | A | B                          they are in one paragraph, title, list item or cell
    break | A | B                         A ends a paragraph, title, list item or cell, and B begins the next
    heading | TEXT                        a title has these words and few others, or a line of its own in bold
    notheading | TEXT                     no title has them
    row | A | B | C                       cells of one row of a table, from left to right. Others may stand between them
    header | A | B                        the same, for the column names of a table: one of its first two rows
    cell | COLUMN | ROW | VALUE           the row that has the cell ROW has VALUE under a column whose names have the words COLUMN
    notintable | TEXT                     the words stand outside of tables, and no table has them, in one cell or torn into several
    notables                              the page has text and no table

A cell has to be equal, but `Text...` is one that begins so. Upper and lower case, spaces, Markdown's marks, kinds of dashes and quotes, and
signs that touch no digit don't count: "-1.5", "$5" and "(2)" have to be right, a comma between two words not.

`! ` before a fact says that it is known to be read wrongly. The check fails if any other fact doesn't hold, and also if one with the mark
does, so that the mark is taken off and the gain is kept. Never mark a fact that held before to make the check pass: Doug decides that.
With --against the marks don't count. A program that reads none of the pages is an error, and not a program that reads them worse.

To add a fault: put the page there, look at its picture, and write what it says, from the picture and never from a program's output. In
the folder pages go only those that may be passed on freely; NOTICE names their source."""
import argparse, concurrent.futures, html, os, pathlib, re, subprocess, sys, tempfile, unicodedata
from accuracy import tables_in

ROOT = pathlib.Path(__file__).resolve().parent.parent
KINDS = {"has": 1, "lacks": 1, "once": 1, "order": 2, "same": 2, "break": 2, "heading": 1, "notheading": 1, "row": 2, "header": 2, "cell": 3, "notintable": 1, "notables": 0}
SIGNS = str.maketrans({**dict.fromkeys("◦º˚", "°"), **dict.fromkeys("‐‑‒–—―−", "-"), **dict.fromkeys("‘’′`´ʹ", "'"), **dict.fromkeys("“”″„", '"')})


def key(text):
    """The text without what doesn't count."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\((?:[^()\s]|\([^()\s]*\))*\)", r"\1", text)
    text = re.sub(r"(?<=\d)<sup>(\d+)</sup>", r"^\1", text, flags=re.I)  # ten squared is not 102
    text = re.sub(r"(?<=\d)<sup>(\d+[/⁄]\d+)</sup>", r" \1", text, flags=re.I)
    text = re.sub(r"(?<=\d)([⁰¹²³⁴-⁹]+)", lambda m: "^" + unicodedata.normalize("NFKC", m[1]), text)
    text = html.unescape(re.sub(r"</?(?:a|u|b|i|s|del|em|strong|sup|sub|mark|span)(?:\s[^<>]*)?>", "", text, flags=re.I))
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"\\([^\w\s])", r"\1", re.sub(r"(?<!\\)[*`~]", "", text))
    text = re.sub(r"(?:\.\s*){4,}", " ", text)  # dots that lead to a number
    # after NFKC, so that ½ is written as 1/2; the sign in it is one of its own
    text = re.sub(r"([¼-¾⅐-⅞])", r" \1", text.translate(SIGNS))
    text = unicodedata.normalize("NFKC", text).replace("\u2044", "/").translate(SIGNS).replace("''", '"').casefold()
    text = re.sub(r"(?<=\d)(?:\s+|\^)(?=\d+/\d)", "&", text)  # one and a half is not 11/2
    text = re.sub(r"\s+", "", text)
    return "".join(c for i, c in enumerate(text) if c.isalnum() or unicodedata.combining(c) or c.isdigit()
                   or c not in "_|" and (text[i - 1 : i].isdigit() or text[i + 1 : i + 2].isdigit()))


def cell_key(text):
    return key(text).strip(".,:;")


class Page:
    """What a program printed for a page, as Markdown."""

    def __init__(self, markdown):
        loose = re.sub(r"<table.*?</table>", "\n", markdown, flags=re.S | re.I)
        lines = [line.strip() for line in loose.split("\n")]
        self.tables = []
        for rows in tables_in(markdown):
            grid, open_cells = [], {}  # a merged cell counts in each place that it covers
            for row in rows:
                line, column = [], 0
                cells = list(row)
                while cells or column in open_cells:
                    if column in open_cells:
                        text, left = open_cells.pop(column)
                        line.append(text)
                        if left > 1:
                            open_cells[column] = (text, left - 1)
                        column += 1
                        continue
                    text, wide, tall = cells.pop(0)
                    for _ in range(wide):
                        line.append(cell_key(text))
                        if tall > 1:
                            open_cells[column] = (cell_key(text), tall - 1)
                        column += 1
                grid.append(line)
            self.tables.append(grid)
        self.headings = [key(line.lstrip("#")) for line in lines if re.match(r"#{1,6}\s", line)]
        self.titles = self.headings + [key(line) for line in lines if re.fullmatch(r"\*\*[^*]+\*\*", line)]
        text = [re.sub(r"^(?:#{1,6}|[-*+>])\s+", "", line) for line in lines if not re.fullmatch(r"\|?[\s:|-]*", line)]
        self.outside = "".join(key(line) for line in text if not line.startswith("|"))
        # paragraphs, titles, list items and cells in the order of the page, HTML tables where they stand
        flat = re.sub(r"</?(?:table|tr|td|th)(?:\s[^<>]*)?>", "\n", markdown).split("\n")
        flat = [re.sub(r"^\s*(?:#{1,6}|[-*+>])\s+", "", line) for line in flat if not re.fullmatch(r"\|?[\s:|-]*", line)]
        parts = (part for line in flat for part in (re.split(r"(?<!\\)\|", line) if line.startswith("|") else [line]))
        self.blocks = [k for k in map(key, parts) if k]
        self.all = "".join(self.blocks)


def is_cell(want, cell):
    return cell.startswith(cell_key(want[:-3])) if want.endswith("...") else cell == cell_key(want)


def places(wants, row):
    """Where the cells stand in the row, from left to right, or None."""
    found, at = [], 0
    for want in wants:
        at = next((i for i in range(at, len(row)) if is_cell(want, row[i])), None)
        if at is None:
            return None
        found.append(at)
        at += 1
    return found


def holds(page, kind, parts):
    keys = [key(p) for p in parts]
    if kind == "has":
        return any(keys[0] in block for block in page.blocks)
    if kind == "lacks":
        return keys[0] not in page.all
    if kind == "once":
        return page.all.count(keys[0]) == 1
    if kind == "order":
        at = 0
        for k in keys:
            at = page.all.find(k, at)
            if at < 0:
                return False
            at += len(k)
        return True
    if kind == "same":
        return any(all(k in block for k in keys) for block in page.blocks)
    if kind == "break":
        return all(any(x.endswith(a) and y.startswith(b) for x, y in zip(page.blocks, page.blocks[1:])) for a, b in zip(keys, keys[1:]))
    if kind == "heading":
        return any(keys[0] in t and len(t) < len(keys[0]) + 40 for t in page.titles)  # not one that took in its paragraph
    if kind == "notheading":
        return not any(keys[0] in h for h in page.headings)
    if kind == "notables":
        return bool(page.all) and not page.tables
    if kind == "notintable":
        # torn into cells too, as happens to justified text
        return keys[0] in page.outside and not any(keys[0] in "".join(cell for row in grid for cell in row) for grid in page.tables)
    if kind == "row":
        return any(places(parts, row) for grid in page.tables for row in grid)
    if kind == "header":  # names may stand in two rows, as "2023" above "Q1"
        return any(places(parts, row) for grid in page.tables for row in grid[:2])
    column, name, value = parts
    for grid in page.tables:
        for y, row in enumerate(grid):
            if any(is_cell(name, c) for c in row):
                for x, c in enumerate(row):
                    if is_cell(value, c) and keys[0] in "".join(r[x] for r in grid[: min(y, 4)] if x < len(r)):
                        return True
    return False


def read_facts(folder):
    """[(file, options, [(number of the line, known to fail, kind, parts)])]"""
    pages = []
    for number, line in enumerate((folder / "facts.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if line.startswith("== "):
            name, *options = line[3:].split()
            pages.append((folder / name, options, []))
        elif line and not line.startswith("#"):
            known = line.startswith("! ")
            kind, *parts = (p.strip() for p in line[2 if known else 0 :].split(" | "))
            if kind not in KINDS or len(parts) < KINDS[kind] or not all(map(key, parts)) or kind == "cell" and len(parts) != 3 or not pages:
                sys.exit(f"{folder / 'facts.txt'}:{number}: this isn't a fact: {line}")
            pages[-1][2].append((number, known, kind, parts))
    return pages


def read(program, file, options):
    """The program's Markdown for a page, or None if it fails."""
    if not file.is_file() or not pathlib.Path(program).is_file():
        sys.exit(f"there is no {program if file.is_file() else file}")
    program = pathlib.Path(program).resolve()
    beside = [p for p in (program.parent, ROOT / "vendor/lib") if list(p.glob("libpdfium.*"))]
    lib = os.pathsep.join(map(str, beside))
    command = [program, "parse", file, "--quiet", "--format", "markdown"] + ([] if "ocr" in options else ["--no-ocr"])
    if "page" in options:
        command += ["--target-pages", options[options.index("page") + 1]]
    run = subprocess.run(command, capture_output=True, env={**os.environ, "LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib})
    return run.stdout.decode(errors="replace") if run.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="*", type=pathlib.Path, default=[ROOT / "pages"])
    parser.add_argument("--bp", default=ROOT / "bp", help="the program to check, ./bp if not given")
    parser.add_argument("--against", metavar="OTHER_BP")
    parser.add_argument("--totals", action="store_true")
    parser.add_argument("-v", action="store_true", help="show every fact")
    args = parser.parse_args()
    pages = [page for folder in args.folders for page in read_facts(folder)]
    programs = [args.bp] + ([args.against] if args.against else [])
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        read_pages = [[pool.submit(read, program, file, options) for program in programs] for file, options, _ in pages]
    for program, answers in zip(programs, zip(*read_pages)):
        if not any((job.result() or "").strip() for job in answers):
            sys.exit(f"{program} fails on every page or prints nothing: it can't be compared")
    good = right_pages = total = bad = better = mended = 0
    for (file, _, facts), jobs in zip(pages, read_pages):
        got = [job.result() for job in jobs]
        if got[0] is None:
            bad += 1
            print("FAIL a page can't be read" if args.totals else f"FAIL {file.name}: the program fails on it")
        said = [[bool(g is not None and holds(Page(g), kind, parts)) for _, _, kind, parts in facts] for g in got]
        good, total, right_pages = good + sum(said[0]), total + len(facts), right_pages + all(said[0])
        for i, (number, known, kind, parts) in enumerate(facts):
            now, note = said[0][i], None
            if args.against:
                before = said[1][i]
                bad, better = bad + (before and not now), better + (now and not before)
                note = "WORSE " if before and not now else "better" if now and not before else None
            elif now == known:
                bad, mended = bad + 1, mended + known
                note = "FAIL  " if known is False else "MENDED"
            elif args.v:
                note = "ok    " if now else "known "
            if note and not args.totals:
                print(f"{note} {file.name}, line {number}: {' | '.join([kind, *parts])}")
        if len(got) > 1 and got[1] is None:
            print("       the other program fails on a page" if args.totals else f"       {file.name}: the other program fails on it")
    print(f"{good} of {total} facts hold, all of them on {right_pages} of {len(pages)} pages" +
          (f"; {bad} worse and {better} better than the other program" if args.against else ""))
    if mended and not args.totals:
        print("MENDED: take the mark `!` off these facts, so that the gain is kept")
    if args.totals and bad and not args.against:
        print(f"{bad} not as marked")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
