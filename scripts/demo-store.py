#!/usr/bin/env python3
"""Makes a store with invented mail for the Android demo.

Usage: scripts/demo-store.py PATH-TO-MAIL OUT. Everybody in it is invented, and every address is at a domain that is kept for examples.
The dates are counted back from now, so the demo looks as it should on the day it is built.
"""
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import zlib
from email.message import EmailMessage
from email.utils import format_datetime
from datetime import datetime, timedelta, timezone

HOME = ("Home", "ida@example.com")
SHOP = ("Boat shop", "ida@boats.example.org")
WELCOME = """**Everything here is invented.** The people, the addresses and the mail are made for this demo.

- This app **cannot use the network**. It has not asked Android for it, so nothing can be fetched and nothing can be sent.
- You can read, search, mark, archive, undo and write drafts. When you press Send, it says that it cannot, and the draft stays.
- Do not add your own account. It could not be reached from here.
- It is an app of its own, with its own mail. Remove it like any other app, and everything in it is gone.

Try the search with "hull", open the thread about the boat hall, and answer it from either address."""

# Hours ago, account, from, subject, text, and what else there is about it. A thread is messages with the same `t`.
MAIL = [
    (0.2, HOME, "Blood Mail <demo@example.com>", "Start here: what this demo is", WELCOME, dict(new=True)),
    (1.5, HOME, "Bo Lindahl <bo@example.org>", "Re: Drawings for the boat hall", "Hi Ida\n\nThe new drawing is attached. The door is 40 cm wider now, so the big hull gets through.\n\nCan you say yes or no before Thursday? Then I order the steel.\n\nBo", dict(t="hall", new=True, file=("boat-hall.png", "png"))),
    (26, HOME, "Clara Holm <clara@example.org>", "Re: Drawings for the boat hall", "I looked at it with Bo. The light from the north is good, but the door is too narrow.\n\nClara", dict(t="hall")),
    (50, HOME, "Bo Lindahl <bo@example.org>", "Drawings for the boat hall", "Hi both\n\nHere is the first drawing. What do you think of the door?\n\nBo", dict(t="hall")),
    (3, SHOP, "Jonas Dahl <jonas@example.org>", "Can you mend my mast?", "Hello\n\nMy mast has a crack of about 20 cm near the top. It is aluminium, 9 metres.\n\nCan you mend it, and what does it cost? I can come by on Saturday.\n\nBest regards\nJonas Dahl", dict(new=True)),
    (5, HOME, "Mormor <karen@example.org>", "Søndag", "Kære Ida\n\nKommer I til frokost på søndag? Jeg laver æblekage, og der er også rødgrød med fløde.\n\nTag gerne støvlerne med, så går vi en tur ned til åen bagefter.\n\nKærlig hilsen\nMormor", dict(new=True)),
    (8, SHOP, "Ropes and Sails <orders@ropes.example.com>", "Your order 1042 is on its way", "Order 1042\n\n3 x rope, 12 mm, 30 m\n1 x sail tape, white\n\nIt comes on Tuesday between 8 and 12.", dict(file=("receipt-1042.txt", "text"))),
    (22, HOME, "Harbour News <news@harbour.example.com>", "Low water on Friday, and a new crane", "Low water on Friday\nA new crane by the north pier\nThe swimming club looks for helpers", dict(html=True, more={"List-Unsubscribe": "<https://harbour.example.com/off>", "List-Id": "<news.harbour.example.com>"})),
    (24, HOME, "Nora Friis <nora@example.org>", "Choir on Wednesday", "We meet at 19 and not at 18.30 this week. Bring the green book.\n\nNora", {}),
    (28, SHOP, "Clara Holm <clara@example.org>", "Prices for the spring", "Hi Ida\n\nHere is what I think for the spring:\n\n- A hull, cleaned and painted: 4,200\n- A mast, checked: 350\n- Winter storage, a month: 600\n\nShall we put them on the website on Monday?\n\nClara", dict(t="price")),
    (30, HOME, "The Library <no-reply@library.example.com>", "A book is ready for you", "\"The Old Boat Builders\" is ready. We keep it for you for seven days.", dict(more={"Auto-Submitted": "auto-generated"})),
    (47, HOME, "Emma Skov <emma@example.org>", "Pictures from the summer", "Look what I found! The one from the island is the best.\n\nEmma", dict(file=("island.png", "png"))),
    (52, SHOP, "Oskar Ravn <oskar@example.com>", "Tak for hjælpen", "Hej Ida\n\nBåden sejler igen, og motoren starter i første forsøg. Tusind tak for hjælpen!\n\nOskar", {}),
    (70, HOME, "Magnus Birch <magnus@example.org>", "Cabin in week 29?", "We have the cabin in week 29, and there are two beds left. Do you want to come?\n\nThere is a stove, a small boat and no telephone signal at all.\n\nMagnus", {}),
    (75, SHOP, "Example Bank <notice@bank.example.com>", "Your statement is ready", "The statement for last month is ready. Sign in the way you always do to see it.", dict(more={"Auto-Submitted": "auto-generated"})),
    (98, HOME, "Viggo Lund <viggo@example.org>", "Bicycle for sale", "Hi\n\nI am selling the blue bicycle. It is yours for 600 if you fetch it.\n\nViggo", {}),
    (120, SHOP, "Paula Green <paula@example.com>", "Question about winter storage", "Hello\n\nDo you have room for a boat of 7 metres from October to April? The hull is wood, so it has to be dry.\n\nPaula", {}),
    (146, HOME, "Nora Friis <nora@example.org>", "New notes for the choir", "The notes for the three new songs are here. We start with the slow one.\n\nNora", dict(file=("songs.txt", "text"))),
    (170, HOME, "Bo Lindahl <bo@example.org>", "Tools", "I still have your long ladder and the small saw. I bring them on Saturday.\n\nBo", {}),
    (200, SHOP, "Harbour Office <office@harbour.example.com>", "The crane is closed on the 3rd", "The crane is closed all day on the 3rd because it is tested. Boats can be lifted again from the 4th at 7.", {}),
    (0.4, SHOP, "Ropes and Sails <news@ropes.example.com>", "Ready for the first trip?", "Three things for the boat", dict(letter="shop", new=True)),
    (0.6, HOME, "Harbour Shop <orders@shop.example.com>", "Your receipt", "Thank you for your order", dict(letter="receipt")),
    (0.8, HOME, "The Weekly Rope <weekly@example.com>", "The weekly rope, number 48", "What happened this week", dict(letter="weekly")),
    (1.0, SHOP, "Clara Holm <clara@example.org>", "The numbers for November", "The numbers", dict(letter="office")),
    (1.2, HOME, "Bo Lindahl <bo@example.org>", "Saturday", "See you on Saturday", dict(letter="plain")),
]
LETTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "safe", "fixtures", "letters")


