#!/usr/bin/env python3
"""How deep can a message be? `deep.py SHOW FOLDER`: tables, and other things, inside each other, with several sizes of stack."""
import pathlib
import subprocess
import sys
import time

show, out = str(pathlib.Path(sys.argv[1]).resolve()), pathlib.Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
KINDS = {
    "tables": ("<table width='100%'><tr><td>", "</td></tr></table>"),
    "boxes": ("<div style='padding:1px'>", "</div>"),
    "columns": ("<div style='display:flex;flex-direction:column'>", "</div>"),
}
for kind, (a, b) in KINDS.items():
    for deep in (12, 25, 40, 100):
        page = out / f"{kind}-{deep}.html"
        page.write_text("<!doctype html><body>" + a * deep + "word" + b * deep)
        (out / "list").write_text(f"{page.as_posix()}\t{(out / page.stem).as_posix()}\n")
        said = []
        for stack in (1, 8, 64, 256):
            t = time.monotonic()
            try:
                r = subprocess.run([show, str(out / "list"), "680", "1", str(stack), "raw"], capture_output=True, timeout=8)
                said.append(f"{stack} MB: " + (f"{time.monotonic() - t:.2f} s" if r.returncode == 0 and b"lay=" in r.stdout else f"ended with {r.returncode}"))
            except subprocess.TimeoutExpired:
                said.append(f"{stack} MB: more than 8 s")
        print(f"{kind:8} {deep:4}   " + ", ".join(said), flush=True)
