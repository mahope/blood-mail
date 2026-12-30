#!/usr/bin/env python3
"""Our changes to the engine, made in the fetched copy: `fixes.py FOLDER`. Each must fit exactly once, or nothing is built."""
import pathlib
import sys

DOC = "pub struct Doc {\n"
CHANGES = [
    # As in browsers: a table does not hand on that it is centred by `align` or `<center>` to what is in it.
    ("engine/cascade.blood", "    finish(mut s, p, root, item, n != NONE &&",
     "    if s.i.align_block && n != NONE && d.nodes[n].kind == .Element && d.nodes[n].tag == \"table\" {\n"
     "        s.i.align = .Start\n        s.i.justify = false\n        s.i.align_block = false }\n"
     "    finish(mut s, p, root, item, n != NONE &&"),
    # A page can be told that the reader prefers dark.
    ("engine/page.blood", "vh: o.p.vh, p3: o.in_p3(), dead: move dead }", "vh: o.p.vh, p3: o.in_p3(), dark: o.dark, dead: move dead }"),
    ("engine/shelf.blood", "    h.word(if o.in_p3() { 1 } else { 0 })\n",
     "    h.word(if o.in_p3() { 1 } else { 0 })\n    h.word(if o.dark { 1 } else { 0 })\n"),
    ("engine/api.blood", "/// New window size.\n",
     "/// Whether the reader prefers dark, for `prefers-color-scheme`.\n"
     "pub fn Doc.prefer_dark(mut o: Doc, dark: bool) { if dark != o.dark { o.dark = dark; o.loaded = false; o.todo.all = true } }\n"
     "/// New window size.\n"),
]

root = pathlib.Path(sys.argv[1])
holds = [p for p in sorted((root / "engine").glob("*.blood")) if DOC in p.read_bytes().decode()]
if len(holds) != 1:
    sys.exit("the page was not found")
for name, old, new in CHANGES + [(holds[0].relative_to(root), DOC, DOC + "    dark: bool = false\n")]:
    path = root / name
    text = path.read_bytes().decode()
    if text.count(old) != 1:
        sys.exit(f"{name}: {text.count(old)} places fit: {old[:60]!r}")
    path.write_bytes(text.replace(old, new).encode())
print(f"{len(CHANGES) + 1} changes")
