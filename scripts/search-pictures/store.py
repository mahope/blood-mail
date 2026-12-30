#!/usr/bin/env python3
"""Makes a store with invented mail for pictures of the search.

Usage: store.py PATH-TO-MAIL OUT. It is the store of the Android demo, and some people more whose names begin alike.
"""
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = ("Home", "ida@example.com")
SHOP = ("Boat shop", "ida@boats.example.org")
MORE = [
    (400, HOME, "Clara Lind <clara.lind@example.com>", "Garden plans for April", "Here are the plans for the garden. The apple tree stays."),
    (420, SHOP, "Claus Berg <claus@example.com>", "Invoice 2207 for the sail loft", "The invoice for the sail loft is attached."),
    (440, HOME, "Søren Ærø <soeren@example.org>", "Rødgrød på lørdag", "Vi laver rødgrød på lørdag. Kommer du?"),
    (450, HOME, "Bodil Krogh <bodil@example.com>", "Boat trip in August", "Shall we take the boat trip in August again?"),
    (460, SHOP, "Boathouse Reservations and Customer Service Department <reservations.and.customer.service@boathouse.example.com>", "Your reservation of the long shed by the water, with all that belongs to it", "The long shed is yours from Monday."),
    (470, HOME, "Bo Lindahl <bo.lindahl@example.net.example.com>", "From my new address", "This is my new address."),
    (480, HOME, "nobody.special@example.test", "No name at all", "This one has no name."),
]
# Whom the owner has written to, the last one first.
WROTE = ["clara@example.org", "bo@example.org", "jonas@example.org"]


def main():
    mail, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    subprocess.run([sys.executable, os.path.join(HERE, "..", "demo-store.py"), mail, out], check=True)
    now = datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory() as work:
        env = dict(os.environ, HOME=work, XDG_CONFIG_HOME=f"{work}/config", XDG_STATE_HOME=f"{work}/state")
        for n, (ago, (name, address), sender, subject, text) in enumerate(MORE):
            m = EmailMessage()
            m["From"], m["To"], m["Subject"] = sender, f"Ida Berg <{address}>", subject
            m["Date"] = format_datetime(now - timedelta(hours=ago))
            m["Message-ID"] = f"<more-{n}@example.com>"
            m.set_content(text)
            if "Invoice" in subject:
                m.add_attachment("Invoice 2207\nThe anchor and its chain are included.\n", filename="invoice-2207.txt")
            path = f"{work}/{n}.eml"
            with open(path, "wb") as f:
                f.write(bytes(m))
            subprocess.run([mail, "--store", out, "import", path, "--account", name, "--address", address], env=env, check=True, stdin=subprocess.DEVNULL)
    db = sqlite3.connect(out)
    for n, address in enumerate(WROTE):
        db.execute("UPDATE people SET wrote = ? WHERE address = ?", (int(now.timestamp()) - 3600 * (n + 1), address))
    db.commit()
    print(db.execute("SELECT count(*) FROM people").fetchone(), "people")
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()


main()
