#!/usr/bin/env python3
"""Whether every text in the window has its Danish in app/danish.blood.

  scripts/texts.py            fails when a text has no Danish, when a line has another number of {} than its English, or when the list is not in order
  scripts/texts.py --sort     puts the lines of the list in their order, after new ones were written anywhere in it
  scripts/texts.py --all      every text in the code, with the files it is in
  scripts/texts.py --unused   lines of the list that are no text in the code any more

A text is a string in the code of the window with a space or a capital letter in it. What is put in it while the program runs is {}. Strings
inside that are texts of their own. scripts/texts-not.txt has those that nobody reads, such as the names of parts of the window.
"""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# Beside the window itself: what other parts say that it shows.
MORE = ["actions/findings.blood", "compose/check.blood", "keep/keep.blood", "daemon/join.blood", "core/when.blood", "core/query.blood", "actions/seals.blood", "pdf/book.blood"]


def strings(code):
    """Every string outside comments, as (what stands before it, the text with {} for what is put in)."""
    out = []

    def quoted(i):
        # i is after the quote. Gives the text and where it ends.
        text = []
        while i < len(code) and code[i] != '"':
            c = code[i]
            if c == "\\":
                if code[i + 1] == "u" and code[i + 2 : i + 3] == "{":
                    end = code.index("}", i)
                    text.append(chr(int(code[i + 3 : end], 16)))
                    i = end + 1
                    continue
                text.append({"n": "\n", "t": "\t", "r": "\r", "0": "\0"}.get(code[i + 1], code[i + 1]))
                i += 2
            elif c == "$" and code[i + 1] == "{":
                i = plain(i + 2, True)
                text.append("{}")
            elif c == "$" and re.match(r"[A-Za-z_]", code[i + 1]):
                i += 1 + len(re.match(r"[A-Za-z_][A-Za-z_0-9]*", code[i + 1 :]).group())
                text.append("{}")
            else:
                text.append(c)
                i += 1
        return "".join(text), i + 1

    def plain(i, inside):
        depth = 0
        while i < len(code):
            c = code[i]
            if code.startswith("//", i):
                i = code.find("\n", i)
                if i < 0:
                    return len(code)
            elif c == '"':
                before = code[max(0, i - 60) : i]
                at = len(out)
                out.append(None)
                text, i = quoted(i + 1)
                out[at] = (before, text)
            elif c == "'" and re.match(r"'(\\.|[^\\'])'", code[i:]):
                i += len(re.match(r"'(\\.|[^\\'])'", code[i:]).group())
            elif c == "{":
                depth += 1
                i += 1
            elif c == "}":
                if inside and depth == 0:
                    return i + 1
                depth -= 1
                i += 1
            else:
                i += 1
        return i

    plain(0, False)
    return out


NAMES = re.compile(r"(\bkey: |\.child\(|v\.(row|col|stack|scroll|list|row_at|col_at|field|icon)\(|must_|\bspec\(|dbg\()$")


def is_text(before, text):
    bare = text.replace("{}", "")
    if not re.search(r"[A-Za-z]{2}", bare) and text not in ("A",):
        return False
    if NAMES.search(before):
        return False
    return bool(re.search(r"\s", bare.strip()) or re.search(r"[A-Z]", bare) or text != bare)


def texts():
    found = {}
    files = [f for f in sorted(glob.glob(f"{ROOT}/app/*.blood")) if not f.endswith(("_tests.blood", "/package.blood", "/danish.blood"))]
    for path in files + [f"{ROOT}/{m}" for m in MORE if os.path.exists(f"{ROOT}/{m}")]:
        with open(path, encoding="utf-8") as f:
            for before, text in strings(f.read()):
                if is_text(before, text):
                    found.setdefault(text, set()).add(os.path.relpath(path, ROOT))
    return found


def line(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def listed(name):
    path = f"{ROOT}/{name}"
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [x.rstrip("\n") for x in f if x.strip() and not x.startswith("#")]


def value(raw):
    raw = re.sub(r"\\u\{([0-9A-Fa-f]+)\}", lambda m: chr(int(m.group(1), 16)), raw)
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), raw)


ROW = re.compile(r'^    \("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\),$')


def danish():
    """The lines of the list as (English, Danish, the line), and the file around them."""
    with open(f"{ROOT}/app/danish.blood", encoding="utf-8") as f:
        code = f.read().split("\n")
    first = next(i for i, l in enumerate(code) if l.startswith("const DANISH")) + 1
    last = next(i for i in range(first, len(code)) if code[i] == "]")
    rows = []
    for l in code[first:last]:
        m = ROW.match(l)
        if not m:
            sys.exit(f"this is not a line of the list: {l}")
        rows.append((value(m.group(1)), value(m.group(2)), l))
    return rows, code[: first - 1], code[last:]


def everywhere():
    """Every string in the whole program, for lines about what other parts say."""
    out = set()
    for path in glob.glob(f"{ROOT}/*/*.blood"):
        if not path.endswith(("_tests.blood", "/danish.blood")):
            with open(path, encoding="utf-8") as f:
                out.update(text for _, text in strings(f.read()))
    return out


def main():
    rows, head, tail = danish()
    if "--sort" in sys.argv:
        rows.sort(key=lambda r: r[0].encode("utf-8"))
        with open(f"{ROOT}/app/danish.blood", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(head + [f"const DANISH: [(str, str); {len(rows)}] = ["] + [r[2] for r in rows] + tail))
        return
    found = {t: sorted(w) for t, w in texts().items()}
    if "--all" in sys.argv:
        for t, where in found.items():
            print(f"{line(t)}\t{' '.join(where)}")
        return
    known = {r[0] for r in rows}
    if "--unused" in sys.argv:
        for t in sorted(known - everywhere()):
            print(line(t))
        return
    wrong = []
    skipped = set(listed("scripts/texts-not.txt"))
    for t in found:
        if t not in known and line(t) not in skipped:
            wrong.append(f"no Danish: {line(t)}\t{' '.join(found[t])}")
    for english, there, _ in rows:
        if english.count("{}") != there.count("{}") or not there.strip():
            wrong.append(f"not the same number of {{}}: {line(english)}")
        if (english[:1] == " ", english[-1:] == " ") != (there[:1] == " ", there[-1:] == " "):
            wrong.append(f"a space at the start or the end: {line(english)}")
    for a, b in zip(rows, rows[1:]):
        if a[0].encode("utf-8") >= b[0].encode("utf-8"):
            wrong.append(f"not in order, use --sort: {line(b[0])}")
    for w in wrong:
        print(w)
    if wrong:
        sys.exit(f"{len(wrong)} things are wrong with app/danish.blood")
    print(f"all {len(found) - len(skipped & {line(t) for t in found})} texts have their Danish")


if __name__ == "__main__":
    main()
