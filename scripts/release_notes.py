#!/usr/bin/env python3
"""Prints what CHANGELOG.md says about a version, for its release page: scripts/release_notes.py 0.1.1

Stops when the version isn't the one of the packages, or has no date yet. The lines of a paragraph become one, as GitHub
shows every line break of a release page."""
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
version = sys.argv[1] if len(sys.argv) == 2 else sys.exit("usage: scripts/release_notes.py VERSION")
project = (root / "packages/python/pyproject.toml").read_text()
if f'\nversion = "{version}"\n' not in project:
    sys.exit(f"the packages aren't {version}: see \"Set the version\" in docs/releasing.md")
parts = re.split(r"^## (.*)\n", (root / "CHANGELOG.md").read_text(), flags=re.M)
found = [text for title, text in zip(parts[1::2], parts[2::2]) if re.fullmatch(re.escape(version) + r" - \d{4}-\d\d-\d\d", title)]
if len(found) != 1:
    sys.exit(f'CHANGELOG.md should have one part "## {version} - DATE"')
print(re.sub(r"\n +(?=\S)", " ", found[0]).strip().replace("\n### ", "\n## ").replace("### ", "## ", 1))
