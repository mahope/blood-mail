#!/usr/bin/env python3
"""Searches with the real program: a daemon that makes the second index by itself, and mail with files that it reads in a process of their own.

Usage: scripts/search-test.py PATH-TO-MAIL. It takes some seconds, uses invented mail, and leaves nothing behind.
"""
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from email.message import EmailMessage

MAIL = os.path.abspath(sys.argv[1])


def check(ok, what):
    if not ok:
        raise SystemExit(f"FAIL: {what}")
    print(f"ok    {what}", flush=True)


def packed(**parts):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name.replace("__", "/").replace("_", "."), text)
    return b.getvalue()


def pdf(words):
    page = f"BT /F1 12 Tf 72 720 Td ({words}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(page), page), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out, at = b"%PDF-1.4\n", []
    for n, o in enumerate(objects):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n + 1, o)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(at) + 1) + b"".join(b"%010d 00000 n \n" % x for x in at)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(at) + 1, start)


FILES = [
    ("plan.pdf", pdf("The lighthouse is painted in May"), "lighthouse"),
    ("letter.docx", packed(word__document_xml='<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>R\u00f8dsp\u00e6tte for all of us</w:t></w:r></w:p></w:body></w:document>'), "roedspaette"),
    ("prices.xlsx", packed(xl__sharedStrings_xml='<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Anchor chain</t></si></sst>', xl__workbook_xml='<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="One" sheetId="1" r:id="r1"/></sheets></workbook>', xl__worksheets__sheet1_xml='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>'), "anchor"),
    ("notes.txt", "The keel is oak\n".encode(), "keel"),
]


def main():
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t")
        store = f"{home}/mail.db"

        def mail(*a):
            r = subprocess.run([MAIL, "--store", store, *a], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
            return r.stdout

        for n, (name, data, _) in enumerate(FILES + [("broken.pdf", b"%PDF-1.4\nnothing more", ""), (None, None, "")]):
            m = EmailMessage()
            m["From"], m["To"], m["Subject"], m["Message-ID"] = "Bo <bo@example.test>", "ida@example.com", f"Message {n}", f"<{n}@example.test>"
            m.set_content("See the file" if name else "word " * 70_000 + "\nbowsprit\n")
            if name:
                m.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
            with open(f"{home}/{n}.eml", "wb") as f:
                f.write(bytes(m))
        check("added 6" in mail("import", *[f"{home}/{n}.eml" for n in range(6)], "--address", "ida@example.com"), "mail is imported")
        alone = json.loads(mail("search", "bowsprit", "--threads", "--json"))
        check(not alone["threads"] and alone["missing"]["long_texts_and_files_left_out"], "without a daemon it says what it did not look through")
        d = subprocess.Popen([MAIL, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            began, honest, said = time.monotonic(), True, {}
            while time.monotonic() - began < 60:
                got = mail("search", "bowsprit", "--threads", "--json")
                said = json.loads(got) if got.startswith("{") else {}
                missing = said.get("missing", {})
                left = missing.get("not_read_to_the_end", 0) or missing.get("long_texts_and_files_left_out")
                if said and not said["threads"] and not left:
                    honest = False
                if said and said["threads"] and not left:
                    break
                time.sleep(0.2)
            check(honest, "it never says that there is nothing before all is read")
            check(said and len(said["threads"]) == 1, f"the end of a long message is found, after {time.monotonic() - began:.1f} s")
            check(said["missing"]["files_not_readable"] == 1, "the file that is broken is counted")
            for n, (name, _, word) in enumerate(FILES):
                got = json.loads(mail("search", word, "--threads", "--json"))
                check([t["from_message"]["subject"] for t in got["threads"]] == [f"Message {n}"], f"{word} is found in {name}")
            check("in the file" in mail("search", "lighthouse", "--threads"), "it says that the word is in the file")
        finally:
            d.send_signal(signal.SIGTERM)
            check(d.wait(20) == 0, "the daemon ends when it is asked to")
        for end in ("", "-wal", "-shm"):
            if os.path.exists(f"{store}.search{end}"):
                check(os.stat(f"{store}.search{end}").st_mode & 0o77 == 0, f"mail.db.search{end} is closed to others")


main()
