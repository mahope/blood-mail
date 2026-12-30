#!/usr/bin/env python3
"""Writes what was measured as a short table: round-sum.py NUMBERS COST"""
import re
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
# The version that is compared with is asked the same after this line.
new, _, old = text.partition("the program before the change")


def spread(name, part):
    m = re.search(r"^ *" + re.escape(name) + r": p50 ([\d.]+) ms, p95 ([\d.]+) ms, p99 ([\d.]+) ms, worst ([\d.]+) ms \((\d+) runs\)", part, re.M)
    return [float(x) for x in m.groups()] if m else None


rows = [
    ("Hold: the smallest question, while the index is made", "the smallest question, while the index is made", 2, 200, 1000),
    ("A search, while the index is made", "a search, while the index is made", 1, None, None),
    # Above this the pieces have to be files of their own, which can be put together while others are asked.
    ("The same, until all was there", "until it has all that the index knows, while that is made", 3, 5000, 5000),
    ("A key, the newest first", "every key press, the newest first", 1, 120, 500),
    ("The same, until all was there", "every key press, the newest first, until all was there", 1, 120, 500),
    ("A key, the best first", "every key press, the best first", 1, 250, 1000),
    ("The same, until all was there", "every key press, the best first, until all was there", 1, 250, 1000),
    ("A page of 200", "a whole page of 200", 3, 1000, 1000),
    ("A page of 200, until all was there", "a whole page of 200, until all was there", 3, 1000, 1000),
]
print("| | p50 | p95 | p99 | worst | runs | limit | |\n|---|---|---|---|---|---|---|---|")
for title, name, at, most, worst in rows:
    s = spread(name, new)
    if not s:
        print(f"| {title} | not measured | | | | | | |")
        continue
    limit = "" if most is None else f"p{[50, 95, 99][at]} {most}, worst {worst}" if at < 3 else f"worst {worst}"
    good = "" if most is None else "holds" if s[at] <= most and s[3] <= worst else "**DOES NOT HOLD**"
    print(f"| {title} | " + " | ".join(f"{x:.0f}" for x in s) + f" | {limit} | {good} |")
print()
waits = sorted((float(m[1]), m[0]) for m in re.findall(r"after (\d+) s a search waited ([\d.]+) ms", new))[::-1]
print(f"- searches that waited more than a second for the index while it was made: {len(waits)}" + "".join(f"; {w / 1000:.1f} s after {t} s" for w, t in waits[:8]))
for m in re.findall(r"^  of those, answered first without the index.*$", new, re.M): print("- " + m.strip())
for want in ["a large mailbox:", "the longest thread", "the store:", "all is in the index after", "the second index:", "the daemon had at most", "the process with the index ended", "both find the same", "FAIL"]:
    for line in new.splitlines() if want != "both find the same" and want != "FAIL" else text.splitlines():
        if want in line: print("- " + line.strip())
if "all is in the index after" not in new: print("- **It was stopped before all was in the index.** The last: " + ([x.strip() for x in new.splitlines() if x.startswith("  after ")] or ["nothing"])[-1])

most, began, last = {}, {}, {}
try:
    for line in open(sys.argv[2], encoding="utf-8", errors="replace"):
        m = re.match(r"(\d+) (\w+) (\d+) user (\d+) kernel (\d+) memory (\d+) most (\d+)", line)
        if not m: continue
        t, what, pid, user, kernel, now, peak = int(m[1]), m[2], m[3], int(m[4]), int(m[5]), int(m[6]), int(m[7])
        most[what] = max(most.get(what, 0), peak, now)
        began.setdefault((what, pid), (t, user + kernel))
        last[(what, pid)] = (t, user + kernel)
except OSError: pass
for what in sorted(most):
    used = sum(last[k][1] - began[k][1] for k in last if k[0] == what)
    time = sum(last[k][0] - began[k][0] for k in last if k[0] == what)
    print(f"- {what}: at most {most[what]} MB, {used / 10 / time if time else 0:.0f} % of one core on average")
