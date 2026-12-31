#!/usr/bin/env python3
"""Scores how well bloodparse and other PDF readers read real pages, against the answers of public test sets.

    scripts/accuracy.py --work DIR [--tool NAME='COMMAND {pdf}']... [--sets parsebench,olmocr,opendataloader]
    scripts/accuracy.py --work DIR --worst parsebench/tables [--tool ...]      lists the pages that lose most
    scripts/accuracy.py --work DIR --warnings      counts the badly read pages that ./bp warns of

It fetches three public test sets once, into --work (about 1.5 GB on disk, needs git and git-lfs); none of their files are in this
repository. ./bp is always scored. Each --tool is a command that prints Markdown or plain text for one PDF. {pdf} becomes its
path and {bloodparse} this folder. Outputs are kept in --work until the command or its program changes.

What is scored, each from 0 to 100 for a page, then averaged over pages:
- words: the F1 score of the words on the page, wherever they are. Missing, wrong, joined and made-up words all cost
- order: of pairs of passages where one comes first, the share in the right order, each passage in one piece
- order (for whole answers): how much of the words found are in the order of the answer (longest common subsequence), or 0 if
  fewer than a fifth were found
- tables: the F1 score of pairs of neighbouring cells, across and down, as in the ICDAR 2013 table competition
- table cells: of questions such as "what is above 4.11", the share with the right answer

Before scoring, everything that is a matter of style is taken away from both sides: Markdown and HTML marks, upper and lower
case, kinds of quotes and dashes, line breaks, words split at the end of a line, and whether a merged cell is repeated or
left empty. scripts/accuracy_test.py tests that.
"""
import argparse
import collections
import concurrent.futures
import ctypes
import hashlib
import html
import html.parser
import json
import os
import pathlib
import random
import re
import shlex
import shutil
import subprocess
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
SETS = {
    "parsebench": ("https://huggingface.co/datasets/llamaindex/ParseBench", "c09a5adbece6786e5c09eb7d9c012b22e83cadaa",
                   "docs/table/**,docs/text/**,text_content.jsonl,table.jsonl"),
    "olmocr": ("https://huggingface.co/datasets/allenai/olmOCR-bench", "54a96a6fb6a2bd3b297e59869491db4d3625b711",
               "bench_data/pdfs/multi_column/**,bench_data/pdfs/tables/**,bench_data/pdfs/old_scans/**,"
               "bench_data/pdfs/long_tiny_text/**"),
    "opendataloader": ("https://github.com/opendataloader-project/opendataloader-bench",
                       "7af1d8f4d0c09f51ea1a5c6ba5f66e993286d109", "pdfs/**"),
}
TIMEOUT = 60
FEW_LETTERS = 50  # a page with fewer letters in the file is a scan
FEW_PAGES = 10  # rows with fewer pages say too little to print; --results has them

# ---- Taking style away

INLINE = "a|abbr|b|del|em|i|ins|mark|s|small|span|strike|strong|sub|sup|u"
GREEK = {f"\\{name}": letter for name, letter in zip(
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega "
    "Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega".split(), "αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ")}
# apostrophes that Unicode counts as letters
APOSTROPHES = dict.fromkeys(map(ord, "ʼˮ"), "'")
DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
# Thai, Burmese, Khmer, Japanese and Chinese, which put no spaces between words
NO_SPACES = "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
WORD = re.compile(rf"[{NO_SPACES}]|(?:(?![{NO_SPACES}_])[\w\u0300-\u036f])+")
BROKEN = re.compile(r"(\w+)-[ \t]*\n[ \t]*(\w+)")


