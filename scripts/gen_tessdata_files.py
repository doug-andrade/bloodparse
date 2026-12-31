#!/usr/bin/env python3
"""Writes tessdata_files.blood: which languages Tesseract's best and fast data have, and the hash of each file.

usage: scripts/gen_tessdata_files.py BEST FAST > src/ocr/tessdata_files.blood
BEST is a clone of https://github.com/tesseract-ocr/tessdata_best and FAST one of
https://github.com/tesseract-ocr/tessdata_fast; ones without the files will do:
git clone --filter=blob:none --no-checkout https://github.com/tesseract-ocr/tessdata_best"""
import subprocess
import sys


def git(clone, *args):
    return subprocess.run(["git", "-C", clone, *args], check=True, capture_output=True, text=True).stdout


if len(sys.argv) != 3:
    sys.exit(__doc__)
print("""/// The language data for Tesseract that can be downloaded. Written by scripts/gen_tessdata_files.py.
namespace bloodparse;""")
for clone, repository, prefix in (sys.argv[1], "tessdata_best", "TESSDATA"), (sys.argv[2], "tessdata_fast", "TESSDATA_FAST"):
    rows = []
    for line in git(clone, "ls-tree", "-r", "HEAD").splitlines():
        (_, _, sha), name = line.split("\t")[0].split(), line.split("\t")[1]
        if name.endswith(".traineddata"):
            rows.append(f'    ("{name.removesuffix(".traineddata")}", "{sha}")')
    print(f"""
/// The commit of https://github.com/tesseract-ocr/{repository} that the files are from.
const {prefix}_COMMIT: str = "{git(clone, "rev-parse", "HEAD").strip()}"

/// Each language, with the hash that Git has of its file: the SHA-1 of "blob ", its length, a zero and its bytes.
const {prefix}_FILES: [(str, str); {len(rows)}] = [""")
    print("\n".join(rows))
    print("]")
