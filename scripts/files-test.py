#!/usr/bin/env python3
"""Asks the process that reads attached files for ordinary files, for files that are made to stop it, and for more memory than it may have.

Usage: scripts/files-test.py PATH-TO-MAIL [FILE...]. It takes some seconds, makes all its files itself and leaves nothing behind.
With files after the program it only says what is read of them: how it went, how long the text is, the time and the most memory.
"""
import io
import os
import pathlib
import re
import struct
import subprocess
import sys
import threading
import time
import zipfile
import zlib

MAIL = os.path.abspath(sys.argv[1])
ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = re.search(r'const VERSION: str = "([^"]+)"', (ROOT / "program/program.blood").read_text(encoding="utf-8")).group(1)
SORTS = ["text", "calendar", "page", "word", "sheet", "slides", "open", "pdf"]
WHYS = ["locked", "damaged", "wordless", "too large"]
ENDINGS = dict(txt=0, csv=0, md=0, ics=1, html=2, docx=3, xlsx=4, pptx=5, odt=6, ods=6, odp=6, pdf=7)


def most_used(p):
    """How much memory the process has had at most, or nothing when it has gone."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak_set", "set", "a", "b", "c", "d", "file", "peak_file")]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        ask = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        ask.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        return c.peak_file if ask(int(p._handle), ctypes.byref(c), c.cb) else None
    try:
        return int(re.search(r"VmHWM:\s+(\d+) kB", pathlib.Path(f"/proc/{p.pid}/status").read_text()).group(1)) * 1024
    except (OSError, AttributeError):
        return None


class Reader:
    """One process, for as many files as it reads."""

    def __init__(self):
        self.p = subprocess.Popen([MAIL, "--read-files"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        n = struct.unpack("<Q", self.p.stdout.read(8))[0]
        assert self.p.stdout.read(n).decode() == VERSION

    def read(self, sort, data):
        """What it is, the text, how long it took, and the most memory there was."""
        ask = struct.pack("<Q", 1 + len(data)) + bytes((SORTS.index(sort),)) + data
        began, late = time.monotonic(), []
        stop = threading.Timer(60, lambda: (late.append(1), self.p.kill()))
        stop.start()
        try:
            self.p.stdin.write(ask)
            self.p.stdin.flush()
            head = self.p.stdout.read(8)
            back = self.p.stdout.read(struct.unpack("<Q", head)[0]) if len(head) == 8 else b""
        except OSError:
            back = b""
        stop.cancel()
        took, most = time.monotonic() - began, most_used(self.p) or 0
        if not back:
            return ("hung" if late else "ended"), "", took, most
        if back[0] == 1:
            return "read" + (", cut" if back[1] else "") + (", gaps" if back[2] else ""), back[3:].decode("utf-8"), took, most
        return (WHYS[back[1]] if back[0] == 2 else "wrong"), "", took, most

    def close(self):
        self.p.stdin.close()
        try:
            return self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            return None


def packed(parts):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts:
            z.writestr(name, text)
    return b.getvalue()


def same_part(body, times):
    """An archive where many names are the same bytes, that are packed already."""
    out = struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, 8, 0, 0, 0, len(body), 0, 1, 0) + b"x" + body
    names = [b"word/document%d.xml" % n for n in range(times)]
    rows = b"".join(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 0, 8, 0, 0, 0, len(body), 0, len(n), 0, 0, 0, 0, 0, 0) + n for n in names)
    return out + rows + struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, times, times, len(rows), len(out), 0)


def pdf(page, more=b"", tree=b"2 0 obj << /Kids [3 0 R] /Resources << /Font << /F1 4 0 R >> /XObject << /X 8 0 R >> >> >> endobj "):
    small = zlib.compress(page, 9)
    return (b"%PDF-1.5\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj " + tree + b"3 0 obj << /Type /Page /Contents 5 0 R >> endobj "
            b"4 0 obj << /Subtype /Type1 /BaseFont /Helvetica >> endobj 5 0 obj << /Filter /FlateDecode /Length %d >> stream\n" % len(small) + small + b"\nendstream endobj " + more + b"trailer << /Root 1 0 R >>")


def check(ok, what):
    if not ok:
        raise SystemExit(f"FAIL: {what}")
    print(f"ok    {what}", flush=True)


def ordinary():
    r = Reader()
    for sort, data in [
        ("text", "Hull and mast, båd".encode()), ("text", "Hull and mast, båd".encode("utf-16")), ("text", "Hull and mast, båd".encode("cp1252")),
        ("page", "<p>Hull and mast, b&aring;d</p>".encode()),
        ("word", packed([("word/document.xml", "<w:document><w:p><w:t>Hull and mast, båd</w:t></w:p></w:document>")])),
        ("sheet", packed([("xl/sharedStrings.xml", "<sst><si><t>Hull and mast, båd</t></si></sst>")])),
        ("slides", packed([("ppt/slides/slide1.xml", "<a:p><a:t>Hull and mast, båd</a:t></a:p>")])),
        ("open", packed([("content.xml", "<text:p>Hull and mast, båd</text:p>")])),
        ("pdf", pdf(b"BT /F1 9 Tf (Hull and mast, b\\303\\245d) Tj ET").replace(b"/BaseFont", b"/Encoding /WinAnsiEncoding /BaseFont")),
    ]:
        how, text, took, most = r.read(sort, data)
        check(how == "read" and "Hull and mast, b" in text, f"{sort} is read in {took * 1000:.0f} ms, {most >> 20} MiB")
    for f in sorted((ROOT / "extract/fixtures/locked").glob("*.pdf")):
        how, text, took, most = r.read("pdf", f.read_bytes())
        check(how == "locked" if f.name.startswith("needs") else "Locked against changes" in text, f"{f.name}: {how} in {took * 1000:.0f} ms, {most >> 20} MiB")
    check(r.close() == 0, "the process ends when nobody asks any more")


def hostile():
    space = zlib.compress(b" " * 200_000_000, 9)
    form = b"8 0 obj << /Subtype /Form >> stream\n" + b"/X Do " * 1000 + b"\nendstream endobj "
    much = 60_000_000
    # A block of the third kind does not exist, so all of this is unpacked for nothing.
    begun = zlib.compressobj(9, wbits=-15)
    broken = begun.compress(b" " * 60_000_000) + begun.flush(zlib.Z_SYNC_FLUSH) + b"\xff" * 9
    again = b"3 0 obj << /Type /Page /Contents [" + b"5 0 R " * 100_000 + b"] >> endobj 5 0 obj << /Filter [%s] >> stream\n%s\nendstream endobj "
    files = ROOT / "extract/fixtures/locked"

    def locked(name, body, times):
        """A locked file whose page is these bytes, many times. No list says where the objects are, so the others can stay."""
        b = (files / name).read_bytes()
        n = re.search(rb"/Contents (\d+) 0 R", b).group(1)
        b = b.replace(b"/Contents " + n + b" 0 R", b"/Contents [" + (n + b" 0 R ") * times + b"]")
        at = b.index(b"trailer")
        return b[:at] + n + b" 0 obj << /Length %d >> stream\n" % len(body) + body + b"\nendstream endobj " + b[at:]

    head = b"%PDF-1.7 1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj "
    # Each of 60 fields says that it stands in the next object, which has 60 fields.
    folds = head + b"".join(b"%d 0 obj << /Filter /Standard " % n + b"".join(b"/F%d %d 0 R " % (k, n + 1) for k in range(60)) + b"/CF %d 0 R >> endobj " % (n + 1) for n in range(10, 15)) + b"trailer << /Root 1 0 R /Encrypt 10 0 R >>"
    lists = b"[" + b"[1]" * 90_000 + b"]"

    def stream(n, more, body):
        small = zlib.compress(body, 9)
        return b"%d 0 obj << /Filter /FlateDecode /Length %d %s >> stream\n" % (n, len(small), more) + small + b"\nendstream endobj "

    def letters(table, page):
        return pdf(page, b"4 0 obj << /Subtype /Type0 /Encoding /Identity-H /ToUnicode 6 0 R >> endobj " + stream(6, b"", table))

    names = b"8 0 obj << /Subtype /Form /Resources 9 0 R >> stream\n/X Do\nendstream endobj 9 0 obj << /XObject << /X 8 0 R " + b"".join(b"/N%d 8 0 R" % n for n in range(190_000)) + b">> >> endobj "
    objects = b"".join(b"%d 0 " % n for n in range(100, 1_000_000))
    spans = b"".join(b"1 beginbfchar <%04X> <%s> endbfchar " % (n % 65536, b"0061" * 32) for n in range(300_000))

    def long_names():
        rows = b"".join(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 0, 0, 0, 0, 0, 0, 0, 60_000, 0, 0, 0, 0, 0, 0) + b"\xff" * 60_000 for _ in range(1000))
        return rows + struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, 1000, 1000, len(rows), 0, 0)

    # Names of 200 bytes that are no letters, in things that are read again and again and kept.
    long_name = b"/" + b"\xff" * 200
    kept = (b"3 0 obj << /Type /Page /Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> /Differences [" + long_name * 95_000 + b"] /Z [" + long_name * 95_000 + b"] >> endobj "
            b"4 0 obj << /Subtype /Type1 /FontDescriptor 3 0 R /Encoding 3 0 R >> endobj ")
    rows = b"\2" + b" " * 60
    # What each of these must say, and not only that it ends.
    must = {"a million objects packed together": "read, cut", "a lock behind 600,000 objects": "locked"}

    for name, sort, data in [
        ("a lock behind 600,000 objects", "pdf", pdf(b"", b"1 0 obj 1 endobj " * 600_000) + b" trailer << /Root 1 0 R /Encrypt 9 0 R >>"),
        ("pages and fonts with long names", "pdf", pdf(b"BT /F1 9 Tf (a) Tj ET", kept)),
        ("rows in rows in 60 MB", "pdf", pdf(b"", stream(5, b"/DecodeParms << /Predictor 12 /Columns 60 >>", rows * 1_000_000))),
        ("a sheet whose name is 60 MB", "sheet", packed([("xl/workbook.xml", b'<sheet name="' + b"\xff" * 60_000_000 + b'"/>')])),
        ("a lock whose fields all lead to more fields", "pdf", folds),
        ("a locked file with a name of 60 MB", "pdf", head + b"9 0 obj << /Filter /Standard /V 2 /R 3 /O 7 0 R /U 7 0 R /P 1 >> endobj 7 0 obj (" + b"x" * 60_000_000 + b") endobj trailer << /Root 1 0 R /Encrypt 9 0 R /ID [7 0 R 7 0 R] >>"),
        ("large lists before a drawing that draws itself", "pdf", pdf(b"/X Do", stream(8, b"/Subtype /Form", lists * 5 + b" /X Do"))),
        ("a table of letters with lists and no words", "pdf", letters(lists * 200, b"BT /F1 9 Tf <0041> Tj ET")),
        ("a table of letters where each is a long text", "pdf", letters(spans, b"BT /F1 9 Tf <0041> Tj ET")),
        ("190,000 names for a drawing that draws itself", "pdf", pdf(b"/X Do", names)),
        ("a million objects packed together", "pdf", pdf(b"", stream(9, b"/Type /ObjStm /N 1000000 /First %d" % len(objects), objects))),
        ("60 MB of numbers that are no letters", "pdf", letters(b"1 beginbfrange <0000> <FFFF> <E000> endbfrange", b"BT /F1 9 Tf " + (b"(" + b"AB" * 30_000 + b") Tj ") * 1000 + b"ET")),
        ("an archive with 1000 names of 60 KB", "word", long_names()),
        ("60 MB that are no letters in one piece", "word", packed([("word/document.xml", b"<w:t>" + b"\xff" * 60_000_000 + b"</w:t>")])),
        ("a locked page of 50 MB, 1000 times (RC4)", "pdf", locked("rc4-128.pdf", b"x" * 50_000_000, 1000)),
        ("a locked page of 50 MB, 1000 times (AES)", "pdf", locked("aes-128.pdf", b"x" * 50_000_000, 1000)),
        ("an empty locked page, 100,000 times", "pdf", locked("aes-256-r5.pdf", b"x" * 32, 100_000)),
        ("a page of 200 MB in 200 KB", "pdf", pdf(b"", b"5 0 obj << /Filter /FlateDecode >> stream\n" + space + b"\nendstream endobj ")),
        ("a broken page, 100,000 times", "pdf", pdf(b"", again % (b"/FlateDecode", b"\x78\x9c" + broken))),
        ("a page that is nothing in the end, 100,000 times", "pdf", pdf(b"", again % (b"/FlateDecode /ASCIIHexDecode", space))),
        ("one broken part with 5000 names", "word", same_part(broken, 5000)),
        ("one empty part of 40 MB with 5000 names", "word", same_part(b"\0\0\0\xff\xff" * 8_000_000 + b"\1\0\0\xff\xff", 5000)),
        ("a drawing that draws itself", "pdf", pdf(b"/X Do " * 1000, form)),
        ("a page that never stops moving", "pdf", pdf(b"BT /F1 9 Tf " + b"[1 2 3] TJ " * 5_000_000)),
        ("numbers and nothing else", "pdf", pdf(b"1 " * 30_000_000)),
        ("a list with millions of numbers", "pdf", pdf(b"[" + b"1 " * 30_000_000)),
        ("lists in lists", "pdf", pdf(b"[" * 30_000_000)),
        ("millions of objects", "pdf", b"%PDF-1.4 " + b"".join(b"%d 0 obj[]" % n for n in range(1, 3_000_000))),
        ("objects that never end", "pdf", b"1 0 obj (" * (much // 9)),
        ("bytes that never end", "pdf", b"1 0 obj<<>>stream " * (much // 18)),
        ("names of glyphs, millions of times", "pdf", pdf(b"BT /F1 9 Tf (a) Tj " * 1_000_000)),
        ("60 MB of nothing", "pdf", b"%PDF-1.4 " + bytes(much)),
        ("a document of 200 MB in 200 KB", "word", packed([("word/document.xml", "<w:p/>" * 35_000_000)])),
        ("a document with one long tag", "word", packed([("word/document.xml", "<" * 60_000_000)])),
        ("a document of nothing but signs", "word", packed([("word/document.xml", "<w:t>" + "&" * 60_000_000)])),
        ("5000 large sheets", "sheet", packed([(f"xl/worksheets/sheet{n}.xml", "<c><v></v></c>" * 5000) for n in range(5000)])),
        ("a web page that opens millions of things", "page", b"<div><b>" * (much // 8)),
        ("60 MB of text", "text", "å€".encode() * (much // 5)),
    ]:
        r = Reader()
        how, text, took, most = r.read(sort, data)
        check(how == must.get(name, how), f"{name}: {how}")
        # Its own limits end it, long before the system does.
        check(how not in ("hung", "ended") and took < 15 and most <= 300_000_000, f"{name}: {how}, {took:.1f} s, {most >> 20} MiB")
        r.close()


if len(sys.argv) > 2:
    r = Reader()
    for f in sys.argv[2:]:
        how, text, took, most = r.read(SORTS[ENDINGS[f.rsplit(".", 1)[1].lower()]], pathlib.Path(f).read_bytes())
        print(f"{how:18} {len(text):8} {took * 1000:7.0f} ms {most >> 20:5} MiB  {f}")
        if how == "ended":
            r = Reader()
else:
    ordinary()
    hostile()
    print("all of it is as it should be")
