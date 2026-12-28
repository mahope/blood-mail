"""Makes what stores.sh makes, for the programs of the rehearsal: stores.py FILES KNOWN BIG. The tables have the names that count.py reads."""
import hashlib
import os
import sqlite3
import subprocess
import sys
import time

files, known, big = sys.argv[1:4]
above = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leaves = int(time.time()) + 30 * 86400
with open(f"{files}/leaves.txt", "w") as f:
    f.write(str(leaves))


def tool(name, *args):
    subprocess.run([sys.executable, "-I", os.path.join(above, name), *args], check=True)


def make(path, version, more, megabytes):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript(f"""
        CREATE TABLE messages(id INTEGER PRIMARY KEY, subject TEXT NOT NULL);
        CREATE TABLE raw(id INTEGER PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE placed(id INTEGER PRIMARY KEY, folder INTEGER NOT NULL DEFAULT 1, message INTEGER NOT NULL);
        CREATE TABLE drafts(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, body TEXT NOT NULL, recipients TEXT NOT NULL, gone INTEGER NOT NULL);
        CREATE TABLE posts(id INTEGER PRIMARY KEY, draft INTEGER NOT NULL, recipients TEXT NOT NULL{', at INTEGER NOT NULL DEFAULT 0' if version > 15 else ''});
        CREATE TABLE accounts(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE servers(account INTEGER PRIMARY KEY);
        INSERT INTO accounts VALUES (1, 'work');
        CREATE TABLE audit(id INTEGER PRIMARY KEY, what TEXT NOT NULL);
        PRAGMA user_version = {version};
    """)
    for subject in ["first", "second", *more]:
        text = f"Subject: {subject}\r\n\r\nHello from {subject}.\r\n".encode() + (os.urandom(megabytes << 20) if subject in more else b"")
        n = db.execute("INSERT INTO messages(subject) VALUES (?)", (subject,)).lastrowid
        db.execute("INSERT INTO raw(id, data) VALUES (?, ?)", (n, text))
        db.execute("INSERT INTO placed(message) VALUES (?)", (n,))
    db.execute("INSERT INTO drafts VALUES (1, 'olddraft', 'Before', 'bo@example.test', 0), (2, 'queued', 'Waits', 'bo@example.test', 1)")
    db.execute("INSERT INTO posts(draft, recipients) VALUES (2, 'bo@example.test')")
    if version > 15:
        # As in stores.sh: only an account with a server can let a message wait for its time.
        db.execute("UPDATE posts SET at = ?", (leaves,))
        db.execute("INSERT INTO servers VALUES (1)")
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()


for name, version in ("v010", 14), ("v011", 15), ("v012", 15), ("v013", 17):
    make(f"{files}/{name}.db", version, [], 0)
    make(f"{files}/{name}-kill.db", version, ["killed1", "killed2", "killed3", "killed4"], 1)
    copy = f"{known}/{name}.db"
    with open(f"{files}/{name}-kill.db", "rb") as f, open(copy, "wb") as t:
        t.write(f.read())
    tool("queued.py", "log", copy, f"{files}/{name}-kill-log")
    tool("count.py", "know", copy, f"{known}/{name}-kill-log.json")
    os.remove(copy)
    if name == "v013":
        with open(f"{files}/{name}-kill.db", "rb") as f, open(f"{files}/{name}-kill-again.db", "wb") as t:
            t.write(f.read())
        tool("queued.py", "space", f"{files}/{name}-kill-again.db")
        tool("count.py", "know", f"{files}/{name}-kill-again.db", f"{known}/{name}-kill-again.json")
    for store in name, name + "-kill":
        tool("count.py", "know", f"{files}/{store}.db", f"{known}/{store}.json")
make(big, 17, ["large"], 30)
tool("count.py", "know", big, f"{known}/big.json")
with open(big, "rb") as f, open(f"{files}/big.sum", "w") as t:
    t.write(hashlib.sha256(f.read()).hexdigest() + "\n")
