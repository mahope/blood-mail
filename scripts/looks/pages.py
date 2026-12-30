"""Shows invented mail in Chrome twice, as it was written and as the filter writes it again, and counts the dots that are not the same.

pages.py FILTER OUT
"""
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mails

FILTER, OUT = [os.path.abspath(a) for a in sys.argv[1:3]]
SMALL = {
    "grid-areas": "<style>.g{display:grid;grid-template:\"a a\" 40px \"b c\" auto/1fr 2fr;gap:8px}.a{grid-area:a;background:#fc9}.b{background:#9cf}</style><div class=g><p class=a>a<p class=b>b<p>c</div>",
    "container": "<style>.o{container-type:inline-size}@container (min-width:300px){.i{color:#fff;background:#063;padding:1em 2em}}</style><div class=o><div class=i>inside</div></div>",
    "variables": "<style>:root{--c:oklch(.6 .2 30);--p:calc(4px * 3)}.a{color:var(--c);padding:var(--p,2px);border:1px solid color-mix(in srgb,var(--c) 40%,white)}</style><div class=a>variables</div>",
    "nesting": "<style>.a{color:#c00;& b{color:#090;&:hover{color:blue}}@media (width>=200px){font-size:22px}}</style><p class=a>one <b>two</b>",
    "layers": "<style>@layer a,b;@layer b{p{color:green}}@layer a{p{color:red}}@supports (display:grid){p{border-left:4px solid}}</style><p>layered",
    "pseudo": "<style>li::marker{content:\"\\2713  \";color:#0a0}p::before{content:\"\\201C\" '\\201D  ';font-weight:700}</style><p title='<b>said'>text<ul><li>one<li>two</ul>",
    "shapes": "<style>.a{width:200px;height:90px;background:conic-gradient(from 30deg,red,blue 40%,#0f08);clip-path:polygon(0 0,100% 20%,80% 100%);filter:drop-shadow(2px 2px 3px #0008) hue-rotate(20deg)}</style><div class=a></div>",
    "columns": "<div style='columns:3 90px;column-rule:1px dotted #888;text-align:justify;hyphens:auto' lang=en>%s</div>" % ("Several words that go on for a while and then stop. " * 9),
    "quirks": "<table width=300 border=1 cellspacing=0 cellpadding=6 align=right bgcolor=ffeecc><tr><td rowspan=2 nowrap>a a<td width=50%>b<tr><td valign=bottom height=60>c</table><font size=+2 color=#336699 face=georgia>text</font><center>middle</center>",
    "unclosed": "<ul><li>one<li>two<ul><li>three</ul><li>four</ul><p>a<b>b<i>c</b>d</i>e<p>f<div>g</p>h<table><tr>x<td>y<table><tr><td>z",
    "selectors": "<style>p:not(.a):nth-of-type(2n+1 ){color:#c0c}.a+p~p{background:#eee}[title^=\"x\"]{outline:2px solid #00c}div>*:is(b,i):first-child{font-size:2em}p:has(>u){letter-spacing:.2em}</style><p class=a>1<p>2<p title=xy>3<p>4<u>u</u><div><b>5</b><i>6</i></div>",
    "important": "<style>#a{color:red!important;margin:-4px 0 0 2.5em;width:min(80%,240px);line-height:1.8}</style><p id=a style='color:blue;font:italic 700 18px/1.2 Georgia,\"Times New Roman\",serif'>text that is long enough for some lines in this box",
    "details": "<details open><summary>more</summary>inside</details><blockquote type=cite>said</blockquote><pre>  a\tb\n  c</pre><hr noshade size=4 width=60% color=red>",
    "dark": "<style>:root{color-scheme:light dark}@media (prefers-color-scheme:dark){body{background:#000}}@media only screen and (max-width:480px){.w{width:100%!important}}.w{width:500px;background:#def}</style><div class=w>text",
    "outlook": "<!--[if mso]><table><tr><td><![endif]--><div style='mso-line-height-rule:exactly;*zoom:1;filter:progid:DXImageTransform.Microsoft.gradient(startColorstr=\"#fff\");color:#800;padding:6px'>a</div><!--[if !mso]><!--><b>b</b><!--<![endif]--><o:p>&nbsp;</o:p>",
    "backgrounds": "<td background=cid:photo1><div style=\"background:#ffd url('cid:photo1') no-repeat right 10px top/60px auto,linear-gradient(90deg,#fff,#cde);height:120px\">over</div>",
}


def chrome(page, png):
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", "--window-size=720,2400", "--user-data-dir=" + png + ".profile",
                    "--screenshot=" + png, "file://" + page], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False)


def one(job):
    name, html, parts = job
    folder = os.path.join(OUT, name)
    os.makedirs(os.path.join(folder, "p"), exist_ok=True)
    raw = html if isinstance(html, bytes) else html.encode()
    with open(os.path.join(folder, "page.html"), "wb") as f:
        f.write(raw)
    said = subprocess.run([FILTER, folder], capture_output=True, text=True, check=False).stdout.split("\n")
    # What the numbers stand for.
    for i, line in enumerate(said[1:]):
        if line.startswith("part ") and line[5:] in parts:
            with open(os.path.join(folder, "p", str(i)), "wb") as f:
                f.write(parts[line[5:]])
    for i, (key, data) in enumerate(parts.items()):
        with open(os.path.join(folder, "part%d.png" % i), "wb") as f:
            f.write(data)
        raw = raw.replace(b"cid:" + key.encode(), b"part%d.png" % i)
    with open(os.path.join(folder, "raw.html"), "wb") as f:
        f.write(raw)
    a, b = os.path.join(folder, "a.png"), os.path.join(folder, "b.png")
    chrome(os.path.join(folder, "raw.html"), a)
    chrome(os.path.join(folder, "paged.html"), b)
    r = subprocess.run(["compare", "-metric", "AE", a, b, os.path.join(folder, "differ.png")], capture_output=True, text=True, check=False)
    subprocess.run("rm -rf %s/*.profile" % folder, shell=True, check=False)
    return name, r.stderr.strip()[:80], said[0]


# One of them says nothing about its letters: they are read as in old mail, and are in UTF-8 when it gets here.
jobs = [(m[0], m[2] if m[3] else "<meta charset=utf-8>" + m[2].encode("latin-1").decode("cp1252"), {k: v for k, v in m[4].items()}) for m in mails.MAILS]
photo = dict(next(m for m in mails.MAILS if m[0] == "07-pictures")[4])
jobs += [("s-" + k, "<!DOCTYPE html><meta charset=utf-8>" * (k != "quirks") + v, photo if "cid:" in v else {}) for k, v in SMALL.items()]
with ThreadPoolExecutor(3) as pool:
    for name, dots, took in pool.map(one, jobs):
        print("dots %-16s %-12s of %d, filter %s us" % (name, dots, 720 * 2400, took))
