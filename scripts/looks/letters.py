#!/usr/bin/env python3
"""Reads from the fonts of Windows what safe/letters.blood says about them: over the line, under it, and the space of a line. Usage: letters.py"""
import os
import re
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
FONTS = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")


def read(path):
    b = open(path, "rb").read()
    at = struct.unpack_from(">I", b, 12)[0] if b[:4] == b"ttcf" else 0
    t = {b[at + 12 + i * 16:at + 16 + i * 16]: struct.unpack_from(">I", b, at + 20 + i * 16)[0] for i in range(struct.unpack_from(">H", b, at + 4)[0])}
    em = struct.unpack_from(">H", b, t[b"head"] + 18)[0]
    up, down, gap = struct.unpack_from(">hhh", b, t[b"hhea"] + 4)
    o = t[b"OS/2"]
    flags = struct.unpack_from(">H", b, o + 62)[0]
    typo = struct.unpack_from(">hhh", b, o + 68)
    win = struct.unpack_from(">HH", b, o + 74)
    if flags & 128:
        up, down, gap = typo
    return [round(x / em, 3) for x in (up, -down, up - down + gap)], [round(x / em, 3) for x in win]


said = dict(re.findall(r"^\s+(\d+) => \(([\d., ]+)\),", open(f"{ROOT}/safe/letters.blood", encoding="utf-8").read(), re.M)) if os.path.exists(f"{ROOT}/safe/letters.blood") else {}
files = dict(re.findall(r'^\s+(\d+) => "(\S+\.tt[fc])[^"]*"', open(f"{ROOT}/app/letters.blood", encoding="utf-8").read(), re.M | re.I)) if said else {}
wrong = 0
for n, f in sorted(files.items(), key=lambda x: int(x[0])):
    path = f"{FONTS}/{f}"
    if not os.path.exists(path):
        print(n, f, "is not here")
        continue
    (up, down, line), win = read(path)
    own = [float(x) for x in said[n].split(",")]
    same = all(abs(a - b) < 0.006 for a, b in zip(own, (up, down, line)))
    wrong += not same
    print(n, f, "said", own, "is", [up, down, line], "win", win, "" if same else "WRONG")
sys.exit(1 if wrong else 0)
