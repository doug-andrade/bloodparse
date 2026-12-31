#!/usr/bin/env python3
"""Writes code_pages.blood: which characters the upper 128 bytes of old encodings are, as Python knows them.

usage: scripts/gen_code_pages.py > src/text/code_pages.blood
"""
PAGES = {n: f"cp{n}" for n in (437, 850, 852, 855, 857, 858, 860, 861, 862, 863, 864, 865, 866, 869, 874, *range(1250, 1259))}
PAGES |= {10000: "mac_roman", 10006: "mac_greek", 10007: "mac_cyrillic", 10029: "mac_latin2", 10079: "mac_iceland", 10081: "mac_turkish"}

print('''/// Which characters the bytes from 0x80 on are in old encodings with one byte for each character, by the number that
/// Windows gives them. Written by `scripts/gen_code_pages.py`.
namespace bloodparse;

/// Four digits for each of the 128 characters, FFFD where there is none.
const CODE_PAGES: Vec<(u32, str)> = [''')
for number, name in PAGES.items():
    signs = "".join(f"{ord(bytes([b]).decode(name, 'replace')):04X}" for b in range(128, 256))
    print(f'    ({number}, "{signs}"),')
print("]")
