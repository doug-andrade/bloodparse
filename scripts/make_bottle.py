#!/usr/bin/env python3
"""Makes the Homebrew bottle for Macs out of the archive of a release, and puts its checksum into the formula.

Without a bottle, Homebrew takes a formula for something to build, and stops on a Mac whose Xcode isn't new enough for it. The
bottle holds the same files, where the formula's `install` puts them. Linux needs none: there Homebrew asks for no Xcode.
Usage: scripts/make_bottle.py ARCHIVE FORMULA OUT, where FORMULA has SUM_BOTTLE in place of the checksum."""
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

archive, formula, out = map(Path, sys.argv[1:])
text = formula.read_text()
version = re.search(r'^  version "(.+)"$', text, re.M)[1]
top = f"bloodparse/{version}"

files = {}
with tarfile.open(archive) as source:
    time = int(max(member.mtime for member in source))  # so that the same archive gives the same bottle
    for member in source:
        if member.isfile():
            name = member.name.split("/", 1)[1]
            # Homebrew puts these two beside `libexec` by itself
            place = name if name in ("LICENSE", "NOTICE") else f"libexec/{name}"
            files[place] = (source.extractfile(member).read(), 0o755 if member.mode & 0o100 else 0o644)
        elif not member.isdir():
            sys.exit(f"{member.name} is neither a file nor a folder")
without_bottle = re.sub(r"  bottle do\n.*?\n  end\n\n", "", text, count=1, flags=re.S)
files[".brew/bloodparse.rb"] = (without_bottle.encode(), 0o644)
receipt = {"homebrew_version": "4.6.20", "used_options": [], "unused_options": [], "built_as_bottle": True, "poured_from_bottle": False, "changed_files": None,
           "source_modified_time": time, "compiler": "clang", "aliases": [], "runtime_dependencies": [], "arch": "arm64"}
files["INSTALL_RECEIPT.json"] = (json.dumps(receipt).encode(), 0o644)

bottle = io.BytesIO()
with gzip.GzipFile("", "wb", 9, bottle, mtime=time) as packed, tarfile.open(fileobj=packed, mode="w", format=tarfile.GNU_FORMAT) as tar:
    def add(name, kind, mode, data=b"", link=""):
        entry = tarfile.TarInfo(name)
        entry.type, entry.mode, entry.mtime, entry.size, entry.linkname = kind, mode, time, len(data), link
        tar.addfile(entry, io.BytesIO(data))

    folders = {parent for name in [*files, "bin/bloodparse"] for parent in Path(top, name).parents if len(parent.parts) >= 2}
    for folder in sorted(folders):
        add(str(folder), tarfile.DIRTYPE, 0o755)
    for name, (data, mode) in sorted(files.items()):
        add(f"{top}/{name}", tarfile.REGTYPE, mode, data)
    add(f"{top}/bin/bloodparse", tarfile.SYMTYPE, 0o755, link="../libexec/bloodparse")

# Homebrew looks for this name. A bottle for macOS 15 (Sequoia) also serves later ones.
(out / f"bloodparse-{version}.arm64_sequoia.bottle.tar.gz").write_bytes(bottle.getvalue())
if text.count("SUM_BOTTLE") != 1:
    sys.exit(f"{formula} should have SUM_BOTTLE once")
formula.write_text(text.replace("SUM_BOTTLE", hashlib.sha256(bottle.getvalue()).hexdigest()))
