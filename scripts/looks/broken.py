"""Gives an engine broken pages, sheets, pictures and fonts, one process for each, and counts how it ends.

broken.py ENGINE FOLDER OUT [COUNT]: FOLDER has whole pictures and fonts to break. Everything written is invented.
"""
import base64, collections, json, os, random, re, resource, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

ENGINE, SEEDS, OUT = [os.path.abspath(a) for a in sys.argv[1:4]]
COUNT = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
FILTER = os.path.abspath(sys.argv[5])
BIG = 256 << 20
BEFORE = os.path.abspath(sys.argv[6]) if len(sys.argv) > 6 else None
PAIRS = []
SECONDS = 10
MEMORY = 1 << 30
os.makedirs(OUT, exist_ok=True)
WORK = os.path.join(OUT, "work")
os.makedirs(WORK, exist_ok=True)


def limit(stack=None):
    if stack:
        resource.setrlimit(resource.RLIMIT_STACK, (stack, stack))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 28, 1 << 28))


def run(page, name, stack=None, engine=None, keep=False):
    """How it ended, seconds, megabytes, and what it said."""
    said = os.path.join(WORK, name + ".said")
    png = os.path.join(WORK, name + ".png")
    began = time.monotonic()
    with open(said, "wb") as f:
        p = subprocess.Popen(["/usr/bin/time", "-f", "%M", "-o", said + ".kb", engine or ENGINE, "shot", page, "-o", png, "--width", "700", "--height", "900"], stdin=subprocess.DEVNULL,
                             stdout=f, stderr=f, preexec_fn=lambda: limit(stack), cwd=WORK, start_new_session=True)
        late = []
        timer = threading.Timer(SECONDS, lambda: (late.append(1), os.killpg(p.pid, 9)))
        timer.start()
        _, status, used = os.wait4(p.pid, 0)
        timer.cancel()
        p.returncode = 0
    seconds = time.monotonic() - began
    with open(said, "rb") as f:
        words = f.read(4000).decode("utf-8", "replace")
    os.unlink(said)
    try:
        with open(said + ".kb") as f:
            kb = int(f.read().split()[-1])
        os.unlink(said + ".kb")
    except (OSError, ValueError, IndexError):
        kb = 0
    drawn = os.path.exists(png) and os.path.getsize(png) > 0
    if drawn and not keep:
        os.unlink(png)
    if late:
        end = "hung"
    elif os.WIFSIGNALED(status):
        end = "signal %d" % os.WTERMSIG(status)
    elif os.WEXITSTATUS(status) > 128:
        end = "signal %d" % (os.WEXITSTATUS(status) - 128)
    elif os.WEXITSTATUS(status):
        end = "exit %d" % os.WEXITSTATUS(status)
    else:
        end = "ok" if drawn else "no picture"
    return end, seconds, kb / 1024, words.strip()


# Whole pages to break -------------------------------------------------------------

