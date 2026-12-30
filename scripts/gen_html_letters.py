#!/usr/bin/env python3
"""Writes src/html/html_letters.blood: the names of characters in HTML, such as `&eacute;`, and the character sets with one byte per
character that old web pages use. Both come from Python's own tables, which follow the HTML standard and Unicode's mapping files.

    scripts/gen_html_letters.py
"""
import html.entities
import pathlib
import textwrap

OUT = pathlib.Path(__file__).resolve().parent.parent / "src/html/html_letters.blood"
# Python's name, and the others that pages use. windows-1252 is in Blood's own library
SETS = {
    "cp1250": "windows-1250 cp1250", "cp1251": "windows-1251 cp1251", "cp1253": "windows-1253 cp1253",
    "cp1254": "windows-1254 cp1254 iso-8859-9 latin5", "cp1255": "windows-1255 cp1255", "cp1256": "windows-1256 cp1256",
    "cp1257": "windows-1257 cp1257", "cp1258": "windows-1258 cp1258", "iso8859-2": "iso-8859-2 latin2", "iso8859-5": "iso-8859-5",
    "iso8859-7": "iso-8859-7", "iso8859-15": "iso-8859-15 latin9", "koi8-r": "koi8-r koi8", "koi8-u": "koi8-u",
}


def quoted(s):
    return "".join(c if c.isprintable() and c not in '"\\$' else f"\\u{{{ord(c):x}}}" for c in s)


names = sorted((k[:-1], v) for k, v in html.entities.html5.items() if k.endswith(";"))
bare = sorted(k for k in html.entities.html5 if not k.endswith(";"))
lines = [
    "/// The names of characters in HTML, and character sets of old web pages. Written by scripts/gen_html_letters.py.",
    "namespace bloodparse;", "",
    "/// Each name with its characters in hexadecimal, a line for each, in the order of their bytes.",
    'const HTML_NAMES: str = """',
    *(f"    {k} {'+'.join(f'{ord(c):x}' for c in v)}" for k, v in names), '    """', "",
    "/// Those that old pages write without a semicolon.",
    "const HTML_BARE_NAMES: str = \"\"\"", *textwrap.wrap(" ".join(bare), 118, initial_indent="    ", subsequent_indent="    "), '    """', "",
    "/// The names of each character set, and its characters from 128 on. U+FFFD stands where it has none.",
    f"const HTML_CHARACTER_SETS: [(str, str); {len(SETS)}] = [",
]
for python, sets in SETS.items():
    letters = "".join(bytes([c]).decode(python, "replace") for c in range(128, 256))
    assert len(letters) == 128, python
    lines.append(f'    ("{sets}", "{quoted(letters)}")')
lines += ["]", ""]
OUT.write_text("\n".join(lines))
