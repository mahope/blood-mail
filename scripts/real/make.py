#!/usr/bin/env python3
"""Makes the same invented letter with many programs, and says how many of its words are read. Only for a try on GitHub.
Usage: make.py MAIL FOLDER"""
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

MAIL, OUT = os.path.abspath(sys.argv[1]), pathlib.Path(sys.argv[2]).resolve()
HERE = pathlib.Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
os.chdir(OUT)
TITLE = "Invoice 20417 from Example Boats"
PARTS = [
    "Dear customer, thank you for the order. The official offer was final, and the fluffy sail flows efficiently over the affluent fjord.",
    "Kære kunde, på mandag får båden ny maling. Vi hæver beløbet på 1.250,75 kr. fra kontoen, når arbejdet er færdigt. Spørg gerne André, Zoë eller Jürgen.",
    "Payment is due within fourteen days. AVAILABLE Tomorrow, WAVE Type Yacht To Ty AV. Write to billing@example.com or read https://example.com/terms before you pay.",
    "“Quoted words” – with dashes — and an ellipsis… cost 45 € or 30 % less.",
]
ROWS = [("Item", "Quantity", "Price"), ("Mahogany hull", "1", "4200.00"), ("Mast, spruce", "2", "815.50"), ("Rigging wire", "120", "9.75"), ("Varnish", "6", "88.00")]
split = lambda s: [w for w in re.split(r"[^\w]+", s.casefold()) if w]
WANT = split(" ".join([TITLE] + PARTS + [c for r in ROWS for c in r]))
HTML = "<!doctype html><html><head><meta charset='utf-8'><style>body{font-family:FAMILY;font-size:11pt} td{padding:2pt 14pt}</style></head><body><h1>" + TITLE + "</h1>" + "".join(f"<p>{p}</p>" for p in PARTS) + "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in ROWS) + "</table></body></html>"
pathlib.Path("letter.html").write_text(HTML.replace("FAMILY", "'DejaVu Sans',sans-serif"), encoding="utf-8")
pathlib.Path("serif.html").write_text(HTML.replace("FAMILY", "'Liberation Serif',serif").replace("<body>", "<body style='text-align:justify;letter-spacing:.2px'>"), encoding="utf-8")
made = []


def run(*a, **k):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, timeout=300, **k)


def way(name):
    def go(f):
        try:
            f(name)
            made.append(name)
        except Exception as e:  # what cannot be made here is said, and not counted
            print(f"not made: {name}: {type(e).__name__} {str(e)[:200]}", flush=True)
        return f
    return go


@way("reader.docx")
def _(name):
    import docx
    d = docx.Document()
    d.add_heading(TITLE)
    for p in PARTS:
        a = d.add_paragraph()
        for i, w in enumerate(p.split(" ")):
            a.add_run(w + " ").bold = i % 5 == 0
    t = d.add_table(0, 3)
    for r in ROWS:
        for c, x in zip(t.add_row().cells, r):
            c.text = x
    d.save(name)


@way("openpyxl.xlsx")
def _(name):
    import openpyxl
    b = openpyxl.Workbook()
    b.active.append([TITLE])
    for p in PARTS:
        b.active.append([p])
    for r in ROWS:
        b.active.append(list(r))
    b.save(name)


@way("xlsxwriter.xlsx")
def _(name):
    import xlsxwriter
    b = xlsxwriter.Workbook(name)
    s = b.add_worksheet("Prices")
    for i, r in enumerate([[TITLE]] + [[p] for p in PARTS] + ROWS):
        s.write_row(i, 0, r)
    b.close()


@way("python.pptx")
def _(name):
    import pptx
    p = pptx.Presentation()
    s = p.slides.add_slide(p.slide_layouts[1])
    s.shapes.title.text = TITLE
    s.placeholders[1].text = "\n".join(PARTS)
    t = s.shapes.add_table(len(ROWS), 3, 0, 0, 5000000, 1000000).table
    for i, r in enumerate(ROWS):
        for j, c in enumerate(r):
            t.cell(i, j).text = c
    p.save(name)