PAGE = """<!DOCTYPE html><html><head><meta charset=utf-8><title>Invented</title><style>
@media (max-width:900px){.a{width:50%%;float:left}} :root{--c:#c03;--w:calc(10px + 2vw)}
body{margin:0;font:14px/1.5 Arial,sans-serif;background:linear-gradient(90deg,#eee,#fff 40%%,var(--c))}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(80px,1fr)) [end] 2fr;gap:var(--w)}
.f{display:flex;flex-wrap:wrap;justify-content:space-between} .f>*{flex:1 1 90px}
.b{border:2px dashed #09c;border-radius:12px 40%%;box-shadow:0 2px 9px rgba(0,0,0,.4),inset 0 0 4px red;filter:blur(1px)}
td:nth-child(2n+1),p:not(.x):first-letter{color:hsl(200 50%% 40%%);text-shadow:1px 1px 2px #999}
.c{columns:3 90px;column-rule:1px solid;hyphens:auto;text-align:justify} li::before{content:counter(list-item,upper-roman) "\\201C"}
.t{transform:rotate(4deg) scale(1.1);clip-path:polygon(0 0,100%% 0,80%% 100%%);mask:linear-gradient(#000,transparent)}
@container (min-width:100px){.x{color:red}} .p{position:absolute;inset:4px auto auto 9px;z-index:2} .h:has(>b){margin-top:-3px}
%s</style></head><body bgcolor=#ffffff><center><table width=600 cellpadding=8 cellspacing=0 border=1 align=center>
<tr><td colspan=2 bgcolor="#224466"><font color=white size=5>Hello <b>there <i>you</b> two</i></font><td rowspan=2 valign=top>x
<tr><td width="30%%" style="padding:0 9px;border-collapse:collapse">one<td><img src="pic.png" width=80 height=40 alt="A picture"></table></center>
<div class="g"><div class=b>a</div><div class="t">b<div class=p>over</div></div><p class=x>c &amp; d &#x1F600; &nbsp;&copy</p></div>
<div class=f><a href="https://example.com/">link</a><button>ok</button><input value=7 type=checkbox checked><select><option>1<option selected>2</select></div>
<div class=c>A longer text with many words that must be broken into lines and into columns, and with a word as unbreakablelongasthis.</div>
<ul type=disc><li>one<li>two<ol start=5 reversed><li value=9>nine</ol></ul><p dir=rtl lang=ar>\u0627\u0644\u0633\u0644\u0627\u0645 abc 123</p>
<svg width=90 height=90 viewBox="0 0 10 10"><defs><linearGradient id=q><stop offset=0 stop-color=red /><stop offset=1 /></linearGradient>
<filter id=z><feGaussianBlur stdDeviation=".3"/><feTurbulence baseFrequency=".05" numOctaves=2 /></filter></defs>
<path d="M1 1C2 3 4 5 6 1.5 9L9 9a3 2 20 1 0 1 1z" fill="url(#q)" stroke=blue stroke-width=.3 stroke-dasharray="1 .2" filter="url(#z)"/><use href="#q"/><text x=1 y=5 font-size=2>t</text></svg>
<math><mfrac><mi>a</mi><msqrt><mn>2</mn></msqrt></mfrac></math><!--[if mso]><p>no</p><![endif]--><pre>  a\tb</pre><hr></body></html>"""
NUMBERS = ["0", "-1", "1e9", "-1e9", "1e30", "99999999999999999999", "4294967295", "2147483648", "18446744073709551615", ".0000001", "1e-30", "NaN", "infinity", "100000", "65536"]
WORDS = ["<table>", "<td>", "</table>", "<div>", "</div>", "<svg>", "</svg>", "<math>", "<template>", "<select>", "<b>", "</p>", "<p>", "<!--", "-->", "<![CDATA[", "<style>", "</style>", "<plaintext>",
         "{", "}", "(", ")", "calc(", "var(--c)", "var(--w)", ";", ":", "\"", "'", "\\", "url(", "@media ", "!important", "display:contents;", "display:table;", "display:inline-grid;", "display:ruby;",
         "position:fixed;", "position:sticky;", "float:right;", "writing-mode:vertical-rl;", "direction:rtl;", "display:table-cell;", "columns:2;", "contain:size;", "transform:rotateX(90deg);", "transform-style:preserve-3d;",
         "&#0;", "&#x10FFFF;", "&#xD800;", "\x00", "\u202e", "\u0301" * 30, "\U0001F468\u200d\U0001F469", "%", "em", "vw", "fr", "::before", ">", "+", "~", "*", "[a", ":is(", ":nth-child("]


