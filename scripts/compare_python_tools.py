#!/usr/bin/env python3
"""Compares the Python package of bloodparse with PyMuPDF4LLM and MarkItDown: speed, memory, size and accuracy, all on this machine.

    scripts/compare_python_tools.py --work DIR                  everything, several hours on an otherwise idle machine
    scripts/compare_python_tools.py --work DIR --only speed     one part, keeping the saved rest: size, accuracy, speed or pages
    scripts/compare_python_tools.py --work DIR --tools bloodparse,bloodparse-no-ocr   only some of the tools again, such as after a new version
    scripts/compare_python_tools.py --write                     only writes the tables in docs/python-tools.md again

Each tool is installed from PyPI with pip, in the version below, in an environment of its own, and called as its README says
(scripts/python_tool.py). Needs Linux, Python 3.11 or later with venv, git, git-lfs and a C compiler, and scripts/setup.sh run before.
Everything downloaded stays in --work. Measurements go to benchmarks/python_tools.json, and the tables are made of them.

The files, the test sets and their scoring are those of scripts/benchmark.py and scripts/accuracy.py."""
import argparse, collections, concurrent.futures, datetime, json, os, pathlib, platform, re, shlex, shutil, statistics, subprocess, sys, tempfile, time

import accuracy
import benchmark
from benchmark import ROOT, say, sh

BLOODPARSE = "0.1.1"
ENVIRONMENTS = {
    "bloodparse": [f"bloodparse=={BLOODPARSE}"],
    "pymupdf4llm": ["pymupdf4llm==2.3"],
    "pymupdf4llm-ocr": ["pymupdf4llm==2.3", "rapidocr==3.10.1"],  # what its README recommends for OCR
    # the extras for the kinds of files that bloodparse reads too
    "markitdown": ["markitdown[pdf,docx,pptx,xlsx]==0.1.10"],
}
# Each way of running a tool: its environment, its name for python_tool.py, and its heading
TOOLS = {
    "bloodparse": ("bloodparse", "bloodparse", "bloodparse"),
    "bloodparse-no-ocr": ("bloodparse", "bloodparse-no-ocr", "bloodparse, OCR off"),
    "pymupdf4llm": ("pymupdf4llm", "pymupdf4llm", "PyMuPDF4LLM"),
    "pymupdf4llm-ocr": ("pymupdf4llm-ocr", "pymupdf4llm", "PyMuPDF4LLM with RapidOCR"),
    "pymupdf4llm-no-layout": ("pymupdf4llm", "pymupdf4llm-no-layout", "PyMuPDF4LLM, layout model off"),
    "markitdown": ("markitdown", "markitdown", "MarkItDown"),
}
# also scored, but not timed: another setting that changes how well PyMuPDF4LLM does on tables
HTML = "pymupdf4llm-html"
SCORED = {}
for name, about in TOOLS.items():
    SCORED[name] = about
    if name == "pymupdf4llm":
        SCORED[HTML] = ("pymupdf4llm", HTML, "PyMuPDF4LLM, tables as HTML")
PAGE = ROOT / "docs/python-tools.md"
SAVED = ROOT / "benchmarks/python_tools.json"
DRIVER = ROOT / "scripts/python_tool.py"
SOME_PAGES = 200
SLOW_ROUNDS = 3  # of what takes over 2 seconds
TIE = 1.1  # times and memory closer than this are a tie


def small_env():
    """Without the libraries of this checkout: each package has its own."""
    return {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "USER", "TMPDIR") if k in os.environ}


benchmark.small_env = small_env


def python_of(work, tool):
    name = SCORED[tool][0]
    return work / "environments" / re.sub(r"[^\w.-]+", "-", "+".join(ENVIRONMENTS[name])) / "bin/python"


def command(work, tool, *args):
    """How a tool is started: by its own command if it has one, or else with a line of Python."""
    python, name = python_of(work, tool), SCORED[tool][1]
    if name.startswith("bloodparse"):
        return [python.with_name("bloodparse"), "parse", "-q", "--format", "markdown", "--image-mode", "off", *(["--no-ocr"] if name != "bloodparse" else []), *args]
    if name == "markitdown":
        return [python.with_name("markitdown"), *args]
    if name == HTML:
        return [python, "-P", "-c", f"import sys, functools; sys.path.append('{DRIVER.parent}'); import python_tool, pymupdf4llm; "
                "pymupdf4llm.to_markdown = functools.partial(pymupdf4llm.to_markdown, table_output='html'); python_tool.main()", "pymupdf4llm", *args]
    return [python, "-P", DRIVER, name, *args]


