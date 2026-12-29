"""Lets only through what is on public.txt, so that nothing of what the guest, a program or Windows has said is seen as it is.

public.py guest RAW FROM NEXT [last]   the lines of the guest in the file RAW from the byte FROM on. NEXT is a file that gets where to go on. A line
                                       that has no end yet waits, but not with `last`
public.py lines                        lines with a time, as count.py says them
public.py parts                        lines without a lead, as of setup.ps1 and stores.sh
public.py sums                         the list of the stores that the guest gave

It writes to standard output. It looks at what common.ps1 has looked at already, and trusts nothing of that. Whoever runs it uses what it wrote only
when it ended with 0. A line that has something else in it keeps how it begins, because run.sh and verdict.py go by that. The rest of it is told
as a number of characters.
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
NETWORK = "there is a network in this machine"
ALL = "BROKEN everything"


def read_list(path):
    names, kinds = {}, {"lead": [], "part": []}
    with open(path, encoding="ascii") as f:
        for line in f.read().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            kind, _, rest = line.partition(" ")
            if kind == "name":
                name, _, rest = rest.partition(" ")
            for n, p in names.items():
                rest = rest.replace("{" + n + "}", f"(?:{p})")
            if re.search(r"\{[A-Z]", rest):
                raise ValueError("a name on the list is not known")
            if kind == "name":
                names[name] = rest
            else:
                kinds[kind].append(rest)
    return re.compile("(?:" + "|".join(kinds["lead"]) + ")"), re.compile("(?:" + "|".join(kinds["part"]) + ")")


LEAD, PART = read_list(os.path.join(HERE, "public.txt"))


def parts(text):
    """Each part as it is, or how long it was."""
    out = []
    for p in text.split(" // "):
        p = " ".join(p.split())
        if p:
            out.append(p if PART.fullmatch(p) else f"an answer that is not on the list, {len(p)} characters")
    return " // ".join(out)


def plain(data):
    """Only letters of ASCII. What moves a cursor goes, and all of what stands in it."""
    text = data.decode("ascii", "replace").replace("\r", "")
    return re.sub(r"[^\t\x20-\x7e\ufffd]", "", re.sub(r"\x1b\[[0-9;=?]*[A-Za-z]", "", text)).replace("\ufffd", "?")


def line_of(data):
    """What is shown of one line, or nothing at all when only the firmware has said it."""
    text = plain(data)
    # The first line of the guest can stand behind what the firmware wrote.
    if "BdsDxe:" in text or b"\x1b" in data:
        at = re.search(r"[0-9]{2}:[0-9]{2}:[0-9]{2} (?=[A-Z ])", text)
        rest = text[at.start():] if at and LEAD.match(text, at.end()) else ""
        if not rest and not NETWORK in text and not ALL in text:
            return "" if "BdsDxe:" in text or not text.strip() else f"   a line that is not on the list, {len(text)} characters"
        text = rest or text
    if not text.strip():
        return ""
    at = re.match(r"[0-2][0-9]:[0-5][0-9]:[0-5][0-9] ", text)
    when, rest = (at[0], text[at.end():]) if at else ("", text)
    lead = LEAD.match(rest) if at else None
    if lead:
        said = parts(rest[lead.end():])
        shown = when + lead[0] + (" " if said and not lead[0].endswith(" ") else "") + said
    else:
        shown = f"{when}   a line that is not on the list, {len(rest)} characters"
    # These two stop all of it at once, wherever they stand and whatever stands beside them.
    when = when or time.strftime("%H:%M:%S ")
    if NETWORK in text and " " + NETWORK not in shown:
        shown = f"{when}{ALL} {NETWORK}, so nothing is tried"
    elif ALL in text and f" {ALL}" not in shown:
        shown = f"{when}{ALL} a line of the trial could not be looked at"
    return shown


def sums_of(text):
    """One store: its case, the name it is counted under, two sums, and what it came from."""
    draft = r"\+draft:(?:newdraft=After|between=Text)"
    good = re.compile(
        r"[a-z]+(?:-[a-z0-9]+){0,2}\t[a-z0-9-]{1,24}\t(?:[0-9a-f]{64}|-|@SLOW:data/mail\.db)\t(?:[0-9a-f]{64}|-)\t(?:v01[0-3](?:-kill|-kill-log|-kill-again)?|big)"
        rf"\t(?:same|back|look)(?: \+message:(?:third|fourth)| {draft}){{0,2}}(?: emptied:[0-9a-f]{{64}}:(?:[0-9a-f]{{64}}|-))?(?: calls:(?:(?:[a-z]{{1,9}}|update-back)=[0-9]{{1,4}}(?:-[0-9]{{1,4}})?,?){{1,7}})?(?: since:[0-9]{{10}}-[0-9]{{10}})?")
    case, label = (text.split("\t") + ["", ""])[:2]
    known = PART.fullmatch(f"{case} {label}:")
    return text if good.fullmatch(text) and known else f"a line that is not on the list, {len(text)} characters"


def main():
    what, out = sys.argv[1], []
    if what == "guest":
        raw, start, after, last = sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5:] == ["last"]
        with open(raw, "rb") as f:
            f.seek(start)
            data = f.read()
        if not last:
            data = data[: data.rfind(b"\n") + 1]
        out = [line_of(x) for x in data.split(b"\n")]
    else:
        data = sys.stdin.buffer.read()
        for x in data.split(b"\n"):
            x = x.strip(b"\0")
            if x.strip():
                out.append(line_of(x) if what == "lines" else {"parts": parts, "sums": sums_of}[what](plain(x)))
    sys.stdout.write("".join(x + "\n" for x in out if x))
    sys.stdout.flush()
    if what == "guest":
        with open(after, "w") as f:
            f.write(str(start + len(data)))


try:
    main()
except Exception as e:
    # Not the words of it: they can have some of the line in them.
    sys.exit(f"public.py: {type(e).__name__}")
