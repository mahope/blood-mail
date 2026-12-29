"""Tries public.txt and public.py by themselves, without a guest: words.py FOLDER. FOLDER is scripts/windows-guest.

First the list: nothing on it may take any text at all, and every case and point has to be there. Then the lines of words.txt, which have to come through as
they are, and lines with a marked link and a marked secret, of which nothing may come through. words.ps1 tries the same with what is in the guest.
"""
import os
import re
import subprocess
import sys
import tempfile

folder = sys.argv[1]
program, here = os.path.join(folder, "public.py"), os.path.dirname(os.path.realpath(__file__))
MARK = "https://files.example.test/draft?sig=MARKED-LINK&token=MARKED-SECRET"
wrong = 0


def check(good, what, more=""):
    global wrong
    if not good:
        wrong += 1
        print(f"WRONG words: {what}. {more}")


def ask(*args, given=b""):
    r = subprocess.run([sys.executable, "-I", program, *args], input=given, capture_output=True)
    return r.returncode, r.stdout.decode("ascii"), r.stderr.decode("ascii", "replace")


# ---- the list

CLASSES = {"[0-9]", "[0-9a-f]", "[0-9A-F]", "[A-Z]", "[0-3]", "[0-7]", "[01]", "[1-4]", "[12]", "[0-36]", "[0-2]", "[0-5]", "[ABC]", "[\\\\/]"}


def too_wide(pattern):
    """What in a pattern could take words that nobody has written down."""
    bare = re.sub(r"\\[.\\()|?+*\[\]{}^$]", "", re.sub(r"\[[^\]]*\]", lambda m: "" if m[0] in CLASSES else "\0", pattern))
    bare = bare.replace(r"(?=\s|$)", "").replace(r"(?=\S)", "")
    return [w for w in ("\0", ".", "\\", "*", "+") if w in bare]


with open(os.path.join(folder, "public.txt"), encoding="ascii") as f:
    rules = [x for x in f.read().splitlines() if x.strip() and not x.startswith("#")]
for x in rules:
    check(x.split(" ")[0] in ("name", "lead", "part") and not too_wide(x.split(" ", 1)[1]), "a pattern can take any text", x[:120])
for x in ".", "a.b", r"\S{1,9}", r"\w", "[a-z]{1,40}", "[^ ]", "x*", "[0-9]+", r"[\x20-\x7e]{1,9}":
    check(too_wide(x), "a pattern that is too wide is not found", x)

lines = []
for name in "cases.txt", os.path.join("rehearse", "three.txt"):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        lines += [x.split() for x in f if re.match(r"[ABC]\s", x)]
check(len(lines) > 60, "there are too few cases", len(lines))
said = []
for p in lines:
    said += [f"12:00:00 {w} {p[1]}{more}" for w, more in (("BEGINS", " turn 1"), ("ENDED", ""), ("NEXT", ""), ("STOPPED", " at its first fault"))]
    said += [f"12:00:00 PASS {p[1]} {q.rstrip('?~')}, 3 times" for q in p[4:]]
code, out, err = ask("lines", given="\n".join(said).encode())
check(code == 0 and out.splitlines() == said, "a case or a point is not on the list", err or [x for x in said if x not in out.splitlines()][:5])

# ---- what the guest says

with open(os.path.join(here, "words.txt"), encoding="ascii") as f:
    pairs = [x[2:].rstrip("\n") for x in f if x[:2] in ("> ", "< ")]
right = ["12:00:00 " + x.replace("#", "99") for x in pairs[1::2]]
check(len(right) > 40 and len(pairs) % 2 == 0, "words.txt is not whole")
code, out, err = ask("lines", given="\n".join(right).encode())
check(code == 0 and out.splitlines() == right, "public.py changes what it has to leave", [(a, b) for a, b in zip(right, out.splitlines()) if a != b][:3])
# Before anybody has looked at it, as when it went past `Log`.
raw = ["12:00:00 " + x.replace("\\n", " // ").replace("%", "/home/x/").replace("~", MARK) for x in pairs[0::2]] + [
    MARK, f"12:00:00 {MARK}", f"12:00:00    {MARK}", f"12:00:00 SEEN {MARK}", f"12:00:00 BROKEN letters {MARK}", f"12:00:00 BEGINS {MARK}", f"12:00:00 CUT letters {MARK}",
    f"12:00:00 PASS letters names, 3 times {MARK}", f"{MARK} 12:00:00 PASS letters names, 3 times", f"12:00:00 SEEN 5 files are as they were before the fault // {MARK}",
    f"12:00:00 SEEN an answer that is not on the list, 5 characters {MARK}", f"\x1b[2J{MARK}", f"BdsDxe: loading Boot0004 \"{MARK}\"", f"::error::{MARK}", "\u00e6\u00f8\u00e5 " + MARK]