# Install

def install(work):
    """The environments, and what each takes: megabytes downloaded and on disk, and packages."""
    found = {}
    pip = lambda python: [sys.executable, "-m", "pip", "--python", python, "--disable-pip-version-check", "-q"]
    for name, wanted in ENVIRONMENTS.items():
        python = python_of(work, name)
        folder = python.parent.parent
        note = folder / "sizes.json"
        if not note.exists():
            say(f"installing {' '.join(wanted)}")
            shutil.rmtree(folder, ignore_errors=True)
            sh([sys.executable, "-m", "venv", "--without-pip", folder])
            wheels = folder / "wheels"
            sh([*pip(python), "download", "--only-binary", ":all:", "-d", wheels, *wanted])
            sh([*pip(python), "install", "--no-compile", "--no-index", "--find-links", wheels, *wanted])
            package_files = [p for p in next(folder.glob("lib/python*/site-packages")).rglob("*") if p.is_file()]
            listed = sorted(p.name for p in wheels.iterdir())
            note.write_text(json.dumps({"downloaded_bytes": sum(p.stat().st_size for p in wheels.iterdir()),
                                        "installed_bytes": sum(p.stat().st_size for p in package_files),
                                        "packages": ["==".join(p.split("-")[:2]) for p in listed]}))
            shutil.rmtree(wheels)
        found[name] = json.loads(note.read_text())
    return found


# Accuracy

def scores(work, jobs):
    """scripts/accuracy.py for every tool. It always scores ./bp, which stands for the package here. Pages that took a tool over a minute
    while others ran beside it get another try with the machine to themselves."""
    program, out = ROOT / "bp", work / "accuracy.json"
    kept = work / "bp-before"
    if program.exists():
        shutil.move(program, kept)
    tools = [part for tool in SCORED if tool != "bloodparse"
             for part in ("--tool", f"{tool}=" + shlex.join(map(str, command(work, tool))) + " {pdf}")]
    slow = lambda found: {tool: [pdf for pdf, why in failed.items() if why.startswith("more than")] for tool, failed in found["failures"].items()}
    try:
        program.write_text(f"#!/bin/sh\n# {BLOODPARSE}\nexec {python_of(work, 'bloodparse').with_name('bloodparse')} \"$@\"\n")
        program.chmod(0o755)
        for again in (False, True):
            sh([sys.executable, ROOT / "scripts/accuracy.py", "--work", work / "accuracy", "--jobs", jobs, "--results", out, *tools], env=small_env())
            found = json.loads(out.read_text())
            if again or not any(slow(found).values()):
                break
            for tool, pdfs in slow(found).items():
                say(f"{tool}: {len(pdfs)} pages once more, one at a time")
                asked = found["commands"][tool]
                for pdf in pdfs:
                    kept_output = (work / "accuracy/outputs" / f"{tool}-{accuracy.program_mark(asked)}" / pdf).with_suffix(".json")
                    kept_output.unlink()
                    accuracy.run_tool(asked, work / "accuracy/sets" / pdf, kept_output)
    finally:
        program.unlink(missing_ok=True)
        if kept.exists():
            shutil.move(kept, program)
    return {"rows": found["rows"], "failures": {tool: len(failed) for tool, failed in found["failures"].items()}, "too_slow": slow(found)}


# Speed

def inputs(work):
    """The files of scripts/benchmark.py, by row."""
    if not (work / "pdfs/apple-10k-2024.pdf").exists():
        benchmark.fetch(work)
    benchmark.make_office(work)
    names = json.loads((ROOT / "benchmarks/measurements.json").read_text())["files"]
    poi, sets = benchmark.fetch_poi(work), work / "accuracy/sets"
    small = {kind: [poi / folder / name for name in names["office"] if name.endswith(kind)] for kind, folder in benchmark.OFFICE.items()}
    return {
        "pdf-1": [ROOT / "fixtures/pdf/sample.pdf"], "pdf-121": [work / "pdfs/apple-10k-2024.pdf"], "pdf-11": sorted((work / "pdfs").glob("*.pdf")),
        "scan": [sets / name for name in names["scan"]], "searchable": [sets / name for name in names["searchable"]],
        **{f"{kind}-small": files for kind, files in small.items()}, **{f"{kind}-large": [work / f"large.{kind}"] for kind in small},
    }


