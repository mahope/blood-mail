"""Writes the invented mail that drive.py uses: mails.py FOLDER"""
import os
import struct
import sys
import zlib
from email.message import EmailMessage

out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def png(w, h):
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    dots = b"".join(b"\0" + bytes(v for x in range(w) for v in (x % 256, y * 2 % 256, 140)) for y in range(h))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(dots)) + part(b"IEND", b"")


def mail(n, subject, text, html=None, files=(), picture=False):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "Clara Holm <clara@example.com>", "me@example.org", subject
    m["Date"], m["Message-ID"] = f"Tue, {29 - n} Dec 2026 10:00:00 +0100", f"<try{n}@example.com>"
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
        if picture:
            m.get_payload()[1].add_related(png(240, 120), "image", "png", cid="<boat>")
    for name, kind, data in files:
        a, b = kind.split("/")
        m.add_attachment(data, maintype=a, subtype=b, filename=name)
    open(f"{out}/{n}.eml", "wb").write(m.as_bytes())


mail(1, "The boat", """Hello,

the boat is ready and the sails are on it, so we can go on Sunday if the wind is not too hard for the small one, and otherwise the week after. Bring warm clothes: it is cold on the water in the morning.

- bread and cheese
- the map
- two coats

See https://example.com/a/long/way/to/the/harbour/and/back/again/with/the/small/boat for the way.

Clara
""")
mail(2, "Prices for spring", "Prices", """<body><h2>Prices for <i>spring</i></h2><p>Hello, here are the <b>new prices</b>, and <a href="https://example.com/spring">all about them</a>.</p>
<table border="1" cellpadding="6"><tr><td>Boat</td><td>1200</td></tr><tr><td>Sail &amp; mast</td><td>340</td></tr></table>
<p><img src="cid:boat" width="240" height="120" alt="The boat"></p><p>Regards, Clara</p></body>""", picture=True)
mail(3, "Three files", "Here are the files.\n", files=[
    ("plan.pdf", "application/pdf", b"%PDF-1.4 invented"), ("sums.txt", "text/plain", b"1 2 3"), ("bill.pdf.exe", "application/octet-stream", b"not a program")])
mail(4, "A long one", "\n\n".join(f"Part {n} of a long message, which goes on below what can be seen." for n in range(1, 61)) + "\n")
