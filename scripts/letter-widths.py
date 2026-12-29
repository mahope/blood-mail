#!/usr/bin/env python3
"""Checks that app/files.blood knows how wide the letters of our fonts are. What it says may never be too little.

Usage: scripts/letter-widths.py [--print]. With --print it writes the table for LETTERS.
"""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The slanted ones are only in the text of a message, which wraps by itself.
FONTS = ["InstrumentSans-400.ttf", "InstrumentSans-600.ttf", "InstrumentSans-Reading.ttf"]


def widths(path):
    """The width of each letter in thousandths of its size."""
    d = path.read_bytes()
    count = struct.unpack(">H", d[4:6])[0]
    tables = {}
    for i in range(count):
        tag, _, at, _ = struct.unpack(">4sIII", d[12 + 16 * i:28 + 16 * i])
        tables[tag.decode()] = at
    em = struct.unpack(">H", d[tables["head"] + 18:tables["head"] + 20])[0]
    metrics = struct.unpack(">H", d[tables["hhea"] + 34:tables["hhea"] + 36])[0]
    glyphs = {}
    cmap = tables["cmap"]
    for i in range(struct.unpack(">H", d[cmap + 2:cmap + 4])[0]):
        at = cmap + struct.unpack(">HHI", d[cmap + 4 + 8 * i:cmap + 12 + 8 * i])[2]
        if struct.unpack(">H", d[at:at + 2])[0] != 4:
            continue
        n = struct.unpack(">H", d[at + 6:at + 8])[0] // 2
        read = lambda where: struct.unpack(">%dH" % n, d[where:where + 2 * n])
        ends, starts, deltas, offsets = read(at + 14), read(at + 16 + 2 * n), read(at + 16 + 4 * n), read(at + 16 + 6 * n)
        for j in range(n):
            for c in range(starts[j], min(ends[j], 0xFFFE) + 1):
                glyph = c
                if offsets[j]:
                    where = at + 16 + 6 * n + 2 * j + offsets[j] + 2 * (c - starts[j])
                    glyph = struct.unpack(">H", d[where:where + 2])[0]
                    if glyph == 0:
                        continue
                glyph = (glyph + deltas[j]) & 0xFFFF
                if glyph:
                    glyphs[c] = glyph
    at = tables["hmtx"]
    return {c: struct.unpack(">H", d[at + 4 * min(g, metrics - 1):at + 4 * min(g, metrics - 1) + 2])[0] * 1000 / em for c, g in glyphs.items()}


def main():
    fonts = [widths(ROOT / "app/fonts" / name) for name in FONTS]
    most = {c: max(f.get(c, 0) for f in fonts) for c in set().union(*fonts)}
    if "--print" in sys.argv:
        print(", ".join(str(round(most[c])) for c in range(32, 127)))
        return 0
    code = (ROOT / "app/files.blood").read_text("utf-8")
    table = [int(x) for x in re.search(r"const LETTERS: .*?= \[(.*?)\]", code, re.S).group(1).replace("\n", " ").split(",") if x.strip()]
    others = int(re.search(r"const OTHER_LETTER: f32 = (\d+)\.0", code).group(1))
    known = {int(c, 16): int(w) for c, w in re.findall(r"\((0x[0-9a-f]+), (\d+)\.0\)", code)}
    wrong = [] if len(table) == 95 else ["LETTERS has %d letters" % len(table)]
    for c, real in sorted(most.items()):
        if c < 32 or c == 127:
            continue
        said = table[c - 32] if c < 127 and c - 32 < len(table) else known.get(c, others)
        # Half a thousandth is what rounding takes. Among the letters that have a width of their own, too much is wrong too.
        if real > said + 0.5 or (c < 127 or c in known) and said > real + 1:
            wrong.append("%r is %.1f and not %d" % (chr(c), real, said))
    print("\n".join(wrong) or "the widths of %d letters are right" % len(most))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