def runs_of(work, tool, row, files):
    """The commands for a row, or why there are none."""
    if row.split("-")[0] in benchmark.OFFICE and tool.startswith("pymupdf"):
        return "needs PyMuPDF Office, which gives only 3 pages without a key"
    if row == "pdf-11":
        if tool.startswith("bloodparse"):
            program = [python_of(work, tool).with_name("bloodparse"), "batch-parse", work / "pdfs", work / "out", "-q", "--format", "markdown"]
            return [[*program, *(["--no-ocr"] if tool != "bloodparse" else [])]]
        if tool.startswith("pymupdf"):
            return [[python_of(work, tool), "-P", DRIVER, TOOLS[tool][1], "--batch", work / "pdfs", work / "out"]]
        return "takes one file at a time"
    return [command(work, tool, file) for file in files]


def share_of_words(command_of, files):
    """Of the words in Office files, the share that a tool gives."""
    want = got = 0
    for file in files:
        there = benchmark.office_words(file)
        done = subprocess.run([str(a) for a in command_of(file)], capture_output=True, env=small_env(), stdin=subprocess.DEVNULL)
        want, got = want + sum(there.values()), got + sum((there & benchmark.words(done.stdout.decode("utf-8", "replace"))).values())
    return got / want


def speed(work, rounds, names):
    """Of each row and tool, [seconds, MiB at the most, seconds of processor time] for every round: from start to exit."""
    asked, starter = inputs(work), benchmark.Starter(work)
    found, cannot, kept = collections.defaultdict(lambda: collections.defaultdict(list)), {}, {}
    for row, files in asked.items():
        commands = {tool: runs_of(work, tool, row, files) for tool in names}
        cannot[row] = {tool: why for tool, why in commands.items() if isinstance(why, str)}
        if row.split("-")[0] in benchmark.OFFICE:
            kept[row] = {tool: share_of_words(lambda file: command(work, tool, file), files) for tool in ("bloodparse", "markitdown") if tool in names}
        for step in range(rounds + 1):  # the first is a warm-up
            turn = names[step % len(names):] + names[:step % len(names)]
            for tool in turn:
                if tool in cannot[row] or (found[row][tool] and found[row][tool][0][0] > 2 and len(found[row][tool]) >= SLOW_ROUNDS + 1):
                    continue
                measured = [run(starter, args, work / "out") for args in commands[tool]]
                if any(status != "0" for *_, status in measured):  # the time of a run that failed says nothing
                    sys.exit(f"{tool} failed on {row}: {commands[tool]}")
                found[row][tool].append([sum(m[0] for m in measured), max(m[1] for m in measured), sum(m[2] for m in measured)])
        found[row] = {tool: runs[1:] for tool, runs in found[row].items()}  # without the warm-up
        say(f"{row}: " + ", ".join(f"{tool} {statistics.median(r[0] for r in runs):.3f} s" for tool, runs in found[row].items()))
    return {"runs": found, "cannot": cannot, "words_kept": kept, "files": {row: len(files) for row, files in asked.items()}}


def run(starter, args, out):
    """Seconds, MiB, seconds of processor time and the status."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    starter.child.stdin.write("\t".join(map(str, args)) + "\n")
    starter.child.stdin.flush()
    status, seconds, peak, busy = starter.child.stdout.readline().split()
    return float(seconds), int(peak) / 1024, float(busy), status


def pages(work, rows, endless, names):
    """Milliseconds a page inside a Python that already has the tool loaded, on some pages of the accuracy test.
    Pages that a tool didn't end on within a minute are left out for all."""
    sets = work / "accuracy/sets"
    files = benchmark.by_chance({sets / f for row in rows if not row["scans"] for f in row["files"]} - {sets / f for f in endless})[:SOME_PAGES]
    found = {}
    # and a long document, where there is one file and so no start of anything
    for name, asked, rounds in (("pages", files, 3), ("pdf-121", [work / "pdfs/apple-10k-2024.pdf"], 3)):
        for tool in names:
            done = subprocess.run([python_of(work, tool), "-P", DRIVER, TOOLS[tool][1], "--loop", str(rounds), *asked], env=small_env(), capture_output=True, text=True)
            if done.returncode:
                sys.exit(f"{tool}: {done.stderr[-2000:]}")
            found.setdefault(name, {})[tool] = [round(statistics.median(times), 3) for times in json.loads(done.stdout).values()]
            say(f"{name}, {tool}: {statistics.mean(found[name][tool]):.1f} ms")
    return found


