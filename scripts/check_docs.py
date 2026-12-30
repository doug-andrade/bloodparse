#!/usr/bin/env python3
"""Find what the docs name that isn't there, and files that they leave out.

Looks at every Markdown file but those in fixtures, for links and anchors that lead nowhere, names of files in `backticks`
that no file has, source files that ARCHITECTURE.md doesn't name, scripts that docs/checks.md doesn't, options in the agent
skill that the program doesn't have, and an AGENTS.md of more than 8 KiB, as agents read it at the start of every task. Also for
`Map` and `Set` in the Office reader, which may not be used there (ARCHITECTURE.md). Needs only Python and Git."""
import fnmatch, os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
files = sorted(f for f in listed.split("\0") if f and (ROOT / f).exists())
docs = [f for f in files if f.endswith(".md") and not f.startswith("fixtures/")]
problems = []

# Written in the docs as examples, or files of Blood or ONNX Runtime
ELSEWHERE = {"x.blood", "x_tests.blood", "SKILL.md", "onnxruntime_c_api.h"}
NAME = re.compile(r"`([\w./*-]+\.(?:blood|py|sh|mjs|cjs|js|ts|md|yml|c|h|patch|toml|json|lock))(?: [^`\n]*)?`")


def without_code(text):
    return re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)


def anchors(path):
    """The anchors GitHub gives the headings of a file."""
    found, seen = set(), {}
    for title in re.findall(r"^#+ +(.*)$", without_code((ROOT / path).read_text()), re.M):
        title = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", title).strip().lower()
        slug = re.sub(r"[^\w\- ]", "", title).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        found.add(f"{slug}-{n}" if n else slug)
    return found


def named(name, places=files):
    return any(fnmatch.fnmatchcase(f, name) or fnmatch.fnmatchcase(f, "*/" + name) for f in places)


for doc in docs:
    text = without_code((ROOT / doc).read_text())
    links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:href|src|srcset)="([^"]+)"', text)
    for link in links:
        if re.match(r"[a-z]+:", link):
            continue
        path, _, anchor = link.partition("#")
        target = os.path.normpath(os.path.join(os.path.dirname(doc), path)) if path else doc
        if not (ROOT / target).exists():
            problems.append(f"{doc}: no file for the link {link}")
        elif anchor and target.endswith(".md") and anchor not in anchors(target):
            problems.append(f"{doc}: no heading for the link {link}")
    for name in sorted(set(NAME.findall(text))):
        if name not in ELSEWHERE and not named(name):
            problems.append(f"{doc}: no file is called {name}")

architecture = NAME.findall((ROOT / "ARCHITECTURE.md").read_text())
for f in files:
    name = os.path.basename(f)
    source = re.fullmatch(r"(src/(?:.*/)?|program/|wasm/)?[^/]+\.blood", f) and not f.endswith("_tests.blood") and name not in ("package.blood", "workspace.blood")
    if source and not any(fnmatch.fnmatchcase(f, pattern) or fnmatch.fnmatchcase(name, pattern) for pattern in architecture):
        problems.append(f"ARCHITECTURE.md: {f} isn't there")

for f in files:
    if re.fullmatch(r"[^/]+\.blood", f) and f not in ("package.blood", "workspace.blood"):
        problems.append(f"{f}: belongs in a folder of src")

checks = (ROOT / "docs/checks.md").read_text()
for f in files:
    if f.startswith("scripts/") and os.path.basename(f) not in checks:
        problems.append(f"docs/checks.md: {f} isn't there")

options = set(re.findall(r"^    (?:@cli\.Command\(.*?\) )?(\w+): ", (ROOT / "program/commands.blood").read_text(), re.M))
for option in sorted(set(re.findall(r"(?<![\w-])--([a-z][a-z-]+)", (ROOT / "skills/bloodparse/SKILL.md").read_text()))):
    if option != "help" and option.replace("-", "_") not in options:
        problems.append(f"skills/bloodparse/SKILL.md: the program has no option --{option}")

if (ROOT / "CLAUDE.md").read_text() != "@AGENTS.md\n":
    problems.append("CLAUDE.md: should only point to AGENTS.md, with the line @AGENTS.md")
if (size := (ROOT / "AGENTS.md").stat().st_size) > 8192:
    problems.append(f"AGENTS.md: {size} bytes, more than 8192. Move details to docs")

for f in files:
    # these have no secret, so whoever makes a file could choose names that all collide, and reading it would take minutes
    if f.startswith(("src/office/", "src/html/")) and re.search(r"(?<!BTree)\b(?:Ordered)?(?:Map|Set)(?:<|\.new)", (ROOT / f).read_text()):
        problems.append(f"{f}: uses Map or Set for what a file names. Take std.BTreeMap or std.BTreeSet")

print("\n".join(problems) or f"{len(docs)} documents: every link and file name leads somewhere")
sys.exit(bool(problems))
