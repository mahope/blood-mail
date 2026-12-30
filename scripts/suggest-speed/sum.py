#!/usr/bin/env python3
"""Sums up what `timing` wrote. Usage: sum.py NAME=FILE..."""
import collections
import sys


def said(ns):
    ns = sorted(ns)
    pick = lambda p: ns[min(int(len(ns) * p), len(ns) - 1)] / 1e6
    return f"p50 {pick(0.5):6.2f}  p95 {pick(0.95):6.2f}  worst {ns[-1] / 1e6:6.2f} ms"


for arg in sys.argv[1:]:
    name, path = arg.split("=", 1)
    rows = [x.rstrip("\n").split("\t") for x in open(path, encoding="utf-8")]
    print(f"== {name}, {len(rows)} keys")
    print("offers      ", said([int(x[0]) for x in rows]))
    print("search      ", said([int(x[1]) for x in rows]))
    print("both        ", said([int(x[0]) + int(x[1]) for x in rows]))
    for n in sorted({x[2] for x in rows}):
        some = [int(x[0]) for x in rows if x[2] == n]
        print(f"offers, asked {n}", said(some), len(some))
    one = sorted(((int(x[0]), int(x[1]), n, x[4]) for n, x in enumerate(rows)), key=lambda t: -(t[0] + t[1]))[:14]
    print("slowest keys of all:", "; ".join(f"#{n} [{k}] {a / 1e6:.1f}+{b / 1e6:.1f}" for a, b, n, k in one))
    for what, i in (("offers", 0), ("search", 1)):
        by = collections.defaultdict(list)
        for x in rows:
            by[x[4]].append(int(x[i]))
        worst = sorted(by.items(), key=lambda kv: -sorted(kv[1])[len(kv[1]) // 2])[:12]
        print(f"slowest {what}, the middle of the rounds:", "; ".join(f"[{k}] {sorted(v)[len(v) // 2] / 1e6:.1f}" for k, v in worst))
