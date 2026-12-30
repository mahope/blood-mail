#!/usr/bin/env python3
"""Searches with the real program. When it makes the second index, a daemon does so by itself, and reads files in a process of their own. When it does
not, nothing of an index is left anywhere, and no answer promises one.

Usage: scripts/search-test.py PATH-TO-MAIL [PATH-TO-AN-EARLIER-MAIL [PATH-TO-ONE-WITH-THE-INDEX]]. It takes some seconds, uses invented mail, and leaves nothing behind.
With an earlier program, of version 0.1.8, the same store is used by that, by this one and by that again, and both have to find the same.
With the third, built with `READS_ALL` as `true`, mail comes and goes without the index, and then all that is there is found with it.
"""
import io
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from email.message import EmailMessage

MAIL = os.path.abspath(sys.argv[1])
EARLIER = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
LATER = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
SERVE = pathlib.Path(__file__).resolve().parent.parent / "daemon/serve.blood"
READS_ALL = re.search(r"const READS_ALL: bool = (\w+)", SERVE.read_text(encoding="utf-8")).group(1) == "true"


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


WORDS = ["halyard", "sail halyard", '"the halyard"', "word", "wor", "see the file", '"see the"', "from:bo", "from:ida", "subject:message", "file:plan", "file:pdf", "file:letter.docx", "file:soeren", "file:s\u00f8ren", "s\u00f8ren", "soren", "soeren",
         "S\u00d8REN boat", "has:attachment", "see -has:attachment", "boat or see", "boat -see", "is:unread", "kind:document", "larger:100kb", "a", "me", "mesage", "invoice", "in:archive boat", "boat -in:bin"]