# The page

def time_text(seconds):
    if seconds >= 1:
        return f"{seconds:.1f} s"
    return f"{seconds * 1000:.0f} ms"


ROWS = {
    "pdf-1": "One-page PDF", "pdf-121": "Apple 10-K, 121 pages", "pdf-11": "11 documents, 576 pages, in one run", "scan": "5 real scans, a page each",
    "searchable": "5 real scans with old invisible text, a page each", "docx-small": "10 small Word files", "xlsx-small": "10 small Excel files",
    "pptx-small": "10 small PowerPoint files", "docx-large": "Word file, 3,000 paragraphs", "xlsx-large": "Excel file, 60,000 rows", "pptx-large": "PowerPoint file, 300 slides",
}
NAMES = {
    "parsebench": "ParseBench", "olmocr": "olmOCR-bench", "opendataloader": "opendataloader-bench",
}


def table(head, lines):
    return "\n".join(["| " + " | ".join(head) + " |", "|:---|" + "---:|" * (len(head) - 1), *("| " + " | ".join(line) + " |" for line in lines)])


def lowest(values, shown):
    """Marks the lowest in bold, with those that tie with it."""
    best = min(v for v in values if v is not None)
    return ["–" if v is None else f"**{shown(v)}**" if v <= best * TIE else shown(v) for v in values]


def write(saved):
    heads = [heading for _, _, heading in TOOLS.values()]
    parts, machine = {}, saved["machine"]
    parts["conditions"] = (f"{machine['cpu']}, {machine['cores']} cores, Linux {machine['arch']}, Python {machine['python']}, {saved['date']}. "
                           "Lower is better, and the lowest is bold, with those within 10% of it.")
    sizes = saved["size"]
    parts["size"] = table(["", *(TOOLS[name][2] for name in ENVIRONMENTS)], [
        ["Version", *(" and ".join(re.sub(r"\[.*\]", "", w).split("==")[1] for w in wanted) for wanted in ENVIRONMENTS.values())],
        *([label, *lowest([sizes[n][key] / 1e6 for n in ENVIRONMENTS], lambda v: f"{v:.0f} MB")]
          for label, key in (("Download", "downloaded_bytes"), ("On disk", "installed_bytes"))),
        ["Packages", *lowest([len(sizes[n]["packages"]) for n in ENVIRONMENTS], str)]])
    runs, median = saved["speed"]["runs"], lambda row, tool, n: statistics.median(r[n] for r in runs[row][tool]) if runs[row].get(tool) else None
    parts["speed"] = table(["Start to exit", *heads], [[ROWS[row], *lowest([median(row, t, 0) for t in TOOLS], time_text)] for row in runs])
    parts["busy"] = table(["Processor time, all cores together", *heads], [[ROWS[row], *lowest([median(row, t, 2) for t in TOOLS], time_text)] for row in runs])
    parts["memory"] = table(["Peak memory", *heads], [[ROWS[row], *lowest([median(row, t, 1) for t in TOOLS], lambda v: f"{v:.0f} MiB")] for row in runs])
    parts["loaded"] = table(["Tool already loaded", *heads], [
        [label, *lowest([average(saved["pages"][key][t]) / 1000 for t in TOOLS], time_text)]
        for key, average, label in (
            ("pages", statistics.median, f"A page of the accuracy test, median of {len(saved['pages']['pages']['bloodparse'])}"),
            ("pages", statistics.mean, "The same pages, mean"), ("pdf-121", statistics.mean, "Apple 10-K, 121 pages"))])
    kept = saved["speed"]["words_kept"]
    parts["words"] = table(["Words kept", "bloodparse", "MarkItDown"], [[ROWS[row], *(f"{kept[row][t] * 100:.1f}%" for t in ("bloodparse", "markitdown"))] for row in kept])

    def scored(entries, find):
        lines = []
        for row in entries:
            part = find(row)
            if not part or part["pages"] < accuracy.FEW_PAGES:
                continue
            values, group = part["scores"], row["row"].split("/")
            line = [f"{NAMES[group[0]]}, {group[1]}, {part['pages']} {'scans' if row['scans'] else 'pages'}"]
            for tool in SCORED:
                text = f"{values[tool] * 100:.1f}"
                if tool != "bloodparse":
                    low, high = part["behind_or_ahead"][tool]
                    text += " ▲" if high < 0 else " ▼" if low > 0 else ""
                line.append(text)
            lines.append(line)
        return table(["", *(heading for _, _, heading in SCORED.values())], lines)

    rows = sorted(saved["accuracy"]["rows"], key=lambda r: (r["scans"], r["row"]))
    parts["accuracy"] = scored(rows, lambda row: row)
    parts["aside"] = scored(rows, lambda row: row.get("set_aside"))
    lost = [f"{SCORED[t][2]} on {n}" + (f" ({len(saved['accuracy']['too_slow'][t])} of them after a minute without an end)" if saved["accuracy"]["too_slow"][t] else "")
            for t, n in saved["accuracy"]["failures"].items() if n]
    parts["failures"] = f"Pages that a tool failed on count as 0: {', '.join(lost)}." if lost else "No tool failed on any page."
    text = PAGE.read_text()
    for name, made in parts.items():
        text, count = re.subn(rf"(<!-- {name}: [^\n]*-->\n).*?(\n<!-- end -->)", lambda m: m[1] + made + m[2], text, flags=re.S)
        if count != 1:
            sys.exit(f"{PAGE} has no place for {name}")
    PAGE.write_text(text)