def png(w=640, h=400):
    """A drawing of water, sky and a hull. It is not worth a file of its own."""
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            hull = 230 < y < 300 and 160 + (y - 230) < x < 500 - (y - 230)
            mast = 90 < y <= 230 and 322 < x < 330
            sail = 100 < y < 220 and 336 < x < 336 + (y - 100)
            rows += bytes((120, 40, 40) if hull else (80, 60, 40) if mast else (250, 248, 240) if sail else (40, 90, 130) if y > 280 else (170 + y // 8, 205, 230))
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(rows), 9)) + part(b"IEND", b"")


def made(n, one, now, thread):
    ago, (_, to), sender, subject, text, what = one
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, f"Ida Berg <{to}>", subject
    m["Date"] = format_datetime(now - timedelta(hours=ago))
    m["Message-ID"] = f"<demo-{n}@example.com>"
    if thread:
        m["In-Reply-To"], m["References"] = thread[-1], " ".join(thread)
    for name, value in what.get("more", {}).items():
        m[name] = value
    m.set_content(text.replace("**", ""))
    if what.get("html"):
        lines = "".join(f"<h2 style=\"color:#1d4e6b;font-size:20px\">{x}</h2><p>More about this in the harbour office, every day from 9 to 15.</p>" for x in text.split("\n"))
        m.add_alternative(f"<div style=\"font-family:Georgia,serif;max-width:560px\"><h1 style=\"background:#1d4e6b;color:#ffffff;padding:18px\">Harbour News</h1>{lines}</div>", subtype="html")
    if "letter" in what:
        with open(os.path.join(LETTERS, what["letter"] + ".html"), encoding="utf-8") as f:
            html = f.read()
        m.add_alternative(html, subtype="html")
        for name, size in (("logo", (88, 88)), ("hull", (1200, 500))):
            if f"cid:{name}@example.com" in html:
                m.get_payload()[1].add_related(png(*size), "image", "png", cid=f"<{name}@example.com>")
    if "file" in what:
        name, kind = what["file"]
        if kind == "png":
            m.add_attachment(png(), maintype="image", subtype="png", filename=name)
        else:
            m.add_attachment(f"{subject}\n\n{text}\n", filename=name)
    return m


def main():
    mail, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    now = datetime.now(timezone.utc)
    work = tempfile.mkdtemp()
    try:
        env = dict(os.environ, HOME=work, XDG_CONFIG_HOME=f"{work}/config", XDG_STATE_HOME=f"{work}/state")
        store = f"{work}/demo.db"
        run = lambda *a: subprocess.run([mail, "--store", store, *a], env=env, check=True, stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL).stdout
        threads = {}
        # The oldest first, so an answer knows what it answers.
        for n, one in sorted(enumerate(MAIL), key=lambda x: -x[1][0]):
            (name, address), what = one[1], one[5]
            thread = threads.setdefault(what.get("t", n), [])
            m = made(n, one, now, thread)
            thread.append(m["Message-ID"])
            path = f"{work}/{n}.eml"
            with open(path, "wb") as f:
                f.write(bytes(m))
            got = run("import", path, "--account", name, "--address", address, *(["--unread"] if what.get("new") else []))
            if got != "added 1\n":
                raise SystemExit(f"message {n}: {got}")
        number = {line.split()[-1]: line.split()[0] for line in run("account", "list").splitlines()}
        run("account", "signature", number[HOME[1]], "**Ida Berg**")
        run("account", "signature", number[SHOP[1]], "**Ida Berg**\n\nThe boat shop by the harbour")
        # All of it has to be in the one file that goes in the app.
        with sqlite3.connect(store) as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise SystemExit("the store is not whole")
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.close()
        if os.path.exists(f"{store}-wal") and os.path.getsize(f"{store}-wal"):
            raise SystemExit("some of the store is still beside it")
        shutil.copyfile(store, out)
        print(f"{len(MAIL)} messages, {os.path.getsize(out)} bytes")
    finally:
        shutil.rmtree(work)


main()
