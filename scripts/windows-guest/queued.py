"""Gives the invented account in a store of 0.1.3 a server that does not exist, so that a message can wait for its time there."""
import sqlite3
import sys

store = sqlite3.connect(sys.argv[1])


def row(table, **values):
    for _, name, kind, needed, default, _ in store.execute(f"PRAGMA table_info({table})").fetchall():
        if name not in values and needed and default is None:
            values[name] = 0 if kind == "INTEGER" else ""
    store.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values()))


row("servers", account=1, url="imaps://mail.example.test", user="me@example.test", state="ready")
row("outlets", account=1, url="smtps://mail.example.test", user="me@example.test")
store.commit()
store.execute("PRAGMA wal_checkpoint(TRUNCATE)")
store.close()
