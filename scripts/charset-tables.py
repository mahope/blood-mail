#!/usr/bin/env python3
"""Writes core/charset_tables.blood from the index files of the WHATWG Encoding Standard.

Usage: scripts/charset-tables.py DIR [--check]. DIR has the files from https://encoding.spec.whatwg.org/, such as index-big5.txt. One that is
not there is fetched. With --check nothing is written, and it fails when the file in the repository is another one.
"""
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "core" / "charset_tables.blood"
SINGLE = [
    "ibm866", "iso-8859-2", "iso-8859-3", "iso-8859-4", "iso-8859-5", "iso-8859-6", "iso-8859-7", "iso-8859-8", "iso-8859-10", "iso-8859-13",
    "iso-8859-14", "iso-8859-16", "koi8-r", "koi8-u", "macintosh", "windows-874", "windows-1250", "windows-1251", "windows-1253", "windows-1254",
    "windows-1255", "windows-1256", "windows-1257", "windows-1258", "x-mac-cyrillic",
]
# The name here, the file, and how many letters are in a row.
WIDE = [("GB18030", "gb18030", 190), ("JIS0208", "jis0208", 94), ("EUC_KR", "euc-kr", 190), ("BIG5", "big5", 157)]
DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def fetched(folder, name):
    path = folder / f"index-{name}.txt"
    if not path.exists():
        with urllib.request.urlopen(f"https://encoding.spec.whatwg.org/index-{name}.txt") as r:
            path.write_bytes(r.read())
    return [line.split("\t") for line in path.read_text("utf-8").split("\n") if line.strip() and not line.startswith("#")]


def three(code):
    return DIGITS[code >> 12] + DIGITS[code >> 6 & 63] + DIGITS[code & 63]


def rows(folder, name, width):
    table = {int(x[0]): int(x[1], 16) for x in fetched(folder, name)}
    return ["".join(three(table.get(r * width + i, 0)) for i in range(width)) for r in range(max(table) // width + 1)]


def block(name, about, lines):
    body = "\n".join("    " + x for x in lines)
    return f'/// {about}\npriv const {name}: str = """\n{body}\n    """\n'


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 1:
        sys.exit(__doc__)
    folder = Path(args[0])
    names = ", ".join(f'"{n}"' for n in SINGLE)
    ranges = [(int(x[0]), int(x[1], 16)) for x in fetched(folder, "gb18030-ranges")]
    pairs = ", ".join(f"({a}, {b})" for a, b in ranges)
    parts = [
        "namespace core\n",
        "// Made by scripts/charset-tables.py from the index files of the Encoding Standard, https://encoding.spec.whatwg.org/. Do not edit it here.\n"
        "// Copyright (c) WHATWG (Apple, Google, Mozilla, Microsoft), under the BSD 3-Clause License: see core/ENCODING-LICENSE.txt.\n"
        "//\n"
        "// Each letter is its number in Unicode, as three digits of base64, so that one is found without reading the others. \"AAA\" is no letter.\n",
        "/// The sets with one byte for each letter, in the order of the rows in `ONE_BYTE`.\n"
        f"priv const ONE_BYTE_NAMES: [str; {len(SINGLE)}] = [{names}]\n",
        block("ONE_BYTE", "The letters of the bytes from 128 on, 128 in each row.", [rows(folder, n, 128)[0] for n in SINGLE]),
        "/// Where GB18030 has four bytes for a letter: the first number of each stretch, and the letter it is.\n"
        f"priv const GB18030_RANGES: [(u32, u32); {len(ranges)}] = [{pairs}]\n",
    ]
    for name, file, width in WIDE:
        parts.append(block(name, f"{width} letters in each row.", rows(folder, file, width)))
    text = "\n".join(parts)
    if "--check" in sys.argv:
        if OUT.read_text("utf-8") != text:
            sys.exit(f"{OUT} is not what the files give")
        return
    OUT.write_text(text, "utf-8", newline="\n")


main()
