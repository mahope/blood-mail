"""Changes a store with invented mail without a server.

queued.py server STORE         gives the first account a server that does not exist, so that a message can wait for its time there
queued.py wait STORE SUBJECT   lets this draft wait to be sent, as Store.send_draft does. The versions before 0.1.3 cannot wait for a time, and
                               the account has no server, so it stays there
queued.py log STORE TO         gives TO.db and TO.wal: the same store, and a log that is not in it yet, with another text in the draft
queued.py space STORE          makes free pages in the store, so that a draft more does not make it longer
queued.py close STORE          puts everything in the store itself, so that its log is empty
"""
import shutil
import sqlite3
import sys
import time

what, path = sys.argv[1], sys.argv[2]
store = sqlite3.connect(path)


def row(table, **values):
    for _, name, kind, needed, default, _ in store.execute(f"PRAGMA table_info({table})").fetchall():
        if name not in values and name != "id" and needed and default is None:
            values[name] = 0 if kind == "INTEGER" else b"" if kind == "BLOB" else ""
    return store.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values())).lastrowid


if what == "server":
    row("servers", account=1, url="imaps://mail.example.test", user="me@example.test", state="ready")
    row("outlets", account=1, url="smtps://mail.example.test", user="me@example.test")
elif what == "wait":
    ((draft, to),) = store.execute("SELECT id, recipients FROM drafts WHERE subject = ? AND gone = 0", (sys.argv[3],)).fetchall()
    now = int(time.time())
    undo = row("undos", at=now, actor="owner", action="send-draft", done=0)
    text = f"From: me@example.test\r\nTo: {to}\r\nSubject: {sys.argv[3]}\r\n\r\nWaits\r\n".encode()
    row("posts", account=1, draft=draft, undo=undo, stage="waiting", due=now, message_id="waits@example.test", sender="me@example.test", recipients=to, raw=text)
    store.execute("UPDATE drafts SET gone = 1, version = version + 1 WHERE id = ?", (draft,))
elif what == "log":
    assert store.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    store.execute("PRAGMA wal_autocheckpoint = 0")
    assert store.execute("UPDATE drafts SET body = 'In the log' WHERE subject = 'olddraft'").rowcount == 1
    store.commit()
    shutil.copyfile(path, sys.argv[3] + ".db")
    shutil.copyfile(path + "-wal", sys.argv[3] + ".wal")
elif what == "space":
    store.execute("CREATE TABLE room(data BLOB)")
    store.execute("INSERT INTO room VALUES (zeroblob(4000000))")
    store.commit()
    store.execute("DROP TABLE room")
    store.commit()
    assert store.execute("PRAGMA freelist_count").fetchone()[0] > 200
elif what != "close":
    sys.exit("queued: server, wait, log, space or close")
store.commit()
store.execute("PRAGMA wal_checkpoint(TRUNCATE)")
store.close()
