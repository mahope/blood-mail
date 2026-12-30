#!/usr/bin/env python3
"""Writes the pages that are compared into a folder: invented messages with newer CSS, those of the repository, and one that is very long. Usage: modern.py REPO MAILS OUT"""
import pathlib
import shutil
import sys

HEAD = '<!doctype html><html lang="en"><head><meta charset="utf-8"><style>body{margin:0;font-family:Arial,sans-serif;color:#1f2937;background:#f3f4f6}%s</style></head><body>%s</body></html>'
TEXT = "The boats are in the water again, and there is room for more of us at the pier this year."

PAGES = {
    "flex": (".w{max-width:600px;margin:24px auto;background:#fff;border-radius:12px;padding:24px;box-shadow:0 2px 12px rgba(0,0,0,.12)}.r{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}.c{flex:1 1 160px;border:1px solid #d1d5db;border-radius:8px;padding:12px}.b{background:#0f766e;color:#fff;padding:10px 18px;border-radius:999px;text-decoration:none}",
             f'<div class="w"><div class="r"><h2>Harbour news</h2><a class="b" href="https://example.com/a">Read more</a></div><div class="r"><div class="c">{TEXT}</div><div class="c">Water is on.</div><div class="c">Power needs a blue plug.</div></div></div>'),
    "grid": (".g{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:16px}.g>*{background:#fff;padding:12px;border-radius:6px}.g>:first-child{grid-column:1/-1;background:#1e3a8a;color:#fff}.g>:nth-child(2){grid-row:span 2}",
             f"<div class=g><h1>Spring</h1><p>{TEXT} {TEXT}</p><p>Two</p><p>Three</p><p>Four</p><p>Five</p></div>"),
    "variables": (":root{--ink:#111827;--accent:#be123c;--pad:clamp(12px,4vw,32px)}.card{color:var(--ink);padding:var(--pad);margin:20px;background:#fff;border-left:6px solid var(--accent)}.card p:not(:last-child){margin-bottom:calc(var(--pad)/2)}.card a{color:var(--accent);text-underline-offset:3px}",
                  f'<div class=card><h2>Hello Ida</h2><p>{TEXT}</p><p>Write back <a href="https://example.com/x">here</a>.</p></div>'),
    "media": (".a{padding:20px;background:#fff}.wide{display:none}@media (min-width:600px){.wide{display:block;color:#15803d}.narrow{display:none}}@media (max-width:599px){.a{padding:4px}}@media (prefers-color-scheme:dark){body{background:#000;color:#fff}.a{background:#111}}",
              "<div class=a><p class=wide>Seen in a wide window.</p><p class=narrow>Seen in a narrow one.</p></div>"),
    "gradient": (".h{height:180px;background:linear-gradient(135deg,#4f46e5,#ec4899 60%,#f59e0b);color:#fff;display:flex;flex-direction:column;justify-content:end;padding:24px;border-radius:0 0 24px 24px}.r{width:120px;height:120px;border-radius:50%;margin:20px;background:radial-gradient(circle at 30% 30%,#fff,#38bdf8)}",
                 "<div class=h><b style='font-size:28px'>Summer sale</b><span>Until Sunday</span></div><div class=r></div>"),
    "wide": ("table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #cbd5e1;padding:6px 10px;white-space:nowrap;background:#fff}thead th{background:#e2e8f0;position:sticky;top:0}tr:nth-child(even) td{background:#f8fafc}",
             "<table><thead><tr>" + "".join(f"<th>Column {i}</th>" for i in range(14)) + "</tr></thead>" + "".join("<tr>" + "".join(f"<td>{r * 37 + c * 11}.00</td>" for c in range(14)) + "</tr>" for r in range(20)) + "</table>"),
    "scripts": ("p{font-size:18px;line-height:1.6;margin:16px;background:#fff;padding:8px}",
                "<p>\u00c6bler, \u00f8rreder og \u00e5l. \u201cCitat\u201d \u2013 1.234,50 \u20ac</p><p>\u041f\u0440\u0438\u0432\u0435\u0442, \u043a\u0430\u043a \u0434\u0435\u043b\u0430?</p><p dir=rtl>\u05e9\u05dc\u05d5\u05dd \u05e2\u05d5\u05dc\u05dd 123</p><p>\u4f60\u597d\uff0c\u4e16\u754c</p><p>\U0001f600 \u26f5 \u2705 \U0001f44d\U0001f3fd</p><p>e\u0301 fi ffl office</p>"),
    "quote": ("blockquote{margin:0 0 0 .8ex;border-left:1px solid #ccc;padding-left:1ex}pre{background:#0f172a;color:#e2e8f0;padding:12px;overflow:auto;border-radius:6px}ul{list-style:square}ol{list-style:lower-alpha}",
              f"<p>Yes, fine.</p><ul><li>One<li>Two<ol><li>first<li>second</ol></ul><pre>if tide:\n    keel_width = 2.4\n</pre><blockquote>{TEXT}<blockquote>{TEXT}</blockquote></blockquote>"),
    "effects": (".x{margin:24px;padding:20px;background:#fff;border-radius:16px;box-shadow:0 10px 30px -10px rgba(2,6,23,.4),inset 0 0 0 1px #e2e8f0}.t{letter-spacing:.12em;text-transform:uppercase;font-size:12px}.o{opacity:.5}.d{border:2px dashed #94a3b8;outline:3px solid #fde68a;outline-offset:4px;margin:16px;padding:8px}.j{text-align:justify}",
                f"<div class=x><div class=t>Letter spacing</div><p class=j>{TEXT} {TEXT} {TEXT}</p><p class=o>Half seen</p><div class=d>A dashed edge</div></div>"),
}

repo, mails, out = (pathlib.Path(p) for p in sys.argv[1:4])
out.mkdir(parents=True, exist_ok=True)
for f in sorted(mails.glob("*.html")):
    shutil.copy(f, out / f.name)
for kind in ("mail", "letters"):
    for f in sorted((repo / "safe/fixtures" / kind).glob("*.html")):
        b = f.read_bytes()
        # A program that shows mail puts this line first when the sender has not.
        shutil.copy(f, out / f"{kind}-{f.name}") if b.lstrip()[:9].lower() == b"<!doctype" else (out / f"{kind}-{f.name}").write_bytes(b"<!doctype html>" + b)
for name, (css, body) in PAGES.items():
    (out / f"new-{name}.html").write_text(HEAD % (css, body), "utf-8")
news = (repo / "safe/fixtures/letters/shop.html").read_text("utf-8")
(out / "long.html").write_text("<!doctype html>" + news * 40, "utf-8")
print(len(list(out.glob("*.html"))), "pages")