def broken_text(rng, text):
    for _ in range(rng.choice([1, 1, 2, 4, 9, 30])):
        n = len(text)
        a = rng.randrange(n)
        b = min(n, a + rng.choice([1, 3, 20, 200, 900]))
        k = rng.randrange(8)
        if k == 0:
            text = text[:a] + text[b:]
        elif k == 1:
            text = text[:a] + text[a:b] * rng.choice([2, 3, 20]) + text[b:]
        elif k in (2, 3):
            text = text[:a] + rng.choice(WORDS) * rng.choice([1, 1, 2, 40]) + text[a:]
        elif k in (4, 5):
            found = list(re.finditer(r"\d+(\.\d+)?", text))
            if found:
                m = rng.choice(found)
                text = text[:m.start()] + rng.choice(NUMBERS) + text[m.end():]
        elif k == 6:
            c = rng.randrange(n)
            text = text[:c] + text[a:b] + text[c:]
        else:
            text = text[:a] + chr(rng.choice([0, 9, 34, 38, 60, 62, 123, 125, 0x7F, 0x300, 0xFFFD, 0x1F600])) + text[a + 1:]
        text = text or "x"
    return text


def broken_bytes(rng, data):
    d = bytearray(data)
    for _ in range(rng.choice([1, 2, 4, 16])):
        n = len(d)
        # What is first in a file says how large everything is.
        a = rng.randrange(min(n, 256)) if rng.random() < 0.5 else rng.randrange(n)
        k = rng.randrange(6)
        if k == 0:
            d[a] ^= 1 << rng.randrange(8)
        elif k == 1:
            d[a] = rng.choice([0, 1, 0x7F, 0x80, 0xFF])
        elif k == 2:
            for i in range(a, min(n, a + rng.choice([2, 4]))):
                d[i] = rng.choice([0, 0x7F, 0xFF])
        elif k == 3:
            del d[max(a, 8):]
        elif k == 4:
            b = min(n, a + rng.randrange(1, 64))
            c = rng.randrange(n)
            d[c:c + b - a] = d[a:b]
        else:
            del d[a:a + rng.randrange(1, 16)]
        if len(d) < 4:
            d += b"\0\0\0\0"
    return bytes(d)


# Pages made to be too much ----------------------------------------------------------

