"""Says at the end how a machine went, and never takes silence for a pass: verdict.py CASES A|B|C OUT CODE

It reads what the guest said (OUT/lines.txt), what the host saw (host.txt) and what count.py found (count.txt), and sees for each case of
cases.txt that every point was shown. CODE is how run.sh itself ended. The number it ends with is the first of these that is there:
"""
import collections
import os
import re
import sys

KINDS = [
    (10, "The PROGRAM did something wrong", ("FAIL",)),
    (20, "This TRIAL went wrong itself. It says nothing about the program", ("BROKEN",)),
    (30, "The MACHINE stood still, or the time was over. It says nothing about the program", ("LATE", "STOOD STILL")),
    (40, "NOT DECIDED or NOT TRIED. That is no pass", ("UNSURE", "MISSING")),
]
# What the notes and the documents promise about Windows, and no machine tries here.
NOT_HERE = [
    "that the program says it when the processor is too old for it (no AVX2)",
    "what is new in the window itself: the settings, adding an account, what is said when it is not known whether a message was sent, and the choice of who it is from",
    "a backup and putting it back",
    "that an update is found and fetched over the network, and its signature read from there. Here the files are put in place without a network",
    "that 0.1.6, once it is installed, takes the version after it. That needs a later version",
    "a store that cannot be read already before the swap",
    "files of the new version that are damaged while it is on trial, with 0.1.0 to 0.1.2 installed",
    "a virus scanner, the room and the speed of a real computer, and a disk that loses what it said was written",
    "Linux and Android",
    "in a store that a new message came into: how many people, folders, tallies and threads there are after it, what the search words are, and of the new message itself how it begins in a list, its hash, its thread and which folder it is in. In a store from before 0.1.3: that the marks and the sums of files that the new version makes are the right ones. They are compared with those that 0.1.3 made of the same mail, where it made any",
    "a disk where a file cannot have two names, such as exFAT, so that there have to be three copies. According to the code, 0.1.3 and 0.1.6 use no store there at all, because Windows says that everybody owns each file on it. That was only read, and not tried. Three copies were only tried with programs that look like ours. What the two say on such a disk is under Seen, when it could be looked at",
    "that 0.1.3 still sends a message after an update that did not work. It sends only from an account whose server it has talked to, and there is none in this machine. It is tried on Linux with the same versions and a server that does not exist outside of that computer: rehearse/send.py",
    "that the installed version begins the new one again by itself when only that one ends after the swap. It is tried while the copies are made",
]

# So many times a case has to be ended by chance before a point with a ? may be missing.
LEAST = 20

cases, machine, out, code = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])


def lines(name):
    try:
        with open(os.path.join(out, name), encoding="utf-8", errors="replace") as f:
            return [x.rstrip() for x in f]
    except FileNotFoundError:
        return []


said = lines("lines.txt") + lines("host.txt") + lines("count.txt")
found, passed, open_points = collections.defaultdict(list), collections.Counter(), set()
times, not_hit, refused, known = {}, [], set(), {}
for line in said:
    m = re.match(r"\d\d:\d\d:\d\d (.*)", line)
    if not m:
        continue
    text = m[1]
    for _, _, words in KINDS:
        for word in words:
            if text.startswith(word + " "):
                found[word].append(text)
    if m := re.match(r"PASS (\S+) ([a-z0-9-]+)(?:, (\d+) times)?", text):
        passed[m[1], m[2]] += 1
        times[m[1], m[2]] = int(m[3] or 1)
    if m := re.match(r"NOT COVERED (\S+) ([a-z0-9-]+)", text):
        open_points.add((m[1], m[2]))
    if m := re.match(r"KNOWN (P[0-9]+) (\S+) ", text):
        known[m[1], m[2]] = text
    if m := re.match(r"NOT TRIED (\S+) ([a-z0-9-]+) ", text):
        refused.add((m[1], m[2]))