code, out, err = ask("lines", given="\n".join(raw).encode())
check(code == 0 and "MARKED" not in out and "example.test/" not in out and "::" not in out, "something marked came through public.py", [x for x in out.splitlines() if "MARKED" in x][:3])
check("BdsDxe" not in out and out.count("an answer that is not on the list") > 10, "what was held back is not told", out[-300:])
check(not re.search(r"(?m)^12:00:00 PASS letters names, 3 times$", out.split("\n")[len(pairs) // 2 + 8]), "a line that stands behind something else counts")
for how, given in ("parts", f"setup: done\n{MARK}\r\n"), ("sums", f"letters\tletters\t{'a' * 64}\t-\tv013\tsame\nletters\t{MARK}\t-\t-\tv013\tsame\n{MARK}\n"):
    code, out, err = ask(how, given=given.encode())
    check(code == 0 and "MARKED" not in out and len(out.splitlines()) == given.count("\n") and out.startswith(given.split("\n")[0]), f"{how} does not do what it has to", out)

# ---- lines that the host acts on may not get lost

for x, wants in {
    f"12:00:00 BROKEN everything {MARK}": "12:00:00 BROKEN everything an answer",
    f"12:00:00 FAIL chain-1 names {MARK}": "12:00:00 FAIL chain-1 names an answer",
    f"12:00:00 UNSURE {MARK}": "12:00:00 UNSURE an answer",
    f"12:00:00 LATE letters {MARK}": "12:00:00 LATE letters an answer",
    f"{MARK} there is a network in this machine {MARK}": " BROKEN everything there is a network in this machine",
    f"12:00:00 SEEN there is a network in this machine {MARK}": "12:00:00 BROKEN everything there is a network in this machine",
    f"12:00:00 {MARK} BROKEN everything": "12:00:00 BROKEN everything ",
    "\x1b[2J\x1b[01;01HBdsDxe: starting Boot0004 12:00:00 BEGINS letters turn 1": "12:00:00 BEGINS letters turn 1",
}.items():
    code, out, err = ask("lines", given=x.encode())
    check(code == 0 and wants in out and "MARKED" not in out, "a line that the host needs is lost", (x[:60], out))
with tempfile.TemporaryDirectory() as t:
    raw, after = os.path.join(t, "raw"), os.path.join(t, "next")
    with open(raw, "wb") as f:
        f.write(b"12:00:00 ENDED letters\n12:00:01 NEXT we")
    code, out, err = ask("guest", raw, "0", after)
    check(out == "12:00:00 ENDED letters\n" and open(after).read() == "23", "a line without an end does not wait", out)
    with open(raw, "ab") as f:
        f.write(b"ek\n")
    code, out, err = ask("guest", raw, "23", after)
    check(out == "12:00:01 NEXT week\n" and open(after).read() == "42", "a line that waited is not whole", out)
    with open(raw, "ab") as f:
        f.write(b"12:00:02 ALL CASES DONE")
    code, out, err = ask("guest", raw, "42", after, "last")
    check(out == "12:00:02 ALL CASES DONE\n", "the last line without an end is lost", out)
    # It fails closed, and says nothing of what it was given.
    code, out, err = ask("guest", os.path.join(t, MARK[-13:]), "0", after)
    check(code != 0 and out == "" and "MARKED" not in err, "it does not fail when it cannot read", err)
if wrong:
    print(f"{wrong} things are wrong with the words")
    sys.exit(1)
print("nothing but what is on the list comes through")