def hard():
    def page(body, css=""):
        return "<!DOCTYPE html><style>%s</style><body>%s" % (css, body)
    many = {}
    for n in (200, 1000, 5000, 20000, 100000):
        many["deep-div-%d" % n] = page("<div>" * n + "x")
        many["deep-span-%d" % n] = page("<span>" * n + "x")
        many["deep-b-%d" % n] = page("<b>" * n + "<p>x" * 20)
        many["deep-font-%d" % n] = page("<font color=red>" * n + "x")
        many["deep-svg-%d" % n] = page("<svg>" + "<g>" * n + "<path d='M0 0h9v9z'/>")
        many["deep-calc-%d" % n] = page("<p class=a>x", ".a{width:" + "calc(" * n + "1px" + ")" * n + "}")
        many["deep-is-%d" % n] = page("<p class=a>x", ":is(" * n + "p" + ")" * n + "{color:red}")
        many["deep-nest-%d" % n] = page("<p class=a>x", "p{" + "&{" * n + "color:red" + "}" * n + "}")
        many["wide-div-%d" % n] = page("<div>x</div>" * n)
        many["words-%d" % n] = page("word " * n)
        many["one-word-%d" % n] = page("w" * n)
        many["rules-%d" % n] = page("<p class=a>x</p>" * 50, "".join(".c%d p{color:red}" % i for i in range(n)))
    for n in (100, 400, 1500, 5000):
        many["deep-table-%d" % n] = page("<table><tr><td>" * n + "x")
        many["deep-flex-%d" % n] = page("<div class=f>" * n + "x", ".f{display:flex}")
        many["deep-column-flex-%d" % n] = page("<div class=f>" * n + "x", ".f{display:flex;flex-direction:column}")
        many["deep-grid-%d" % n] = page("<div class=f>" * n + "x", ".f{display:grid}")
        many["deep-inline-block-%d" % n] = page("<div class=f>" * n + "x", ".f{display:inline-block}")
        many["deep-float-%d" % n] = page("<div class=f>" * n + "x", ".f{float:left}")
        many["deep-absolute-%d" % n] = page("<div class=f>" * n + "x", ".f{position:absolute}")
        many["deep-columns-%d" % n] = page("<div class=f>" * n + "x", ".f{columns:2}")
        many["deep-opacity-%d" % n] = page("<div class=f>" * n + "x", ".f{opacity:.99}")
        many["deep-filter-%d" % n] = page("<div class=f>" * n + "x", ".f{filter:blur(1px)}")
        many["deep-turn-%d" % n] = page("<div class=f>" * n + "x", ".f{transform:rotate(1deg)}")
        many["deep-list-%d" % n] = page("<ul><li>" * n + "x")
        many["deep-quote-%d" % n] = page("<blockquote>" * n + "x")
        many["cells-%d" % n] = page("<table>" + "<tr>" + "<td>x" * n + "</table>")
        many["rows-%d" % n] = page("<table>" + "<tr><td>x<td>y" * n + "</table>")
        many["floats-%d" % n] = page("<i style='float:left;width:9px'>x</i>" * n)
        many["shadows-%d" % n] = page("<p>x", "p{box-shadow:" + ",".join(["0 0 9px red"] * n) + "}")
        many["backgrounds-%d" % n] = page("<p>x", "p{background:" + ",".join(["linear-gradient(red,blue)"] * n) + "}")
        many["stops-%d" % n] = page("<p>x", "p{background:linear-gradient(" + ",".join(["red"] * n) + ")}")
        many["has-%d" % n] = page("<div><b>x</b></div>" * n, "div:has(~div b){color:red} div:has(+div+div){margin:1px}")
    bomb = ":root{--a0:x x x x x x x x x x;" + "".join("--a%d:%s;" % (i, " ".join(["var(--a%d)" % (i - 1)] * 10)) for i in range(1, 12)) + "}"
    many["bomb-variables"] = page("<p>x", bomb + "p{font-family:var(--a11)} p::before{content:var(--a11)}")
    many["variable-circle"] = page("<p>x", ":root{--a:var(--b);--b:var(--a)} p{width:var(--a)}")
    use = "<svg><defs><g id=a0><path d='M0 0h1v1z'/></g>" + "".join("<g id=a%d>%s</g>" % (i, ("<use href='#a%d'/>" % (i - 1)) * 10) for i in range(1, 12)) + "</defs><use href='#a11'/></svg>"
    many["bomb-use"] = page(use)
    many["bomb-pattern"] = page("<svg width=500 height=500><defs>" + "".join("<pattern id=p%d width=.01 height=.01><rect width=99 height=99 fill='url(#p%d)'/></pattern>" % (i, i + 1) for i in range(12)) + "</defs><rect width=500 height=500 fill='url(#p0)'/></svg>")
    many["bomb-entity"] = page("&amp;" * 200000)
    sizes = ["1e9px", "1e30px", "-1e30px", "100000px", "1e9em", "1e300px"]
    for i, z in enumerate(sizes):
        for name in ("width", "height", "font-size", "padding", "margin", "border:solid", "line-height", "letter-spacing", "text-indent", "border-radius", "outline:solid", "column-width", "gap", "tab-size", "word-spacing"):
            prop, _, more = name.partition(":")
            many["large-%s-%d" % (prop, i)] = page("<div class=a>one two<pre>a\tb</pre></div>", ".a{%s:%s %s;background:red;display:grid;overflow:auto}" % (prop, z, more))
        for name in ("blur(%s)", "drop-shadow(0 0 %s red)"):
            many["large-%s-%d" % (name[:4], i)] = page("<div class=a>one two</div>", ".a{filter:%s}" % (name % z))
        many["large-shadow-%d" % i] = page("<div class=a>one two</div>", ".a{box-shadow:0 0 %s %s red;text-shadow:0 0 %s red}" % (z, z, z))
        many["large-bg-%d" % i] = page("<div class=a>one two</div>", ".a{background:linear-gradient(red,blue) 0 0/%s %s}" % (z, z))
        many["large-svg-%d" % i] = page("<svg width=%s height=%s viewBox='0 0 1 1'><circle r=1 stroke-width=.1 stroke=red stroke-dasharray=.00001 /></svg>" % (z[:-2], z[:-2]))
        many["large-svg-filter-%d" % i] = page("<svg width=500 height=500><filter id=a x=0 y=0 width=%s height=%s><feTurbulence numOctaves=99999999 baseFrequency=9 /><feMorphology radius=%s /><feGaussianBlur stdDeviation=%s /></filter><rect width=500 height=500 filter='url(#a)'/></svg>" % ((z[:-2],) * 4))
    small = {"bg": "background:linear-gradient(red,blue) 0 0/.001px .001px", "stripes": "background:repeating-linear-gradient(red 0,blue .00001px)", "cone": "background:repeating-conic-gradient(red 0,blue .00001deg)",
             "columns": "columns:1000000", "column-width": "columns:.001px;column-gap:0", "dash": "border:.01px dashed red", "font": "font-size:.0001px"}
    for k, v in small.items():
        many["small-" + k] = page("<div class=a>one two three</div>", ".a{height:800px;%s}" % v)
    for n in ("1000", "100000", "10000000", "4000000000", "99999999999999999999"):
        many["repeat-" + n] = page("<div class=a><i>x</i></div>", ".a{display:grid;grid-template-columns:repeat(%s,1px)}" % n)
        many["line-" + n] = page("<div class=a><i>x</i></div>", ".a{display:grid} i{grid-column:%s;grid-row:-%s}" % (n, n))
        many["span-" + n] = page("<div class=a><i>x</i></div>", ".a{display:grid} i{grid-area:span %s/span %s}" % (n, n))
        many["colspan-" + n] = page("<table><tr><td colspan=%s rowspan=%s>x<td>y<tr><td>z</table>" % (n, n))
        many["colspan-many-" + n] = page("<table>" + ("<tr>" + "<td colspan=1000 rowspan=65534>x" * 20) * 20 + "</table>")
        many["counter-" + n] = page("<ol start=%s><li>x<li value=-%s>y</ol>" % (n, n), "li{list-style:upper-roman} li::before{counter-increment:a %s;content:counter(a,lower-greek)}" % n)
        many["clamp-" + n] = page("<p>x", "p{-webkit-line-clamp:%s;display:-webkit-box;-webkit-box-orient:vertical;overflow:hidden;order:%s;z-index:%s}" % (n, n, n))
        many["textarea-" + n] = page("<textarea rows=%s cols=%s>x</textarea><input size=%s><select size=%s><option>1</select><hr size=%s><font size=%s>x</font><img src=pic.png hspace=%s border=%s>" % ((n,) * 8))
        many["frameset-" + n] = "<frameset cols='%s*,1*' rows='%s'><frame><frame></frameset>" % (n, n)
    many["path-long"] = page("<svg width=700 height=900><path stroke=red fill=none stroke-dasharray='.01' stroke-width=9 stroke-linejoin=round d='M0 0" + "".join("L%d %d" % (i * 37 % 700, i * 91 % 900) for i in range(20000)) + "'/></svg>")
    many["path-arc"] = page("<svg width=700 height=900><path stroke=red d='M0 0A1e30 1e30 1e30 1 1 1e30 1e30C1e300 1e300 -1e300 0 9 9z'/></svg>")
    many["frames-self"] = page("<iframe srcdoc=\"" + "<iframe srcdoc='x'>" * 50 + "\"></iframe><object data='.'></object><embed src='#'>")
    many["import-self"] = page("<link rel=stylesheet href=self.css>x")
    many["picture-in-picture"] = page("<img src=self.svg>x")
    many["marks"] = page("a" + "\u0301" * 100000)
    many["rtl-levels"] = page("\u202e\u202da" * 50000)
    many["attributes"] = page("<p " + " ".join("a%d=x" % i for i in range(50000)) + ">x")
    many["classes"] = page("<p class='" + " ".join("a%d" % i for i in range(50000)) + "'>x", ".a1.a2.a3{color:red}")
    many["empty"] = ""
    many["zeros"] = "\0" * 100000
    return many


