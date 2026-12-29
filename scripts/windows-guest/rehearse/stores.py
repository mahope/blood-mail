"""Makes what stores.sh makes, for the programs of the rehearsal: stores.py FILES KNOWN BIG. The tables have the names that count.py reads."""
import ast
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


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake.py"), encoding="utf-8") as f:
    made = {x.targets[0].id: x.value for x in ast.parse(f.read()).body if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name)}
    STEPS, FILL = (ast.literal_eval(made[x]) for x in ("STEPS", "FILL"))


def tool(name, *args):
    subprocess.run([sys.executable, "-I", os.path.join(above, name), *args], check=True)


def make(path, version, more, megabytes):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript(f"""
        CREATE TABLE messages(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, preview TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0, flagged INTEGER NOT NULL DEFAULT 0, account INTEGER NOT NULL DEFAULT 1,
            date INTEGER NOT NULL DEFAULT 1796115600, zone INTEGER NOT NULL DEFAULT 3600, files INTEGER NOT NULL DEFAULT 0, size INTEGER NOT NULL DEFAULT 0, sender TEXT NOT NULL DEFAULT 'Bo', address TEXT NOT NULL DEFAULT 'bo@example.test');
        CREATE INDEX messages_seen ON messages(seen);
        CREATE TABLE raw(id INTEGER PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE placed(id INTEGER PRIMARY KEY, folder INTEGER NOT NULL DEFAULT 1, message INTEGER NOT NULL);
        CREATE TABLE drafts(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, body TEXT NOT NULL, recipients TEXT NOT NULL, gone INTEGER NOT NULL, version INTEGER NOT NULL,
            account INTEGER NOT NULL DEFAULT 1, kind TEXT NOT NULL DEFAULT 'new', about INTEGER NOT NULL DEFAULT 0, copies TEXT NOT NULL DEFAULT '', hidden TEXT NOT NULL DEFAULT '', quote INTEGER NOT NULL DEFAULT 0,
            changed INTEGER NOT NULL DEFAULT 6, actor TEXT NOT NULL DEFAULT 'owner', sender TEXT NOT NULL DEFAULT '', unsigned INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE draft_undos(undo INTEGER PRIMARY KEY, draft INTEGER NOT NULL, was INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1, recipients TEXT NOT NULL DEFAULT '', subject TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL DEFAULT '', gone INTEGER NOT NULL DEFAULT 1, actor TEXT NOT NULL DEFAULT 'owner');
        CREATE TABLE draft_count(id INTEGER PRIMARY KEY, last INTEGER NOT NULL);
        INSERT INTO draft_count VALUES (1, 2);
        CREATE TABLE undos(id INTEGER PRIMARY KEY, done INTEGER NOT NULL, at INTEGER NOT NULL DEFAULT 6, actor TEXT NOT NULL DEFAULT 'owner', action TEXT NOT NULL DEFAULT 'write-draft');
        INSERT INTO undos(id, done) VALUES (1, 0), (2, 0), (3, 0);
        INSERT INTO draft_undos(undo, draft) VALUES (1, 1), (2, 2);
        CREATE TABLE posts(id INTEGER PRIMARY KEY, draft INTEGER NOT NULL, undo INTEGER NOT NULL, recipients TEXT NOT NULL);
        CREATE TABLE notices(id INTEGER PRIMARY KEY, why TEXT NOT NULL);
        CREATE TABLE updates(id INTEGER PRIMARY KEY, mode TEXT NOT NULL, dice INTEGER NOT NULL, next INTEGER NOT NULL, failures INTEGER NOT NULL, asked INTEGER NOT NULL, answered INTEGER NOT NULL,
            problem TEXT NOT NULL, seen TEXT NOT NULL, found TEXT NOT NULL, stuck TEXT NOT NULL, ready TEXT NOT NULL, since INTEGER NOT NULL, wish TEXT NOT NULL);
        CREATE TABLE outlets(account INTEGER PRIMARY KEY);
        CREATE TABLE signs(id INTEGER PRIMARY KEY, text TEXT NOT NULL);
        INSERT INTO signs VALUES (1, 'Best, me');
        CREATE TABLE sign_uses(id INTEGER PRIMARY KEY, used TEXT NOT NULL);
        INSERT INTO sign_uses VALUES (1, 'all');
        CREATE TABLE thread_links(account INTEGER NOT NULL, message_id TEXT NOT NULL, thread INTEGER NOT NULL, PRIMARY KEY(account, message_id)) WITHOUT ROWID;
        INSERT INTO thread_links VALUES (1, 'a', 1), (1, 'b', 2);
        CREATE TABLE accounts(id INTEGER PRIMARY KEY, name TEXT NOT NULL, address TEXT NOT NULL);
        CREATE TABLE servers(account INTEGER PRIMARY KEY);
        INSERT INTO accounts VALUES (1, 'work', 'me@example.test');
        CREATE TABLE words_docsize(id INTEGER PRIMARY KEY, sz BLOB);
        CREATE TABLE words_config(k PRIMARY KEY, v) WITHOUT ROWID;
        INSERT INTO words_config VALUES ('version', 4);
        CREATE TABLE words_data(id INTEGER PRIMARY KEY, block BLOB);
        CREATE TABLE audit(id INTEGER PRIMARY KEY, at INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, account INTEGER NOT NULL, outcome TEXT NOT NULL);
        INSERT INTO audit VALUES (1, 5, 'owner', 'import', 1, 'done'), (2, 6, 'owner', 'write-draft', 1, 'done');
    """)
    for subject in ["first", "second", *more]:
        head = f"From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: {subject}\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <{subject}@example.test>\r\n"
        text = f"{head}\r\nHello from {subject}.\r\n".encode() + (os.urandom(megabytes << 20) if subject in more else b"")
        n = db.execute("INSERT INTO messages(subject, preview) VALUES (?, 'Hell')", (subject,)).lastrowid
        db.execute("INSERT INTO words_docsize VALUES (?, x'01')", (n,))
        db.execute("INSERT INTO words_data(block) VALUES (x'02')")
        db.execute("INSERT INTO raw(id, data) VALUES (?, ?)", (n, text))
        db.execute("INSERT INTO placed(message) VALUES (?)", (n,))
    db.execute("INSERT INTO drafts(id, subject, body, recipients, gone, version) VALUES (1, 'olddraft', 'Before', 'bo@example.test', 0, 2), (2, 'queued', 'Waits', 'bo@example.test', 1, 3)")
    db.execute("INSERT INTO posts(draft, undo, recipients) VALUES (2, 3, 'bo@example.test')")
    db.commit()
    for step in range(15, version + 1):
        db.executescript(STEPS[step] + FILL.get(step, ""))
    db.execute(f"PRAGMA user_version = {version}")
    if version > 15:
        # As in stores.sh: only an account with a server can let a message wait for its time.
        db.execute("UPDATE posts SET at = ?", (leaves,))
        db.execute("INSERT INTO servers(account) VALUES (1)")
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
