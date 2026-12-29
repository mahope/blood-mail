"""Tries the comparison of all that is in a store, without a guest: content.py BASE FOLDER. BASE has the programs and stores of rehearse.sh in files/ and
known/, and FOLDER is scripts/windows-guest. It needs only Python. rehearse/real.py does the same with real stores.

First what is right has to pass: a store that nobody touched, one that the version before has used, one that was changed by the new version, and one that has
gone back. Then one thing at a time is spoiled, before and after the change to the new format, and each has to be found and called by its name.
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

base, folder = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
files, known = os.path.join(base, "files"), os.path.join(base, "known")
wrong = tried = 0


def check(good, what, more=""):
    global wrong, tried
    tried += 1
    if not good:
        wrong += 1
        print(f"WRONG content: {what}\n      {str(more)[:900]}")


class Store:
    """A store in a folder of its own, with the program that is installed beside it."""

    def __init__(self, top, name, version):
        self.root, self.db, self.calls = os.path.join(top, "program"), os.path.join(top, "mail.db"), {}
        shutil.rmtree(top, ignore_errors=True)
        shutil.copytree(os.path.join(files, version), self.root)
        shutil.copyfile(os.path.join(files, name + ".db"), self.db)
        self.log = os.path.join(files, name + ".wal")
        if os.path.exists(self.log):
            shutil.copyfile(self.log, self.db + "-wal")
        self.name = name

    def run(self, *args, by=""):
        env = dict(os.environ, GUEST_HOME=self.root, FAKE_PAUSE="0")
        program = os.path.join(files, by, "mail.exe") if by else os.path.join(self.root, "mail.exe")
        r = subprocess.run([sys.executable, "-I", program, "--store", self.db, *args], capture_output=True, text=True, env=env)
        self.calls[args[0]] = self.calls.get(args[0], 0) + 1
        return r

    def choose(self, before):
        to = os.path.join(self.root, "versions", "0.1.6")
        shutil.copytree(os.path.join(files, "v016"), to)
        with open(os.path.join(self.root, "versions", "state"), "w") as f:
            f.write(f"mail versions 1\nnow 0.1.6\nbefore {before} \ntrial 0 mail\nend\n")

    def rule(self, first="same", *more):
        calls = ",".join(f"{k}={n}" for k, n in sorted(self.calls.items()) if k != "update")
        return " ".join([first, *more, *([f"calls:{calls}"] if calls else [])])


def ask(top, path, name, rule):
    """What count.py says about it, as run.sh asks it, and as public.py lets it through."""
    out, there = os.path.join(top, "out"), os.path.join(top, "known")
    for d in out, there:
        shutil.rmtree(d, ignore_errors=True)
    os.mkdir(out)
    shutil.copytree(known, there)
    sums = []
    for x in path, path + "-wal":
        if not os.path.exists(x) or not os.path.getsize(x):
            sums.append("-")
            continue
        with open(x, "rb") as f:
            sums.append(hashlib.sha256(f.read()).hexdigest())
        shutil.copyfile(x, os.path.join(out, sums[-1]))
    line = "\t".join(["letters", "letters", *sums, name, rule])
    with open(os.path.join(out, "list.txt"), "w") as f:
        f.write(line + "\n")
    r = subprocess.run([sys.executable, "-I", os.path.join(folder, "count.py"), "look", out, there], capture_output=True)
    seen = subprocess.run([sys.executable, "-I", os.path.join(folder, "public.py"), "lines"], input=r.stdout, capture_output=True, text=False).stdout.decode()
    given = subprocess.run([sys.executable, "-I", os.path.join(folder, "public.py"), "sums"], input=line.encode(), capture_output=True).stdout.decode().strip()
    check(given == line, "the list of the stores does not come through public.py", (rule, given))
    check(r.stdout.decode() == seen, "what the count says does not come through public.py as it is", (r.stdout.decode(), seen, r.stderr.decode()[-300:]))
    return seen


def held(top, s, what, first="same", *more, path="", calls=True):
    said = ask(top, path or s.db, s.name, s.rule(first, *more) if calls else first)
    check(re.search(r"^[\d:]+ PASS letters counted, 1 times$", said, re.M), what, said)


FORMATS = {"v010": 14, "v011": 15, "v012": 15, "v013": 17}
# What is spoiled, and what has to be said. {n} is the message `second`, and the draft with the number 2 is the one that waits.
SPOILED = {
    "a message has another text": ("UPDATE raw SET data = CAST(data || x'0a' AS BLOB) WHERE id = 2", "NOT KNOWN the message second"),
    "a message is in another folder": ("UPDATE placed SET folder = 9 WHERE message = 2", "OTHER placed: 1 rows have another folder"),
    "a flag": ("UPDATE messages SET flagged = 1 WHERE id = 2", "OTHER messages: 1 rows have another flagged"),
    "a draft": ("UPDATE drafts SET body = 'After' WHERE id = 1", "LOST the draft olddraft=Before"),
    "a draft, in what no list shows": ("UPDATE drafts SET version = 7 WHERE id = 1", "OTHER drafts: 1 rows have another version"),
    "what waits is for somebody else": ("UPDATE posts SET recipients = 'eve@example.test'", "LOST the waiting message queued=Waits to bo@example.test"),
    "what waits leaves at another time": ("UPDATE posts SET at = at + 60", "OTHER posts: 1 rows have another at"),
    "an attachment is gone": ("DELETE FROM files WHERE sort = 1", "OTHER files: 1 rows are gone"),
    "an attachment has another size": ("UPDATE files SET size = 6", "OTHER files: 1 rows have another size"),
    "a draft got an attachment": ("INSERT INTO draft_files VALUES (1, 1, 'x', 'y', 1, x'00')", "OTHER draft_files: 1 rows are new, and it has to be 0"),
    "a setting": ("UPDATE signs SET text = 'Other'", "OTHER signs: 1 rows have another text"),
    "a table without numbers": ("UPDATE thread_links SET thread = 9 WHERE message_id = 'b'", "OTHER thread_links: 1 rows have another thread"),
    "a line of the log is gone": ("DELETE FROM audit WHERE id = 1", "OTHER audit: 1 rows are gone"),
    "the last old line of the log is gone": ("DELETE FROM audit WHERE id = 2", "OTHER audit: 1 rows are gone"),
    "a line of the log is another": ("UPDATE audit SET outcome = 'failed' WHERE id = 1", "OTHER audit: 1 rows have another outcome"),
    "something else was done": ("INSERT INTO audit(at, actor, action, account, outcome) VALUES (9, 'owner', 'send-draft', 1, 'done')", "OTHER audit: 1 rows are new, and are from no command of this trial"),
    "somebody else did it": ("INSERT INTO audit(at, actor, action, account, outcome) VALUES (9, 'program', 'list-threads', 0, 'done')", "OTHER audit: 1 rows are new, and are from no command of this trial"),
    "it was done once more than the trial did it": ("INSERT INTO audit(at, actor, action, account, outcome) VALUES (9, 'owner', 'list-threads', 0, 'done')", "OTHER audit: 2 rows are new for list, and the trial gave 1"),
    "a line of the log stands before the others": ("INSERT INTO audit VALUES (-1, 9, 'owner', 'list-threads', 0, 'done')", "OTHER audit: a new row does not stand last"),
    "a table is new": ("CREATE TABLE room(x)", "SCHEMA table room is new"),
    "an index is gone": ("DROP INDEX messages_seen", "SCHEMA index messages_seen is gone"),
    "a column is new": ("ALTER TABLE accounts ADD COLUMN sign INTEGER NOT NULL DEFAULT 0", "SCHEMA table accounts is another"),
    "the beginning of the file": ("PRAGMA application_id = 7", "HEADER application is another"),
}

with tempfile.TemporaryDirectory(dir=base) as top:
    at = os.path.join(top, "s")
    for v, form in FORMATS.items():
        for name in v, v + "-kill", v + "-kill-log":
            s = Store(at, name, v)
            held(top, s, f"{name}, and nobody has touched it")
            for words in ["list", "--json"], ["drafts", "--json"], ["search", "first", "--json"], *([["scheduled", "--json"]] if v == "v013" else []):
                r = s.run(*words)
                check(r.returncode == 0, f"{words[0]} of {name}", r.stderr)
            held(top, s, f"{name}, and its version has read it")
            check("OTHER audit" in ask(top, s.db, name, "same"), f"{name}, and nobody has said that it was read")
            s = Store(at, name, v)
            s.choose(form)
            r = s.run("list")
            with sqlite3.connect(s.db) as db:
                check(r.returncode == 0 and db.execute("PRAGMA user_version").fetchone() == (18,), f"{name} is not changed", r.stderr)
            db.close()
            held(top, s, f"{name}, and it was changed")
            held(top, s, f"{name}, the copy from before", path=s.db + ".kept", calls=False)
    # A draft of the version before, one of the new version, and mail that it was given.
    s = Store(at, "v013-kill-again", "v013")
    write = ["write", "--account", "1", "--to", "bo@example.test", "--subject", "between", "--body", "Text"]
    s.run(*write)
    held(top, s, "a draft that was written", "same", "+draft:between=Text")
    check("LOST the draft newdraft" in ask(top, s.db, s.name, s.rule("same", "+draft:newdraft=After")), "a draft that is not there")
    s.run("list", by="v016")
    held(top, s, "a draft that was written before the change", "same", "+draft:between=Text")
    s = Store(at, "v013", "v013")
    s.choose(17)
    s.run("list")
    s.run(*[{"between": "newdraft", "Text": "After"}.get(x, x) for x in write])
    letter = os.path.join(top, "third.eml")
    with open(letter, "w") as f:
        f.write("Subject: third\r\n\r\nHello\r\n")
    r = s.run("import", "--account", "later", "--address", "later@example.test", letter)
    held(top, s, "a draft and a message after the change", "same", "+message:third", "+draft:newdraft=After")
    day = json.loads(s.run("update", "back", "copy", "--json").stdout)["copy"]
    r = s.run("update", "back", "copy", day)
    s.calls = {}
    held(top, s, "a store that has gone back", "back")
    check("FAIL" in ask(top, s.db, "v013", "same"), "a store that has gone back is not the same", r.stderr)
    for sql, right in ("UPDATE drafts SET gone = 1 WHERE id = 2", "LOST the draft queued"), ("UPDATE accounts SET name = 'x'", "OTHER accounts: 1 rows have another name"), ("DELETE FROM notices", "OTHER notices: 0 rows are new, and it has to be 1"):
        bad = os.path.join(top, "bad.db")
        shutil.copyfile(s.db, bad)
        db = sqlite3.connect(bad)
        db.execute(sql)
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.close()
        said = ask(top, bad, "v013", "back")
        check(right in said, f"it is not found after going back: {sql}", said)

    # One thing at a time, in the format of 0.1.3 and in that of 0.1.6.
    for form in 17, 18:
        s = Store(at, "v013", "v013" if form == 17 else "v016")
        s.run("list")
        held(top, s, f"the store that is spoiled, in the format {form}")
        for what, (sql, right) in SPOILED.items():
            bad = os.path.join(top, "bad.db")
            shutil.copyfile(s.db, bad)
            db = sqlite3.connect(bad)
            changed = db.execute(sql).rowcount
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            db.close()
            said = ask(top, bad, "v013", s.rule())
            check(changed and " FAIL letters counted" in said and right in said, f"it is not found in the format {form}: {what}", said)
        if form == 18:
            for sql, right in ("UPDATE signs SET name = 'x'", "OTHER signs: 1 rows have another name"), ("UPDATE sign_count SET last = 5", "OTHER sign_count: it is not the number of the last signature"), ("INSERT INTO sign_pictures VALUES (1, x'00')", "OTHER sign_pictures: 1 rows are new"), \
                    ("DROP TABLE sign_pictures", "SCHEMA table sign_pictures was not made"), ("PRAGMA user_version = 19", "FORMAT 19, and it was 17"):
                bad = os.path.join(top, "bad.db")
                shutil.copyfile(s.db, bad)
                db = sqlite3.connect(bad)
                db.execute(sql)
                db.commit()
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                db.close()
                said = ask(top, bad, "v013", s.rule())
                check(right in said, f"it is not found in what the new format adds: {sql}", said)
# What is known of a store is what is in the files that the guest gets. When a program was asked first, or the log was forgotten, that is seen.
with tempfile.TemporaryDirectory() as top:
    def same(store):
        r = subprocess.run([sys.executable, "-I", os.path.join(folder, "count.py"), "same", os.path.join(files, store), os.path.join(top, "known.json")], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    for v in "v010", "v011", "v012", "v013":
        for store in v, v + "-kill", v + "-kill-log":
            for how in "as it is", "asked first", "without its log":
                s = Store(os.path.join(top, "s"), store, v)
                if how == "asked first":
                    check(s.run("list", "--json").returncode == 0, f"{store} answers")
                if how == "without its log":
                    if not os.path.exists(s.log):
                        continue
                    os.remove(s.db + "-wal")
                subprocess.run([sys.executable, "-I", os.path.join(folder, "count.py"), "know", s.db, os.path.join(top, "known.json")], check=True)
                code, said = same(store)
                right = {"as it is": "", "asked first": "OTHER audit: 1 rows are gone", "without its log": "OTHER drafts: 1 rows have another body"}[how]
                check(code == (0 if how == "as it is" else 1) and right in said, f"what is known of {store}, {how}", f"{code} {said}")
if wrong:
    print(f"{wrong} of {tried} things are wrong with the comparison")
    sys.exit(1)
print(f"the comparison finds what it has to find, {tried} times")