def without():
    """The program as it is while it makes no index."""
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t")
        store = f"{home}/mail.db"

        def mail(program, *a):
            return subprocess.run([program, "--store", store, *a], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60).stdout

        def answers(program):
            out = {}
            for text in WORDS:
                got = json.loads(mail(program, "search", "--limit", "50", "--threads", "--json", text))
                one = json.loads(mail(program, "search", "--limit", "50", "--json", text))
                files = json.loads(mail(program, "files", "--json", text))
                out[text] = [got["total"], [(x["thread"], x["message"], x["from_message"].get("found")) for x in got["threads"]], one.get("total"), [x["message"] for x in one["messages"]], [(x["message"], x["number"]) for x in files["files"]]]
                for x in (got, one, files):
                    if program == MAIL and set(x.get("missing", {})) & {"not_read_to_the_end", "files_not_readable", "long_texts_and_files_left_out"}:
                        check(False, f"nothing is said about an index for {text}")
            return out

        def no_index(when):
            left = [n for _, _, names in os.walk(home) for n in names if ".search" in n]
            check(not left, f"there is no file of an index {when}")

        def daemon(program, seconds):
            """What it finds through a daemon that has had time to begin with an index."""
            d = subprocess.Popen([program, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                d.stdout.readline()
                time.sleep(seconds)
                found = answers(program)
                children = pathlib.Path(f"/proc/{d.pid}/task/{d.pid}/children")
                check(not children.exists() or not children.read_text().split(), "the daemon has started no process")
            finally:
                d.send_signal(signal.SIGTERM)
                check(d.wait(20) == 0, "the daemon ends when it is asked to")
            return found

        list_of = [(name, data) for name, data, _ in FILES] + [(None, None), ("s\u00f8ren.txt", b"nothing"), (None, None)]
        # More than a page of long ones, each with a word near the end of what is looked through, in text and in HTML with many marks.
        long = 8
        for n, (name, data) in enumerate(list_of):
            m = EmailMessage()
            m["From"], m["To"], m["Subject"], m["Message-ID"] = "Bo <bo@example.test>", "ida@example.com", f"Message {n}", f"<{n}@example.test>"
            m["Date"] = f"Tue, 1 Dec 2026 10:00:0{n} +0100"
            m.set_content("See the file" if name else "word " * 70_000 + "\nbowsprit\n" if n < 5 else "S\u00f8ren has a boat\n")
            if name:
                m.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
            with open(f"{home}/{n}.eml", "wb") as f:
                f.write(bytes(m))
        for n in range(long):
            m = EmailMessage()
            m["From"], m["To"], m["Subject"], m["Message-ID"] = "Ida <ida@example.test>", "ida@example.com", f"Long {n}", f"<long{n}@example.test>"
            m["Date"] = f"Tue, 1 Dec 2026 11:00:0{n} +0100"
            if n % 2:
                m.set_content("<p class='a-long-name-for-a-small-word'>sail</p>\n" * 6000 + "<p>the halyard, Soeren and S\u00f8ren</p>\n", subtype="html")
            else:
                m.set_content("sail " * 50_000 + "\nthe halyard, S\u00f8ren and Soeren\n")
            with open(f"{home}/{len(list_of) + n}.eml", "wb") as f:
                f.write(bytes(m))
        first = EARLIER or MAIL
        check(f"added {len(list_of) + long}" in mail(first, "import", *[f"{home}/{n}.eml" for n in range(len(list_of) + long)], "--address", "ida@example.com"), "mail is imported")
        before = daemon(first, 0.5)
        no_index("before")
        now = daemon(MAIL, 5)
        no_index("after a daemon has run")
        alone = answers(MAIL)
        no_index("after a search without a daemon")
        check(before == now == alone, "the same is found, in the same order and with the same words around it, " + ("as by the earlier program" if EARLIER else "with a daemon and without one"))
        check([bool(x[2]) and x[2]["word"] for x in now["halyard"][1]] == ["halyard"] * long, "each of a page of long messages says why it was found")
        check(all(now[w][0] for w in ("word", "s\u00f8ren", "file:plan")), "what the store has is found")
        for word in ["bowsprit"] + [w for _, _, w in FILES]:
            check(not json.loads(mail(MAIL, "search", word, "--json"))["messages"], f"{word}, in a file or at the end of a long text, is not found")
        if EARLIER:
            check(daemon(EARLIER, 0.5) == before, "the earlier program goes on with the same store")
            no_index("after the way back")
            # A command of this version can meet a daemon that was started before it was installed.
            d = subprocess.Popen([EARLIER, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                d.stdout.readline()
                check(answers(MAIL) == before, "it finds the same through a daemon of the earlier version, also when something is missing")
            finally:
                d.send_signal(signal.SIGTERM)
                check(d.wait(20) == 0, "the daemon ends when it is asked to")
        if LATER:
            switched_on(mail, home, store, env, no_index)


def switched_on(mail, home, store, env, no_index):
    """Mail comes and goes without the index, and then it is switched on."""
    def letter(n, word):
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Message-ID"] = "Bo <bo@example.test>", "ida@example.com", f"More {n}", f"<more{n}@example.test>"
        m.set_content("word " * 70_000 + f"\n{word}\n")
        with open(f"{home}/more{n}.eml", "wb") as f:
            f.write(bytes(m))
        return f"{home}/more{n}.eml"

    mail(MAIL, "import", letter(1, "davit"), "--account", "away", "--address", "away@example.com")
    away = [a["account"] for a in json.loads(mail(MAIL, "accounts", "--json"))["accounts"] if a["address"] == "away@example.com"]
    check(len(away) == 1, "there is another account")
    mail(MAIL, "account", "remove", str(away[0]))
    check("added 1" in mail(MAIL, "import", letter(2, "capstan"), "--address", "ida@example.com"), "mail comes after an account has gone")
    no_index("before it is switched on")
    d = subprocess.Popen([LATER, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        d.stdout.readline()
        end = time.monotonic() + 60
        while time.monotonic() < end:
            left = json.loads(mail(LATER, "search", "word", "--json")).get("missing", {})
            if not left.get("not_read_to_the_end") and not left.get("long_texts_and_files_left_out"):
                break
            time.sleep(0.2)
        check(os.path.exists(f"{store}.search"), "switched on, it makes the index")
        for word, n in [(w, 1) for _, _, w in FILES] + [("bowsprit", 1), ("capstan", 1), ("davit", 0)]:
            check(json.loads(mail(LATER, "search", word, "--json"))["total"] == n, f"{word} is found {n} times with it")
    finally:
        d.send_signal(signal.SIGTERM)
        check(d.wait(20) == 0, "the daemon ends when it is asked to")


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


main() if READS_ALL else without()
