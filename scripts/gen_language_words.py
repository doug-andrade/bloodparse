#!/usr/bin/env python3
"""Writes language_words.blood: the most common words of the languages that OCR can find by itself, and accented letters.

usage: scripts/gen_language_words.py FOLDER > src/ocr/language_words.blood
FOLDER gets the lists of https://github.com/tesseract-ocr/langdata_lstm that aren't in it yet."""
import os
import re
import subprocess
import sys
import unicodedata

COMMIT = "07930fd9f246622c26eb5de794d9212ceac432d3"
WORDS = 250
GROUPS = [
    ("LATIN", "the Latin script", "eng fra deu spa ita por nld pol ces slk ron hun swe nor dan fin est lav lit hrv slv tur vie ind cat glg eus sqi isl afr"),
    ("CYRILLIC", "the Cyrillic script", "rus ukr bul srp mkd bel kaz mon kir"),
    ("ARABIC", "the Arabic script", "ara fas urd"),
    ("DEVANAGARI", "Devanagari", "hin mar nep"),
]
# letters that have no parts in Unicode, and the Arabic letters that Tesseract's Arabic data hasn't
WHOLE = dict(zip("łđøıðßæœþ", ["l", "d", "o", "i", "d", "ss", "ae", "oe", "th"])) | dict(zip("کیگپچژہھۃىأإآ", "كيكبجزهههيااا"))


def fold(c):
    if c in WHOLE:
        return WHOLE[c]
    if unicodedata.category(c) == "Mn" and (c < "\u0370" or "\u0600" <= c <= "\u06ff"):
        return ""
    base = unicodedata.normalize("NFD", c)
    return base[0] if "a" <= base[0] <= "z" else c


def words_of(folder, language, least):
    path = os.path.join(folder, f"{language}.wordlist")
    if not os.path.exists(path):
        url = f"https://raw.githubusercontent.com/tesseract-ocr/langdata_lstm/{COMMIT}/{language}/{language}.wordlist"
        subprocess.run(["curl", "-sSfL", "-o", path, url], check=True)
    out = {}
    with open(path, encoding="utf8", errors="ignore") as f:
        for line in f:
            word = "".join(map(fold, unicodedata.normalize("NFC", line.strip().lower())))
            is_word = all(c.isalpha() or unicodedata.category(c)[0] == "M" for c in word) and any(c.isalpha() for c in word)
            if least == 2 and not re.fullmatch("[a-z]+", word):
                is_word = False
            if is_word and len(word) >= least:
                out.setdefault(word)
            if len(out) == WORDS:
                break
    return list(out)


if len(sys.argv) != 2:
    sys.exit(__doc__)
os.makedirs(sys.argv[1], exist_ok=True)
print(f"""/// The most common words of languages, for `find_language.blood`. Written by scripts/gen_language_words.py from the lists of
/// https://github.com/tesseract-ocr/langdata_lstm, commit {COMMIT}.
namespace bloodparse;

/// How many words each language has.
const COMMON_WORDS: u64 = {WORDS}""")
for name, script, languages in GROUPS:
    languages = languages.split()
    print(f"""
/// Languages in {script}, by Tesseract's names, with their words from the most common one on, as `fold_letter` writes them.
const {name}_WORDS: [(str, str); {len(languages)}] = [""")
    for language in languages:
        words = words_of(sys.argv[1], language, 2 if name == "LATIN" else 1)
        if len(words) != WORDS:
            sys.exit(f"{language}: only {len(words)} words")
        print(f'    ("{language}", "{" ".join(words)}")')
    print("]")
folds = {}
for i in range(0x80, 0x1F00):
    c = chr(i)
    if c == c.lower() and unicodedata.category(c) in ("Ll", "Lo", "Mn") and fold(c) != c:
        folds[i] = fold(c)
print(f"""
/// What `fold_letter` writes for small letters with accents and the like, in the order of their numbers.
const FOLDED_LETTERS: [(u32, str); {len(folds)}] = [""")
for i, to in sorted(folds.items()):
    print(f'    (0x{i:x}, "{to}")')
print("]")