# The work ------------------------------------------------------------------------------

ROWS = []
FILTERED = []
LOCK = threading.Lock()


def one(kind, name, write, stack=None, filtered=False):
    folder = os.path.join(WORK, name)
    os.makedirs(folder, exist_ok=True)
    page = write(folder)
    if filtered:
        f = subprocess.run([FILTER, folder], capture_output=True, timeout=60, check=False)
        took = f.stdout.decode("utf-8", "replace").split("\n")[0].strip()
        if f.returncode or not took.isdigit():
            with LOCK:
                ROWS.append(("filter alone", name, "exit %d" % f.returncode, 0, 0, took + f.stderr.decode("utf-8", "replace")[:3000]))
            return
        FILTERED.append(int(took))
        # Nothing that was asked for is here, as before the owner says yes, or this picture is, as after.
        if name.startswith("f-here-"):
            os.makedirs(os.path.join(folder, "p"), exist_ok=True)
            with open(os.path.join(SEEDS, "whole.png"), "rb") as f:
                data = f.read()
            for i in range(9):
                write_file(os.path.join(folder, "p", str(i)), data)
        page = os.path.join(folder, "paged.html")
    end, seconds, megabytes, words = run(page, name, stack, keep=BEFORE is not None)
    if BEFORE and name.split("-")[0] == "f":
        was = run(page, name + "-was", stack, BEFORE, True)
        a, b = os.path.join(WORK, name + ".png"), os.path.join(WORK, name + "-was.png")
        same = was[0] != "ok" or end != "ok" or open(a, "rb").read() == open(b, "rb").read()
        with LOCK:
            PAIRS.append((name, same, was[0], end, was[1], seconds))
        if not same:
            words = "not as before"
            end = "other picture"
    for q in (name + ".png", name + "-was.png"):
        if end != "other picture" and not (kind.startswith("mail/") and "-was" not in q) and os.path.exists(os.path.join(WORK, q)):
            os.unlink(os.path.join(WORK, q))
    with LOCK:
        ROWS.append((kind, name, end, seconds, megabytes, words))
    # What it did not manage is kept, so that it can be tried again.
    if end == "ok":
        subprocess.run(["rm", "-rf", folder], check=False)


