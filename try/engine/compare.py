#!/usr/bin/env python3
"""Compares what the engine draws with what Chrome draws, for every page in a folder.

  compare.py chrome PAGES OUT          pictures and boxes from Chrome
  compare.py score OUT ENGINE SHOWN    a table, and both pictures beside each other with what differs

Two numbers for each page. `dots`: the share of the dots that are clearly different. `boxes`: the share of the elements that Chrome shows and that
stand within 2 points of the same place, with the same size within 2 points.
"""
import difflib
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

WIDE, HIGH = int(os.environ.get("WIDE", 680)), 1900
SCALE, DARK = float(os.environ.get("SCALE", 1)), os.environ.get("DARK") == "1"
CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ASK = """<script>addEventListener('load',()=>{const a=[...document.querySelectorAll('*')].filter(e=>e.tagName!='SCRIPT'&&e.tagName!='HTML').map(e=>{const r=e.getBoundingClientRect();
return [e.tagName.toLowerCase(),r.x+scrollX,r.y+scrollY,r.width,r.height,e.getClientRects().length]});const p=document.createElement('pre');p.id='boxes-of-chrome';
p.textContent=JSON.stringify({high:Math.ceil(document.documentElement.getBoundingClientRect().bottom),wide:document.documentElement.scrollWidth,room:innerWidth,all:a});document.documentElement.replaceChildren(p)})</script>"""


def chrome(*args, wide=WIDE):
    return subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--force-device-scale-factor={SCALE}", f"--blink-settings=preferredColorScheme={0 if DARK else 1}",
                           "--host-resolver-rules=MAP * ~NOTFOUND", f"--window-size={wide},{HIGH}", *args], capture_output=True, timeout=60)


def from_chrome(pages, out):
    out.mkdir(parents=True, exist_ok=True)
    for page in sorted(pages.glob("*.html")):
        chrome(f"--screenshot={out.resolve() / (page.stem + '.png')}", page.resolve().as_uri())
        asks = out / (page.stem + ".asks.html")
        asks.write_bytes(page.read_bytes() + ASK.encode())
        found, more = None, 0
        # On Windows the window has a frame of its own in it, but not when a picture is taken.
        for _ in range(2):
            said = chrome("--dump-dom", asks.resolve().as_uri(), wide=WIDE + more).stdout.decode("utf-8", "replace")
            found = re.search(r'<pre id="boxes-of-chrome">(.*?)</pre>', said, re.S)
            short = WIDE - json.loads(html.unescape(found[1]))["room"] if found else 0
            if not short:
                break
            more += short
        asks.unlink()
        (out / (page.stem + ".json")).write_text(html.unescape(found[1]) if found else "{}")


def boxes_alike(theirs, ours):
    mine = []
    for line in ours.read_text("utf-8", "replace").splitlines():
        c = line.split("\t")
        mine.append((c[0].lower(), None if c[1] == "-" else [float(x) for x in c[1:5]]))
    pairs = difflib.SequenceMatcher(None, [t[0] for t in theirs], [m[0] for m in mine], autojunk=False)
    good = seen = 0
    worst = []
    for a, b, n in pairs.get_matching_blocks():
        for i in range(n):
            t, m = theirs[a + i], mine[b + i][1]
            if not t[5] or t[3] * t[4] == 0:
                continue
            seen += 1
            far = 9999 if m is None else max(abs(x - y) for x, y in zip(t[1:5], m))
            good += far <= 2
            if far > 2:
                worst.append((round(far), t[0], [round(x) for x in t[1:5]], m and [round(x) for x in m]))
    shown = sum(1 for t in theirs if t[5] and t[3] * t[4])
    return good / max(shown, 1), shown - seen, sorted(worst, key=lambda w: -w[0])[:3]


def score(chromes, ours, shown):
    import numpy as np
    from PIL import Image
    shown.mkdir(parents=True, exist_ok=True)
    rows = []
    for said in sorted(chromes.glob("*.json")):
        name, t = said.stem, json.loads(said.read_text())
        if not (ours / f"{name}.png").exists() or not t:
            rows.append((name, None, 0.0, "nothing was drawn"))
            continue
        a, b = (np.asarray(Image.open(d / f"{name}.png").convert("RGB")).astype(int)[:int(HIGH * SCALE), :int(WIDE * SCALE)] for d in (chromes, ours))
        h, w = min(len(a), len(b)), min(a.shape[1], b.shape[1])
        a, b = a[:, :w], b[:, :w]
        # Only as far down as there is something in either.
        high = int(min(h, max(t["high"] * SCALE, 1)))
        off = np.abs(a[:high] - b[:high]).max(axis=2) > 40
        alike, lost, worst = boxes_alike(t["all"], ours / f"{name}.boxes")
        rows.append((name, off.mean(), alike, f"high {t['high']}" + (f", {lost} not found" if lost else "") + (f", worst {worst[0]}" if worst else "")))
        mark = a.copy()
        mark[:high][off] = (255, 0, 160)
        Image.fromarray(np.hstack([b[:high], np.full((high, 12, 3), 90), a[:high], np.full((high, 12, 3), 90), mark[:high]]).astype("uint8")).save(shown / f"{name}.png")
    print(f"{'page':34} {'dots':>8} {'boxes':>8}")
    for name, dots, alike, more in rows:
        print(f"{name:34} {'-' if dots is None else f'{dots:.2%}':>8} {alike:>8.1%}  {more}")
    done = [r for r in rows if r[1] is not None]
    if done:
        print(f"{len(done)} pages: {sum(r[1] <= 0.002 for r in done)} within 0.2 % of the dots, {sum(r[1] <= 0.02 for r in done)} within 2 %, "
              f"{sum(r[2] >= 0.95 for r in done)} with 95 % of the boxes in place")


if sys.argv[1] == "chrome":
    from_chrome(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))
else:
    score(*(pathlib.Path(p) for p in sys.argv[2:5]))