def office(src, to, name):
    d = OUT / "office"
    d.mkdir(exist_ok=True)
    run("soffice", "--headless", "--convert-to", to, "--outdir", str(d), src)
    shutil.move(str(d / (pathlib.Path(src).stem + "." + to.split(":")[0])), name)


for src, to, name in [("reader.docx", "pdf", "libreoffice-writer.pdf"), ("openpyxl.xlsx", "pdf", "libreoffice-calc.pdf"), ("python.pptx", "pdf", "libreoffice-impress.pdf"), ("reader.docx", "odt", "libreoffice.odt"), ("openpyxl.xlsx", "ods", "libreoffice.ods"), ("python.pptx", "odp", "libreoffice.odp"),
                      ("libreoffice.odt", "docx", "libreoffice.docx"), ("libreoffice.ods", "xlsx", "libreoffice.xlsx"), ("libreoffice.odp", "pptx", "libreoffice.pptx")]:
    way(name)(lambda n, src=src, to=to: office(src, to, n))
for src in ["letter", "serif"]:
    way(f"chrome-{src}.pdf")(lambda n, src=src: run("google-chrome", "--headless", "--no-sandbox", "--disable-gpu", f"--print-to-pdf={OUT / n}", f"file://{OUT / src}.html"))
    way(f"wkhtmltopdf-{src}.pdf")(lambda n, src=src: run("wkhtmltopdf", "-q", f"{src}.html", n))
    way(f"weasyprint-{src}.pdf")(lambda n, src=src: run("weasyprint", f"{src}.html", n))

TEX = r"""\documentclass{article}%s\usepackage[utf8]{inputenc}\usepackage{textcomp}\begin{document}\section*{%s}%s
\begin{tabular}{lrr}%s\end{tabular}\end{document}"""


def tex(extra):
    fix = lambda s: s.replace("%", r"\%").replace("€", r"\texteuro{}").replace("å", r"\aa{}").replace("…", r"\ldots{}").replace("“", "``").replace("”", "''").replace("–", "--").replace("—", "---")
    return TEX % (extra, TITLE, "\n\n".join(fix(p) for p in PARTS), r"\\".join(" & ".join(fix(c) for c in r) for r in ROWS))


for n, extra in dict(old="", t1=r"\usepackage[T1]{fontenc}", times=r"\usepackage[T1]{fontenc}\usepackage{mathptmx}").items():
    def latex(name, n=n, extra=extra):
        pathlib.Path(f"tex-{n}.tex").write_text(tex(extra), encoding="utf-8")
        run("pdflatex", "-interaction=nonstopmode", f"tex-{n}.tex")
    way(f"tex-{n}.pdf")(latex)


@way("dvips.pdf")
def _(name):
    run("latex", "-interaction=nonstopmode", "tex-old.tex")
    run("dvips", "-q", "tex-old.dvi", "-o", "tex.ps")
    run("ps2pdf", "tex.ps", name)


for v in ["1.3", "1.7"]:
    way(f"ghostscript-{v}.pdf")(lambda n, v=v: run("gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", f"-dCompatibilityLevel={v}", f"-sOutputFile={n}", "libreoffice-writer.pdf"))
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def reportlab(name, font):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
    pdfmetrics.registerFont(TTFont("D", SANS))
    s = getSampleStyleSheet()["Normal"]
    s.fontName = font
    SimpleDocTemplate(name).build([Paragraph(p, s) for p in [TITLE] + PARTS] + [Table(ROWS)])


way("reportlab-own.pdf")(lambda n: reportlab(n, "Helvetica"))
way("reportlab-font.pdf")(lambda n: reportlab(n, "D"))


@way("fpdf2.pdf")
def _(name):
    import fpdf
    d = fpdf.FPDF()
    d.add_page()
    d.add_font("D", "", SANS)
    d.set_font("D", size=11)
    for p in [TITLE] + PARTS:
        d.multi_cell(0, 6, p, new_x="LMARGIN", new_y="NEXT")
    for r in ROWS:
        for c in r:
            d.cell(50, 6, c)
        d.ln()
    d.output(name)