def write_file(path, data):
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8", "surrogatepass"))


def text_job(name, text):
    def write(folder):
        with open(os.path.join(SEEDS, "whole.png"), "rb") as f:
            write_file(os.path.join(folder, "pic.png"), f.read())
        write_file(os.path.join(folder, "self.css"), "@import 'self.css';@import 'self.css?2';p{color:red}")
        write_file(os.path.join(folder, "self.svg"), "<svg xmlns='http://www.w3.org/2000/svg' width='50' height='50'><image href='self.svg' width='50' height='50'/></svg>")
        page = os.path.join(folder, "page.html")
        write_file(page, text)
        return page
    return write


def file_job(kind, data, end):
    def write(folder):
        write_file(os.path.join(folder, "it." + end), data)
        page = os.path.join(folder, "page.html")
        if kind == "font":
            write_file(page, "<!DOCTYPE html><style>@font-face{font-family:F;src:url(it.%s)}body{font:30px F;font-variant-ligatures:common-ligatures}i{font-size:200px}</style><p>Office AV fi \u00e6\u00f8\u00e5 \u0627\u0644 \u0915\u094d\u0937 123<i>gQ</i>" % end)
        else:
            write_file(page, "<!DOCTYPE html><img src=it.%s width=300><div style='height:300px;background:url(it.%s) 0 0/40px'></div>" % (end, end))
        return page
    return write


jobs = []
texts = hard()
for name, text in texts.items():
    jobs.append(("much/stack", "s-" + name, text_job(name, text), BIG))
    jobs.append(("much/filter", "f-" + name, text_job(name, text), BIG, True))
# Whole messages, as they are sent.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mails  # noqa: E402
SMALL = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pages.py")) as f:
    exec("SMALL = {" + f.read().split("SMALL = {", 1)[1].split("\n}", 1)[0] + "\n}")
for m in mails.MAILS:
    jobs.append(("mail/filter", "f-mail-" + m[0], text_job("", m[2]), BIG, True))