def plain(text):
    """The text without Markdown, HTML and LaTeX marks, line breaks kept."""
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\((?:[^()\s]|\([^()\s]*\))*\)", r"\1", text)
    text = re.sub(rf"</?(?:{INLINE})(?:\s[^<>]*)?/?>", "", text, flags=re.I)
    text = re.sub(r"</?[a-zA-Z][^<>]*>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\\([^\w\s])", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+", lambda m: GREEK.get(m[0], " "), text)
    text = re.sub(r"[*`]|~~", "", text)
    text = unicodedata.normalize("NFKC", text).translate(DASHES | APOSTROPHES)
    return text.replace("\u00ad", "").replace("\u200b", "").casefold()


def words(text, other):
    """The words of plain text. A word split at the end of a line is put together as the other text has it."""
    whole = set(WORD.findall(BROKEN.sub(" ", text))) | set(WORD.findall(BROKEN.sub(" ", other)))

    def mend(found):
        left, right = found[1], found[2]
        two_words = left + right not in whole and left in whole and right in whole
        return f"{left} {right}" if two_words else left + right
    return WORD.findall(BROKEN.sub(mend, text))


def letters(text):
    """Only the letters and digits, so that spaces, breaks and marks don't matter."""
    return "".join(c for c in plain(text) if c.isalnum() or unicodedata.category(c)[0] == "M")

# ---- Scores


def f1(want, got):
    """The F1 score of two Counters."""
    both, total = sum((want & got).values()), sum(want.values()) + sum(got.values())
    return 2 * both / total if total else 1.0


def common_length(a, b):
    """The length of the longest common subsequence of two lists, with one bit for each entry of a."""
    places = collections.defaultdict(int)
    for n, item in enumerate(a):
        places[item] |= 1 << n
    row, full = (1 << len(a)) - 1, (1 << len(a)) - 1
    for item in b:
        match = row & places.get(item, 0)
        row = ((row + match) | (row - match)) & full
    return len(a) - row.bit_count()


def distance_within(a, b, most):
    """Whether a turns into b with at most that many letters added, taken away or changed."""
    if abs(len(a) - len(b)) > most:
        return False
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
        if min(row) > most:
            return False
    return row[-1] <= most


def find_all(passage, text, most):
    """Where the passage is in the text, with at most that many letters wrong. One of most + 1 parts must be exact."""
    found, size = set(), len(passage)
    most = min(most, size // 4)
    step = size // (most + 1)
    for part in range(most + 1):
        start = part * step
        piece = passage[start:start + step] if part < most else passage[start:]
        at = text.find(piece)
        while at >= 0:
            begin = at - start
            if most == 0 or any(distance_within(passage, text[max(begin + shift, 0):begin + shift + length], most)
                                for shift in range(-most, most + 1) for length in range(size - most, size + most + 1)):
                found.add(max(begin, 0))
            at = text.find(piece, at + 1)
    return found


def in_order(before, after, text, most):
    first, second = find_all(before, text, most), find_all(after, text, most)
    return bool(first and second) and min(first) < max(second)

# ---- Tables


class HtmlTables(html.parser.HTMLParser):
    """Every table as rows of (text, columns, rows)."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tables, self.open, self.cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.close_cell()
            self.open.append([])
            self.tables.append(self.open[-1])
        elif self.open and tag == "tr":
            self.close_cell()
            self.open[-1].append([])
        elif self.open and tag in ("td", "th"):
            self.close_cell()
            if not self.open[-1]:
                self.open[-1].append([])
            attrs = dict(attrs)
            spans = [min(max(int(re.sub(r"\D", "", attrs.get(k) or "") or 1), 1), 100) for k in ("colspan", "rowspan")]
            self.cell = ["", *spans]
        elif self.cell:
            self.cell[0] += self.get_starttag_text() or ""

    def handle_startendtag(self, tag, attrs):
        if self.cell:
            self.cell[0] += self.get_starttag_text() or ""

    def handle_endtag(self, tag):
        if tag in ("td", "th", "tr"):
            self.close_cell()
        elif tag == "table":
            self.close_cell()
            if self.open:
                self.open.pop()
        elif self.cell:
            self.cell[0] += f"</{tag}>"

    def add(self, text):
        if self.cell:
            self.cell[0] += text

    handle_data = add

    def handle_entityref(self, name):
        self.add(f"&{name};")

    def handle_charref(self, name):
        self.add(f"&#{name};")

    def close_cell(self):
        if self.cell and self.open and self.open[-1]:
            self.open[-1][-1].append(tuple(self.cell))
        self.cell = None


def cell_key(text):
    """A cell's text without spaces, closing brackets, dot leaders, and currency and percent signs, often cells of their own."""
    text = re.sub(r"\.{3,}|(?:\. ){2,}\.?", "", plain(text).replace("…", "..."))
    text = text.translate({ord("’"): "'", ord("‘"): "'", ord("“"): '"', ord("”"): '"'})
    return re.sub(r"[\s$€£¥%)\]{}^_|]", "", text)


def spread(rows, repeat):
    """A grid of cell keys from cells that may span. The text is in each place it spans, or only in the first."""
    grid = {}
    for y, row in enumerate(rows):
        x = 0
        for text, wide, high in row:
            while (y, x) in grid:
                x += 1
            key = cell_key(text)
            for dy in range(high):
                for dx in range(wide):
                    grid.setdefault((y + dy, x + dx), key if repeat or not (dx or dy) else "")
            x += wide
    height, width = (max((at[n] for at in grid), default=-1) + 1 for n in (0, 1))
    return [[grid.get((y, x), "") for x in range(width)] for y in range(height)]


def pipe_tables(text):
    """Markdown tables, as rows of cells that don't span."""
    tables, lines = [], text.split("\n")

    def cells(line):
        line = re.sub(r"^\||(?<!\\)\|$", "", line.strip())
        return [(c, 1, 1) for c in re.split(r"(?<!\\)\|", line)]
    rule = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
    n = 1
    while n < len(lines):
        if rule.match(lines[n]) and "|" in lines[n] and "|" in lines[n - 1]:
            rows, n = [cells(lines[n - 1])], n + 1
            while n < len(lines) and "|" in lines[n]:
                rows.append(cells(lines[n]))
                n += 1
            tables.append(rows)
        n += 1
    return tables


def tables_in(text):
    """Every table in Markdown or HTML, as rows of (text, columns, rows)."""
    parser = HtmlTables()
    parser.feed(text)
    parser.close()
    outside = re.sub(r"<table.*?</table>", "\n", text, flags=re.S | re.I)
    return [t for t in parser.tables if any(t)] + pipe_tables(outside)


def neighbours(tables, repeat):
    """Every pair of cells next to each other, across and down, going past empty ones. Equal ones may be one merged cell."""
    pairs = collections.Counter()
    for rows in tables:
        grid = spread(rows, repeat)
        for way, lines in (("across", grid), ("down", zip(*grid))):
            for line in lines:
                full = [c for c in line if c]
                pairs.update((way, a, b) for a, b in zip(full, full[1:]) if a != b)
    return pairs


def table_score(want, got):
    """The best of the two ways to write merged cells, for each side."""
    if not got:
        return 0.0
    wants, gots = ([neighbours(side, repeat) for repeat in (True, False)] for side in (want, got))
    return max(f1(w, g) for w in wants for g in gots)


def cell_answer(test, tables):
    """Whether a table has the cell with the neighbours or headings that the test names."""
    most = test["max_diffs"] or 0

    def same(want, got):
        return bool(got) and distance_within(want, got, min(most, len(want) // 2))

    asked = ("cell", "up", "down", "left", "right", "top_heading", "left_heading")
    want = {k: cell_key(test[k]) for k in asked if test.get(k)}
    for grid in tables:
        turned = [list(c) for c in zip(*grid)]
        for y, row in enumerate(grid):
            for x, cell in enumerate(row):
                if not same(want["cell"], cell):
                    continue
                column = turned[x]
                near = {
                    "up": [c for c in column[:y] if c][-1:], "down": [c for c in column[y + 1:] if c][:1],
                    "left": [c for c in row[:x] if c][-1:], "right": [c for c in row[x + 1:] if c][:1],
                    # a merged heading may be written only in its first place
                    "top_heading": [next((c for c in reversed(above[:x + 1]) if c), "") for above in grid[:y]],
                    "left_heading": [next((c for c in reversed(beside[:y + 1]) if c), "") for beside in turned[:x]],
                }
                if all(any(same(want[k], c) for c in near[k]) for k in want if k != "cell"):
                    return True
    return False

# ---- The test sets


def fetch(work, name):
    url, commit, files = SETS[name]
    folder = work / "sets" / name
    done = folder / ".git" / "bloodparse-ready"
    if not done.exists():
        if subprocess.run(["git", "lfs", "version"], capture_output=True).returncode:
            sys.exit("The test sets need Git LFS. Install git-lfs (such as `brew install git-lfs` or `apt install git-lfs`), run `git lfs install`, then this again.")
        print(f"Fetching {url}", file=sys.stderr)
        folder.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}
        for args in (["init", "-q"], ["fetch", "-q", "--depth", "1", url, commit], ["checkout", "-q", "-f", "FETCH_HEAD"],
                     ["lfs", "pull", url, "--include", files]):
            if args[0] == "lfs":
                subprocess.run(["git", "remote", "add", "origin", url], cwd=folder, stderr=subprocess.DEVNULL)
                args[2:3] = ["origin"]
            subprocess.run(["git", *args], cwd=folder, env=env, check=True)
        done.touch()
    # without `git lfs install`, git keeps small files that only name the real ones
    if missing := [f for part in files.split(",") for f in folder.glob(f"{part}/*" if part.endswith("**") else part) if is_pointer(f)]:
        done.unlink()
        sys.exit(f"{len(missing)} files of {url} weren't downloaded, such as {missing[0]}. Run `git lfs install`, then this again.")
    return folder


def is_pointer(path):
    """Whether this is what Git LFS keeps in place of a file that it hasn't downloaded."""
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return file.read(40).startswith(b"version https://git-lfs.github.com/")


def read_lines(path):
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def load_pages(work, names):
    """One entry for each page and kind of answer: (row, PDF, kind, answer)."""
    pages = []
    if "parsebench" in names:
        folder, found = fetch(work, "parsebench"), collections.defaultdict(lambda: {"order": []})
        for test in read_lines(folder / "text_content.jsonl"):
            rule, page = json.loads(test["rule"]), found[test["pdf"]]
            if test["type"] == "missing_word_percent":
                page["words"] = rule["bag_of_word"]
            elif test["type"] == "order":
                pair = [letters(rule["before"]), letters(rule["after"])]
                if all(pair) and pair[0] != pair[1]:
                    page["order"].append([*pair, 0])
        for pdf, page in found.items():
            if "words" in page:
                pages.append(("parsebench/words", folder / pdf, "bag", page["words"]))
            if page["order"]:
                pages.append(("parsebench/order", folder / pdf, "pairs", page["order"]))
        for test in read_lines(folder / "table.jsonl"):
            pages.append(("parsebench/tables", folder / test["pdf"], "tables", test["expected_markdown"]))
    if "olmocr" in names:
        folder = fetch(work, "olmocr") / "bench_data"
        for file, row in (("multi_column", "order"), ("table_tests", "table cells"), ("old_scans", "old scans"),
                          ("long_tiny_text", "tiny print")):
            found = collections.defaultdict(list)
            for test in read_lines(folder / f"{file}.jsonl"):
                if test["type"] == "order":
                    found[test["pdf"], "pairs"].append([letters(test["before"]), letters(test["after"]), test["max_diffs"]])
                elif test["type"] == "table":
                    found[test["pdf"], "cells"].append(test)
                elif test["type"] == "present":
                    found[test["pdf"], "passages"].append([letters(test["text"]), test["max_diffs"]])
            for (pdf, kind), tests in found.items():
                name = f"{row} order" if file == "old_scans" and kind == "pairs" else row
                pages.append((f"olmocr/{name}", folder / "pdfs" / pdf, kind, tests))
    if "opendataloader" in names:
        folder = fetch(work, "opendataloader")
        for path in sorted((folder / "ground-truth/markdown").glob("*.md")):
            text, pdf = path.read_text(encoding="utf-8"), folder / "pdfs" / f"{path.stem}.pdf"
            pages.append(("opendataloader/words", pdf, "text", text))
            pages.append(("opendataloader/order", pdf, "sequence", text))
            if tables_in(text):
                pages.append(("opendataloader/tables", pdf, "tables", text))
    return pages


def score(kind, answer, text):
    """From 0 to 1, how well the text a tool gave fits the answer."""
    if kind == "bag":
        want = collections.Counter()
        for word, count in answer.items():
            for part in WORD.findall(plain(word)):
                want[part] += count
        return f1(want, collections.Counter(words(plain(text), " ".join(want))))
    if kind in ("text", "sequence"):
        want, got = plain(answer), plain(text)
        want, got = words(want, got), words(got, want)
        if kind == "text":
            return f1(collections.Counter(want), collections.Counter(got))
        both = sum((collections.Counter(want) & collections.Counter(got)).values())
        # a few words that happen to be in order say nothing
        return common_length(want, got) / both if both and both >= len(want) / 5 else 0.0
    if kind == "tables":
        return table_score(tables_in(answer), tables_in(text))
    if kind == "cells":
        grids = [spread(rows, True) for rows in tables_in(text)]
        return sum(cell_answer(test, grids) for test in answer) / len(answer)
    flat = letters(text)
    if kind == "pairs":
        return sum(in_order(before, after, flat, most) for before, after, most in answer) / len(answer)
    return sum(bool(find_all(passage, flat, most)) for passage, most in answer) / len(answer)

# ---- Running the tools


def program_mark(command):
    """Changes when the command or a program in it does."""
    mark = hashlib.sha256(command.encode())
    parts = shlex.split(command)
    for part in [shutil.which(parts[0]), *parts[1:]]:
        if part and "{" not in part and pathlib.Path(part).is_file():
            mark.update(pathlib.Path(part).read_bytes())
    return mark.hexdigest()[:16]


# what bp says of a page that OCR read badly
DOUBT = re.compile(r"^\[bloodparse\] warning: .*: OCR (was unsure|could read)", re.M)


def run_tool(command, pdf, out, with_warnings=False):
    """What the command gives for the PDF, from `out` if it is there. Results saved before warnings were don't tell of them."""
    if not out.exists() or with_warnings and "in_doubt" not in json.loads(out.read_text(encoding="utf-8")):
        args = [part.replace("{pdf}", str(pdf)) for part in shlex.split(command)]
        env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
        note, errors = "", ""
        try:
            done = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT, env=env)
            text, errors = done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
            if done.returncode:
                note = f"exit code {done.returncode}: {errors[-300:]}"
        except subprocess.TimeoutExpired:
            text, note = "", f"more than {TIMEOUT} seconds"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".tmp").write_text(json.dumps({"text": text, "failure": note, "in_doubt": bool(DOUBT.search(errors))}), encoding="utf-8")
        out.with_suffix(".tmp").replace(out)
    return json.loads(out.read_text(encoding="utf-8"))


def file_letters(pdf):
    """How many letters and digits the file itself has, by PDFium: few in a scan."""
    lib = ctypes.CDLL(str(next((ROOT / "vendor/lib").glob("libpdfium.*"))))
    lib.FPDF_LoadDocument.restype = lib.FPDF_LoadPage.restype = lib.FPDFText_LoadPage.restype = ctypes.c_void_p
    lib.FPDF_LoadPage.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.FPDFText_LoadPage.argtypes = lib.FPDFText_CountChars.argtypes = lib.FPDF_GetPageCount.argtypes = [ctypes.c_void_p]
    lib.FPDFText_GetUnicode.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.FPDFText_ClosePage.argtypes = lib.FPDF_ClosePage.argtypes = lib.FPDF_CloseDocument.argtypes = [ctypes.c_void_p]
    lib.FPDF_InitLibrary()
    count, document = 0, lib.FPDF_LoadDocument(str(pdf).encode(), None)
    for n in range(lib.FPDF_GetPageCount(document) if document else 0):
        page = lib.FPDF_LoadPage(document, n)
        text = lib.FPDFText_LoadPage(page) if page else None
        if text:
            size = lib.FPDFText_CountChars(text)
            count += sum(chr(lib.FPDFText_GetUnicode(text, i) & 0xffff).isalnum() for i in range(size))
            lib.FPDFText_ClosePage(text)
        if page:
            lib.FPDF_ClosePage(page)
    if document:
        lib.FPDF_CloseDocument(document)
    return count


def score_page(job):
    """The scores of one tool for all answers to one PDF."""
    out, answers = job
    text = json.loads(out.read_text(encoding="utf-8"))["text"]
    return [score(kind, answer, text) for kind, answer in answers]


def set_aside(pdf):
    """Whether bloodparse's own rules for tables and reading order were made without looking at this page. About 40% are set
    aside by document, not page, as pages of a document look alike. Don't look at them, only score them."""
    name = re.sub(r"[_ .-]*(random_pages.*|page.?\d.*|pg\d.*)$", "", pathlib.Path(pdf).stem, flags=re.I)
    return hashlib.sha256(name.encode()).digest()[0] < 102


def print_warnings(pages, scores, scans, warned):
    """How many pages have a warning, by how well their words were read."""
    print("| Pages | Words under 70 | 70 to 80 | 80 to 90 | 90 and over |\n|---|--:|--:|--:|--:|")
    for name, scan in (("Text in the file", False), ("Scans", True)):
        for part, aside in (("used", False), ("set aside", True)):
            cells = []
            for low, high in ((0, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 2)):
                some = [pdf for (row, pdf, _, _), value in zip(pages, scores) if row.endswith("/words")
                        and low <= value < high and (pdf in scans) == scan and set_aside(pdf) == aside]
                cells.append(f"{sum(pdf in warned for pdf in some)} of {len(some)}")
            print(f"| {name}, {part} |", " | ".join(cells), "|")


def range_of(differences):
    """The middle 95% of the mean difference, drawing pages again 1000 times."""
    draw = random.Random(1)
    means = sorted(sum(draw.choices(differences, k=len(differences))) / len(differences) for _ in range(1000))
    return means[25], means[974]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=pathlib.Path, required=True, help="folder for the test sets and outputs")
    parser.add_argument("--tool", action="append", default=[], metavar="NAME=COMMAND", help="another program to score")
    parser.add_argument("--sets", default=",".join(SETS))
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--worst", metavar="ROW", help="list the pages of a row where bloodparse is furthest behind the best")
    parser.add_argument("--warnings", action="store_true", help="count the pages that bloodparse says it read badly")
    parser.add_argument("--results", type=pathlib.Path, help="write all scores there as JSON")
    options = parser.parse_args()
    names = options.sets.split(",")
    if unknown := set(names) - set(SETS):
        parser.error(f"no such set: {', '.join(unknown)}")
    tools = {"bloodparse": "{bloodparse}/bp parse -q --format markdown --image-mode off {pdf}"}
    for tool in options.tool:
        name, _, command = tool.partition("=")
        if "{pdf}" not in command:
            parser.error(f"--tool needs NAME=COMMAND with {{pdf}} in it, not {tool}")
        tools[name] = command
    tools = {name: command.replace("{bloodparse}", str(ROOT)) for name, command in tools.items()}

    work = options.work.resolve()
    pages = load_pages(work, names)
    pdfs = sorted({pdf for _, pdf, _, _ in pages})
    with concurrent.futures.ProcessPoolExecutor(options.jobs) as pool:
        scans = {pdf for pdf, count in zip(pdfs, pool.map(file_letters, pdfs, chunksize=16)) if count < FEW_LETTERS}
    of_pdf = collections.defaultdict(list)
    for n, (_, pdf, _, _) in enumerate(pages):
        of_pdf[pdf].append(n)
    scores, failures = {}, {}
    for name, command in tools.items():
        folder = work / "outputs" / f"{name}-{program_mark(command)}"
        outs = [folder / pdf.relative_to(work / "sets").with_suffix(".json") for pdf in pdfs]
        with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
            ran = list(pool.map(lambda pair: run_tool(command, *pair, options.warnings and name == "bloodparse"), zip(pdfs, outs)))
        if name == "bloodparse":
            warned = {p for p, r in zip(pdfs, ran) if r.get("in_doubt")}
        failures[name] = {str(p.relative_to(work / "sets")): r["failure"] for p, r in zip(pdfs, ran) if r["failure"]}
        scores[name] = [0.0] * len(pages)
        jobs = [(out, [pages[n][2:] for n in of_pdf[pdf]]) for pdf, out in zip(pdfs, outs)]
        with concurrent.futures.ProcessPoolExecutor(options.jobs) as pool:
            for pdf, found in zip(pdfs, pool.map(score_page, jobs, chunksize=8)):
                for n, value in zip(of_pdf[pdf], found):
                    scores[name][n] = value
        print(f"{name}: done, {len(failures[name])} failed", file=sys.stderr)

    if options.warnings:
        print_warnings(pages, scores["bloodparse"], scans, warned)
        return
    rows = collections.defaultdict(list)
    for n, (row, pdf, _, _) in enumerate(pages):
        rows[pdf in scans, row].append(n)
    others = [name for name in tools if name != "bloodparse"]
    if options.worst:
        found = [(max((scores[o][n], o) for o in others or ["bloodparse"]), scores["bloodparse"][n], pages[n][1], scan)
                 for (scan, row), ns in rows.items() if row == options.worst for n in ns]
        for (best, name), own, pdf, scan in sorted(found, key=lambda f: f[1] - f[0][0])[:40]:
            print(f"{own * 100:5.1f}  {best * 100:5.1f} {name:20} {pdf}{' (scan)' if scan else ''}")
        return
    results = []
    for scan in (False, True):
        some = sorted(row for s, row in rows if s == scan)
        shown_rows = [row for row in some if len(rows[scan, row]) >= FEW_PAGES]
        if shown_rows:
            print(f"\n### {'Scans' if scan else 'Pages with text in the file'}\n")
            print("| What | Pages |", " | ".join(tools), "|\n|---|--:|" + "--:|" * len(tools))
        for row in some:
            ns = rows[scan, row]
            means = {name: sum(scores[name][n] for n in ns) / len(ns) for name in tools}
            entry = {"row": row, "scans": scan, "pages": len(ns), "scores": means, "behind_or_ahead": {}}
            shown = []
            for name in tools:
                text = f"{means[name] * 100:.1f}"
                if name != "bloodparse":
                    low, high = range_of([scores["bloodparse"][n] - scores[name][n] for n in ns])
                    entry["behind_or_ahead"][name] = [low, high]
                    text += " ▲" if high < 0 else " ▼" if low > 0 else ""
                shown.append(text)
            if row in shown_rows:
                print(f"| {row} | {len(ns)} |", " | ".join(shown), "|")
            aside = [n for n in ns if set_aside(pages[n][1])]
            # the same differences, to every other run of bloodparse, such as the one without OCR
            against = lambda some: {own: {o: range_of([scores[own][n] - scores[o][n] for n in some]) for o in tools if o != own}
                                    for own in others if own.startswith("bloodparse")}
            entry["against"] = against(ns)
            entry["files"] = [str(pages[n][1].relative_to(work / "sets")) for n in ns]
            if aside:
                entry["set_aside"] = {
                    "pages": len(aside), "scores": {name: sum(scores[name][n] for n in aside) / len(aside) for name in tools},
                    "behind_or_ahead": {o: range_of([scores["bloodparse"][n] - scores[o][n] for n in aside]) for o in others},
                    "against": against(aside)}
            results.append(entry)
    print("\n▲ better than bloodparse, ▼ worse; no mark: the difference may be chance (95% range over pages).")
    for name, failed in failures.items():
        for pdf, why in list(failed.items())[:5]:
            print(f"{name} failed on {pdf}: {why.strip()[-200:]}", file=sys.stderr)
    if options.results:
        options.results.write_text(json.dumps({"commands": tools, "sets": {n: SETS[n][:2] for n in names}, "rows": results,
                                               "failures": failures}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