ended = {m[1] for x in said if (m := re.match(r"[\d:]+ ENDED (\S+)$", x))}
tried, not_tried, held = 0, [], {}
faults = {m[1] for x in said if (m := re.match(r"[\d:]+ (?:FAIL|UNSURE|BROKEN|LATE|SKIPPED) ([a-z0-9-]+)", x))}
with open(cases, encoding="utf-8") as f:
    for line in f:
        part = line.split()
        if not part or part[0] != machine:
            continue
        name, flags, points = part[1], part[3].split(","), part[4:]
        if "look" in flags:
            continue
        tried += 1
        missing = [p for p in points if p[-1] not in "?~" and not passed[name, p]]
        missing += [f"the known fault {f[6:]}" for f in flags if f.startswith("known:") and (f[6:], name) not in known]
        # Windows itself did not let us do what this needs. Its words are under NOT COVERED. See cases.txt about the ~.
        for p in (p.rstrip("~") for p in points if p.endswith("~")):
            if (name, p) in refused and not passed[name, p]:
                not_tried.append(f"{name} {p}")
            elif not passed[name, p]:
                missing.append(p)
        # See cases.txt about the ?. All of the others have to be there, and with them those that count the mail.
        for p in (p.rstrip("?") for p in points if p.endswith("?")):
            if passed[name, p]:
                continue
            if missing or (name, p) not in open_points or times.get((name, "kills"), 0) < LEAST or not {"counted", "step-second", "step-copying"} <= set(points):
                missing.append(p)
            else:
                not_hit.append(f"{name} {p}: not hit in Windows; every file operation was cut off one by one on Linux")
        # What needs another case that did not hold, says nothing, also when the host found that out later.
        lacks = [x for f in flags if f.startswith("needs:") for x, good in held.items() if not good and (x == f[6:] or x.startswith(f[6:] + "-"))]
        held[name] = name in ended and not missing and not lacks and name not in faults
        if lacks:
            found["MISSING"].append(f"{name} does not count, because it needs {' '.join(lacks)}, and that did not hold")
        elif name not in ended:
            found["MISSING"].append(f"{name} did not come to its end. Not shown: {' '.join(missing) or 'nothing'}")
        elif missing:
            found["MISSING"].append(f"{name} did not show: {' '.join(missing)}")
if not tried:
    found["BROKEN"].append(f"there are no cases for the machine {machine}")
if not any(" ALL CASES DONE" in x for x in said):
    found["MISSING"].append("the guest did not say that all cases are done")
# UNSURE says why too. Something that is only missing does not.
if code and not found["UNSURE"] and not any(found[w] for _, _, words in KINDS[:3] for w in words):
    found["BROKEN"].append(f"run.sh ended with {code}, and nothing says why")

print(f"\n=== Machine {machine}: {tried} cases, {len(passed)} points were shown")
answer = 0
for number, title, words in KINDS:
    all_of = [x for w in words for x in found[w]]
    print(f"--- {title}: {len(all_of) or 'nothing'}")
    for x in all_of[:60]:
        print(f"    {x[:600]}")
    if len(all_of) > 60:
        print(f"    and {len(all_of) - 60} more, see lines.txt and count.txt")
    if all_of and not answer:
        answer = number
print(f"--- KNOWN faults of the program that were seen again. They are no pass, and are to be mended in a later version: {len(known) or 'none'}")
for x in known.values():
    print(f"    {x[:600]}")
print("--- NOT COVERED by this")
for x in sorted({x for x in said if re.match(r"[\d:]+ NOT (COVERED|TRIED) ", x)}):
    print(f"    {x[9:]}")
for x in not_hit + NOT_HERE:
    print(f"    {x}")
print("--- Seen")
for x in said:
    if re.match(r"[\d:]+ SEEN ", x):
        print(f"    {x[:400]}")
open_ones = len(not_hit) + len(not_tried)
and_known = f", and with a known fault of the program: {', '.join(f'{x} in {c}' for x, c in sorted(known))}" if known else ""
# GREEN is a word for all three machines, and only result.py says it.
print({
    0: f"HELD, machine {machine}: every point that it has to show was shown and held{f', but for {open_ones} that may be missing: ' + ', '.join([x.split(':')[0] for x in not_hit] + not_tried) if open_ones else ''}{and_known}. What is under NOT COVERED was not tried. This is one machine of three",
    10: "RED, 10: a fault of the program", 20: "RED, 20: a fault of the trial", 30: "RED, 30: the machine stood still or was too slow", 40: "RED, 40: something is not decided",
}[answer])
sys.exit(answer)