# The first three have to change with the new rule, or it was never tried. The last two may not.
IMG = "<table width=300 border=1><tr><td>%s<td>some words that stand beside it</table>"
SMALL["wait-most"] = IMG % "<img src='https://example.com/a.png' alt='A picture' width=600 height=300 style='max-width:100%;height:auto'>"
SMALL["wait-wide"] = IMG % "<img src='https://example.com/a.png' alt='A picture' height=100 style='width:100%'>"
SMALL["wait-cell"] = "<table><tr><td width=200>%s<td width=200>beside</table>" % "<img src='https://example.com/a.png' alt='A picture' width=564 height=282 style='max-width:100%'>"
SMALL["wait-plain"] = IMG % "<img src='https://example.com/a.png' alt='A picture' width=120 height=60>"
SMALL["wait-none"] = IMG % "no picture"
# Shadows as they are in mail, by themselves. The last one is the one that took too long.
BOX = "<div style='margin:30px;width:%s;height:%s;background:#fff;box-shadow:%s'>words</div>"
for i, q in enumerate([("300px", "80px", "0 1px 3px rgba(0,0,0,.2)"), ("300px", "80px", "0 4px 12px 2px #0006"), ("301.5px", "80.3px", "3px 3px 9px red"), ("90%", "3000px", "0 0 40px #336"), ("4000px", "60px", "0 0 200px 10px blue"),
                       ("20px", "20px", "0 0 60px red"), ("200px", "40px", "0 8px 16px -8px #000,0 0 0 1px #ddd"), ("200px", "40px", "inset 0 2px 8px #0008"), ("50000px", "50000px", "-20px -20px 30px green"), ("200px", "40px", "0 0 9px red;border-radius:9px")]):
    SMALL["shadow-%d" % i] = BOX % q
SMALL["shadow-far"] = "<div style='transform:scale(1e9);transform-origin:0 0'><p style='width:100px;height:50px;box-shadow:0 0 9px red'>x</div>"
for k, v in SMALL.items():
    jobs.append(("mail/filter", "f-small-" + k, text_job("", "<!DOCTYPE html>" + v), BIG, True))
for i in range(COUNT * 5):
    text = broken_text(random.Random(i), PAGE % "")
    jobs.append(("page/stack", "s-page-%d" % i, text_job("", text), BIG))
    jobs.append(("page/filter", "f-page-%d" % i, text_job("", text), BIG, True))
# Broken fonts, pictures made of lines, and whether whole pages still work.
for s in ("whole.ttf", "signs.ttf", "whole.svg"):
    with open(os.path.join(SEEDS, s), "rb") as f:
        data = f.read()
    end = s.rsplit(".", 1)[1]
    for i in range(COUNT * 3):
        rng = random.Random(s + str(i))
        jobs.append((end, "%s-%d" % (s.replace(".", "-"), i), file_job("picture" if end == "svg" else "font", broken_text(rng, data.decode()) if end == "svg" else broken_bytes(rng, data), end), BIG))
# How deep it can go with the room a program has by itself, and with more.
KINDS = {"div": ("<div>", ""), "span": ("<span>", ""), "table": ("<table><tr><td>", ""), "flex": ("<div class=f>", ".f{display:flex}"), "grid": ("<div class=f>", ".f{display:grid}"),
         "inline-block": ("<div class=f>", ".f{display:inline-block}"), "float": ("<div class=f>", ".f{float:left}"), "list": ("<ul><li>", ""),
         "column-flex": ("<div class=f>", ".f{display:flex;flex-direction:column}"), "columns": ("<div class=f>", ".f{columns:2}"), "opacity": ("<div class=f>", ".f{opacity:.99}")}
for name, (tag, css) in KINDS.items():
    for n in (4, 8, 25, 60, 100):
        for mb in (32, 64):
            jobs.append(("deep %s %d" % (name, mb), "d-%s-%d-%d" % (name, mb, n), text_job("", "<!DOCTYPE html><style>%s</style>%sx" % (css, tag * n)), mb << 20))