@way("cairo.pdf")
def _(name):
    import cairo
    s = cairo.PDFSurface(name, 1000, 800)
    c = cairo.Context(s)
    c.select_font_face("Liberation Serif")
    c.set_font_size(11)
    y = 20
    for p in [TITLE] + PARTS:
        c.move_to(20, y)
        c.show_text(p)
        y += 16
    for r in ROWS:
        for i, x in enumerate(r):
            c.move_to(20 + i * 150, y)
            c.show_text(x)
        y += 16
    s.finish()


@way("matplotlib.pdf")
def _(name):
    import matplotlib
    matplotlib.use("pdf")
    import matplotlib.pyplot as plt
    f = plt.figure(figsize=(14, 6))
    y = 0.95
    for p in [TITLE] + PARTS + ["    ".join(r) for r in ROWS]:
        f.text(0.02, y, p.replace("$", ""))
        y -= 0.08
    f.savefig(name)


for n in ["pdfkit", "pdfkit-font", "jspdf", "pdfmake", "pdf-lib"]:
    way(f"js-{n}.pdf")(lambda name, n=n: run("node", str(HERE / "make.cjs"), n, name, env={**os.environ, "NODE_PATH": os.environ.get("REAL_NODE", "")}))
for n in ["dompdf", "tcpdf", "tcpdf-own", "mpdf", "fpdf"]:
    way(f"php-{n}.pdf")(lambda name, n=n: run("php", str(HERE / "make.php"), n, name))
import json
for src in ["chrome-letter", "libreoffice-writer", "tex-old"]:
    way(f"qpdf-packed-{src}.pdf")(lambda n, src=src: run("qpdf", "--object-streams=generate", "--linearize", f"{src}.pdf", n))
way("qpdf-plain.pdf")(lambda n: run("qpdf", "--qdf", "--object-streams=disable", "chrome-letter.pdf", n))
LOCKED = []


@way("locked.pdf")
def _(name):
    run("qpdf", "--encrypt", "a", "b", "256", "--", "chrome-letter.pdf", name)


@way("locked-owner.pdf")
def _(name):
    run("qpdf", "--encrypt", "", "b", "128", "--", "chrome-letter.pdf", name)


@way("scanned.pdf")
def _(name):
    run("gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfimage24", "-r100", f"-sOutputFile={name}", "chrome-letter.pdf")


sys.argv = ["", MAIL]
sys.path.insert(0, str(HERE.parent))
src = (HERE.parent / "files-test.py").read_text(encoding="utf-8")
space = {"__name__": "real", "__file__": str(HERE.parent / "files-test.py")}
exec(compile(src.split("\nif len(sys.argv) > 2:")[0], "files-test.py", "exec"), space)
r = space["Reader"]()
total, right, whole = 0, 0, 0
for name in made:
    if not (OUT / name).exists():
        print(f"not made: {name}")
        continue
    how, text, took, most = r.read(space["SORTS"][space["ENDINGS"][name.rsplit(".", 1)[1]]], (OUT / name).read_bytes())
    if how == "ended":
        r = space["Reader"]()
    pathlib.Path(name + ".txt").write_text(text, encoding="utf-8")
    left = split(text)
    lost = []
    for w in WANT:
        if w in left:
            left.remove(w)
        else:
            lost.append(w)
    part = 100 * (len(WANT) - len(lost)) / len(WANT)
    if not name.startswith(("locked", "scanned")):
        total += 1
        right += part
        whole += part >= 98
    print(f"{part:6.1f} %  {how:14} {took * 1000:5.0f} ms {most >> 20:4} MiB  {name:32} {' '.join(lost)[:150]}", flush=True)
print(f"{total} kinds of files, {right / max(total, 1):.1f} % of the words, {whole} with at least 98 %")