def merged(old, new):
    """The new numbers, with the old ones of tools that weren't measured again."""
    return {**old, **{k: merged(old.get(k, {}), v) if isinstance(v, dict) else v for k, v in new.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=pathlib.Path, help="folder for downloads and environments")
    parser.add_argument("--only", choices=("size", "accuracy", "speed", "pages"))
    parser.add_argument("--tools", default=",".join(TOOLS), help="which to measure, keeping the saved numbers of the others: " + ", ".join(TOOLS))
    parser.add_argument("--rounds", type=int, default=10, help="of what takes under 2 seconds")
    parser.add_argument("--jobs", type=int, default=os.cpu_count(), help="pages at once for the accuracy, which isn't timed")
    parser.add_argument("--write", action="store_true", help="only write the tables again")
    args = parser.parse_args()
    if args.write:
        return write(json.loads(SAVED.read_text()))
    if not args.work:
        parser.error("--work is missing")
    names = [tool for tool in TOOLS if tool in args.tools.split(",")]
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    cpu = re.search(r"model name\s*: (.*)", pathlib.Path("/proc/cpuinfo").read_text())[1]
    about = {"versions": ENVIRONMENTS, "machine": {"cpu": cpu, "cores": os.cpu_count(), "arch": platform.machine(), "python": platform.python_version()}}
    saved = json.loads(SAVED.read_text()) if SAVED.exists() and (args.only or names != list(TOOLS)) else {}
    kept = {TOOLS[tool][0] for tool in TOOLS if tool not in names}  # their versions may not have changed
    if saved and (saved["machine"] != about["machine"] or any(saved["versions"][k] != ENVIRONMENTS[k] for k in kept)):
        sys.exit("the saved results are from another machine or other versions: measure everything again")
    saved.update(about, date=datetime.date.today().isoformat())
    wants = lambda part: args.only in (None, part)
    sizes = install(work)
    if wants("size"):
        saved["size"] = sizes
    if wants("accuracy"):
        saved["accuracy"] = scores(work, args.jobs)
        benchmark.save(SAVED, saved)
    if wants("speed"):
        saved["speed"] = merged(saved.get("speed", {}), speed(work, args.rounds, names))
        benchmark.save(SAVED, saved)
    if wants("pages"):
        endless = {pdf for pdfs in saved["accuracy"]["too_slow"].values() for pdf in pdfs}
        for tool in names:  # saved after each, as one can take a quarter of an hour
            saved["pages"] = merged(saved.get("pages", {}), pages(work, saved["accuracy"]["rows"], endless, [tool]))
            benchmark.save(SAVED, saved)
    benchmark.save(SAVED, saved)
    if all(part in saved for part in ("size", "accuracy", "speed", "pages")):
        write(saved)


if __name__ == "__main__":
    main()
