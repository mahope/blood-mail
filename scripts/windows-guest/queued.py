"""Changes a store with invented mail without a server.

queued.py server STORE         gives the first account a server that does not exist, so that a message can wait for its time there
queued.py sent STORE SUBJECT   writes that this message was sent, as Store.post_sent does when the server has put it in Sent
queued.py fill STORE MEGABYTES    makes it larger, with a table that no version reads
queued.py close STORE          puts everything in the store itself, so that its log is empty
"""
import os
import sqlite3
import sys

what, store = sys.argv[1], sqlite3.connect(sys.argv[2])


def row(table, **values):
    for _, name, kind, needed, default, _ in store.execute(f"PRAGMA table_info({table})").fetchall():
        if name not in values and needed and default is None:
            values[name] = 0 if kind == "INTEGER" else ""
    store.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values()))


if what == "server":
    row("servers", account=1, url="imaps://mail.example.test", user="me@example.test", state="ready")
    row("outlets", account=1, url="smtps://mail.example.test", user="me@example.test")
elif what == "sent":
    ((draft,),) = store.execute("SELECT id FROM drafts WHERE subject = ?", (sys.argv[3],)).fetchall()
    assert store.execute("DELETE FROM posts WHERE draft = ?", (draft,)).rowcount == 1
    store.execute("DELETE FROM draft_undos WHERE draft = ?", (draft,))
    store.execute("DELETE FROM drafts WHERE id = ?", (draft,))
elif what == "fill":
    store.execute("CREATE TABLE filler(id INTEGER PRIMARY KEY, b BLOB)")
    for n in range(int(sys.argv[3])):
        store.execute("INSERT INTO filler(b) VALUES (?)", (os.urandom(1 << 20),))
        if n % 100 == 99:
            store.commit()
elif what != "close":
    sys.exit("queued: server, sent, fill or close")
store.commit()
store.execute("PRAGMA wal_checkpoint(TRUNCATE)")
store.close()