# Only what is drawn by both.
jobs = [j for j in jobs if j[1].startswith("f-")]
jobs += [(j[0] + "/here", "f-here-" + j[1][2:]) + j[2:] for j in jobs if j[0] != "much/filter"]
began = time.monotonic()
with ThreadPoolExecutor(os.cpu_count()) as pool:
    for done in [pool.submit(one, *j) for j in jobs]:
        done.result()

deep = {}
for r in ROWS:
    if r[1].startswith("d-"):
        deep.setdefault(r[0], []).append((int(r[1].rsplit("-", 1)[1]), r[2], r[3], r[4]))
for k in sorted(deep):
    v = sorted(deep[k])
    good = [x for x in v if x[1] == "ok"]
    print("%-22s goes to %4d (%.2f s, %3d MB), ends at %s" % (k + " MB", good[-1][0] if good else 0, good[-1][2] if good else 0, good[-1][3] if good else 0, next((x[0] for x in v if x[1] != "ok"), "-")))
# Where the slowest of them are.
for r in [r for r in sorted(ROWS, key=lambda r: r[0] != "ttf") if r[2] == "hung" and r[0] in ("ttf", "page/filter", "much/filter") and not r[1].startswith("s-") and not r[1].startswith("d-")][:12]:
    page = os.path.join(WORK, r[1], "paged.html" if r[1].startswith("f-") else "page.html")
    p = subprocess.Popen(["gdb", "-batch", "-ex", "run", "-ex", "bt 25", "--args", ENGINE, "shot", page, "-o", os.path.join(WORK, "x.png"), "--width", "700", "--height", "900"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, preexec_fn=lambda: limit(BIG))
    time.sleep(3)
    subprocess.run(["pkill", "-INT", "-x", "shot"], check=False)
    try:
        said = p.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        said = ""
    print("hung", r[1], " < ".join(re.findall(r"^#\d+\s+(?:0x[0-9a-f]+ in )?([^\s(]+)", said, re.M))[:900])
FILTERED = sorted(FILTERED) or [0]
print("the filter took %d us in the middle, %d at most, for %d pages" % (FILTERED[len(FILTERED) // 2], FILTERED[-1], len(FILTERED)))
ROWS = [r for r in ROWS if not r[1].startswith("d-")]
print("as before: %d of %d; other pictures: %s" % (sum(1 for p in PAIRS if p[1]), len(PAIRS), " ".join(p[0] for p in PAIRS if not p[1])[:900]))
print("done now and not before: %d; the other way: %s" % (sum(1 for p in PAIRS if p[2] != "ok" and p[3] == "ok"), " ".join(p[0] for p in PAIRS if p[2] == "ok" and p[3] not in ("ok", "other picture"))))
kinds = collections.OrderedDict()
for r in sorted(ROWS):
    kinds.setdefault(r[0], []).append(r)
print("%d files in %d s, at most %d s and %d MB for each" % (len(ROWS), time.monotonic() - began, SECONDS, MEMORY >> 20))
print("%-10s %7s %7s %7s %7s %9s %9s %9s %9s" % ("kind", "files", "ok", "crash", "hung", "middle s", "slowest s", "middle MB", "most MB"))
for k, v in kinds.items():
    ends = collections.Counter("ok" if r[2] == "ok" else "hung" if r[2] == "hung" else "crash" for r in v)
    t = sorted(r[3] for r in v)
    m = sorted(r[4] for r in v)
    print("%-10s %7d %7d %7d %7d %9.3f %9.2f %9.0f %9.0f" % (k, len(v), ends["ok"], ends["crash"], ends["hung"], t[len(t) // 2], t[-1], m[len(m) // 2], m[-1]))
with open(os.path.join(OUT, "all.json"), "w") as f:
    json.dump([r for r in ROWS if r[2] != "ok" or r[3] > 2 or r[4] > 300], f, indent=0)
subprocess.run("cd %s && find . -name '*.said' -delete; du -sh . | cut -f1" % WORK, shell=True, check=False)
