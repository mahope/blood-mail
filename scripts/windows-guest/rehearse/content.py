"""Tries the comparison of all that is in a store, without a guest: content.py BASE FOLDER. BASE has the programs and stores of rehearse.sh in files/ and
known/, and FOLDER is scripts/windows-guest. It needs only Python. rehearse/real.py does the same with real stores.

First what is right has to pass: a store that nobody touched, one that the version before has used, one that was changed by the new version, and one that has
gone back. Then one thing at a time is spoiled, before and after the change to the new format, and each has to be found and called by its name.
"""
import ast
import hashlib
import json
import os
import re
import resource
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

base, folder = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
files, known = os.path.join(base, "files"), os.path.join(base, "known")
wrong = tried = 0


def check(good, what, more=""):
    global wrong, tried
    tried += 1
    if not good:
        wrong += 1
        print(f"WRONG content: {what}\n      {str(more)[:900]}")
    return good


# The steps in content.py and in the programs that only look like ours have to be those of the program itself.
def steps_of(path):
    with open(path, encoding="utf-8") as f:
        return next(ast.literal_eval(x.value) for x in ast.parse(f.read()).body if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name) and x.targets[0].id == "STEPS")


with open(os.path.join(folder, "..", "..", "store", "schema.blood"), encoding="utf-8") as f:
    schema = f.read()
for step, name in {15: "STEP_FILES", 16: "STEP_LATER", 18: "STEP_FROM"}.items():
    own = re.search(rf'priv const {name}: str = """(.*?)"""', schema, re.S)[1].split()
    for path in "content.py", "rehearse/fake.py":
        check(steps_of(os.path.join(folder, path))[step].split() == own, f"the step to the format {step} in {path} is not that of store/schema.blood")


class Store:
    """A store in a folder of its own, with the program that is installed beside it."""

    def __init__(self, top, name, version):
        self.root, self.db, self.calls, self.since = os.path.join(top, "program"), os.path.join(top, "mail.db"), {}, int(time.time())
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
        what = "update-back" if args == ("update", "back") else args[0]
        self.calls[what] = self.calls.get(what, 0) + 1
        return r

    def choose(self, before):
        to = os.path.join(self.root, "versions", "0.1.6")
        shutil.copytree(os.path.join(files, "v016"), to)
        with open(os.path.join(self.root, "versions", "state"), "w") as f:
            f.write(f"mail versions 1\nnow 0.1.6\nbefore {before} \ntrial 0 mail\nend\n")

    def rule(self, first="same", *more):
        calls = ",".join(f"{k}={n}" for k, n in sorted(self.calls.items()) if k != "update")
        return " ".join([first, *more, *([f"calls:{calls}"] if calls else []), *([f"since:{self.since}-{int(time.time())}"] if calls or first == "back" else [])])


def ask(top, path, name, rule, before="", after="", whole=True, gives=(), log=b"", slow="", small=False):
    """What count.py says about it, as run.sh asks it, and as public.py lets it through. The lines `before` and `after` stand beside it in the list.
    `slow` is the disk of the large store, and with `small` no file may grow, as on a disk that is full."""
    out, there = os.path.join(top, "out"), os.path.join(top, "known")
    for d in out, there:
        shutil.rmtree(d, ignore_errors=True)
    os.mkdir(out)
    shutil.copytree(known, there)
    sums = []
    for x in gives:
        shutil.copyfile(x, os.path.join(out, os.path.basename(x)))
    for x in path, path + "-wal":
        if not os.path.exists(x) or not os.path.getsize(x):
            sums.append("-")
            continue
        with open(x, "rb") as f:
            sums.append(hashlib.sha256(f.read()).hexdigest())
        shutil.copyfile(x, os.path.join(out, sums[-1]))
    if log:
        sums[1] = hashlib.sha256(log).hexdigest()
        with open(os.path.join(out, sums[1]), "wb") as f:
            f.write(log)
    line = "\t".join(["letters", "letters", *sums, name, rule])
    with open(os.path.join(out, "list.txt"), "w") as f:
        f.write(before + line + "\n" + after)
    r = subprocess.run([sys.executable, "-I", os.path.join(folder, "count.py"), "look", out, there, *([slow] if slow else [])], capture_output=True,
                       preexec_fn=(lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (2000, 2000))) if small else None)
    seen = subprocess.run([sys.executable, "-I", os.path.join(folder, "public.py"), "lines"], input=r.stdout, capture_output=True, text=False).stdout.decode()
    given = subprocess.run([sys.executable, "-I", os.path.join(folder, "public.py"), "sums"], input=line.encode(), capture_output=True).stdout.decode().strip()
    check(given == line, "the list of the stores does not come through public.py", (rule, given))
    check(not whole or r.stdout.decode() == seen, "what the count says does not come through public.py as it is", (r.stdout.decode(), seen, r.stderr.decode()[-300:]))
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

def spoil(top, path, sql):
    """A copy of a store in which one thing is another. Gives its path, and how many rows were changed."""
    bad = os.path.join(top, "bad.db")
    shutil.copyfile(path, bad)
    db = sqlite3.connect(bad)
    changed = 0
    for x in sql.split(";;"):
        changed = db.execute(x).rowcount
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()
    return bad, changed


# What is spoiled when the store was changed from the format of an older version than 0.1.3, and what the steps to 0.1.3 have made has to be right too.
FILLED = {
    "the beginning of a message": ("UPDATE messages SET preview = 'Hell' WHERE id = 2", "OTHER messages: 1 rows have another preview"),
    "an attachment has another size": ("UPDATE files SET size = 6", "OTHER files: 1 rows were made, and they are not those that 0.1.3 made of the same mail"),
    "an attachment is not in the list": ("DELETE FROM files", "OTHER files: 0 rows were made, and they are not"),
    "whose turn it is": ("UPDATE letters SET turn = 'own' WHERE id = 1", "OTHER letters: 2 rows were made, and they are not"),
    "one is not among those that wait": ("DELETE FROM letters WHERE id = 1", "OTHER letters: 1 rows were made, and they are not"),
}
# The schema of 0.1.6, with one thing that is not as store/schema.blood has it.
MASTER = "PRAGMA writable_schema = ON;;UPDATE sqlite_master SET sql = replace(sql, '{}', '{}') WHERE name = '{}'"
SCHEMA = {
    "a new column begins with 7": (MASTER.format("sign INTEGER NOT NULL DEFAULT 0", "sign INTEGER NOT NULL DEFAULT 7", "drafts"), "SCHEMA table drafts is another"),
    "a new column has another type": (MASTER.format("sign INTEGER NOT NULL DEFAULT 0", "sign TEXT NOT NULL DEFAULT 0", "sign_uses"), "SCHEMA table sign_uses is another"),
    "a new column may be empty": (MASTER.format("name TEXT NOT NULL DEFAULT ", "name TEXT DEFAULT ", "signs"), "SCHEMA table signs is another"),
    "a new table has two columns": ("DROP TABLE sign_pictures;;CREATE TABLE sign_pictures(id INTEGER PRIMARY KEY, data BLOB NOT NULL)", "SCHEMA table sign_pictures is another"),
    "a new table has another type": (MASTER.format("begun INTEGER", "begun TEXT", "sign_pictures"), "SCHEMA table sign_pictures is another"),
    "an index is of another column": ("DROP INDEX files_size;;CREATE INDEX files_size ON files(sort)", "SCHEMA index files_size is another"),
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
    with open(letter, "w", newline="\r\n") as f:
        f.write("From: Bo <bo@example.test>\nTo: me@example.test\nSubject: third\nDate: Tue, 1 Dec 2026 10:00:00 +0100\nMessage-ID: <third@example.test>\n\nHello from third.\n")
    r = s.run("import", "--account", "later", "--address", "later@example.test", letter)
    came = "same", "+message:third", "+draft:newdraft=After"
    held(top, s, "a draft and a message after the change", *came)
    for what, sql, right in (
        ("a message that was there has another beginning", "UPDATE messages SET preview = 'x' WHERE id = 1", "OTHER messages: 1 rows have another preview"),
        ("a message that was there has another length for the search", "UPDATE words_docsize SET sz = x'09' WHERE id = 1", "OTHER words_docsize: 1 rows have another sz"),
        ("the new message cannot be found", "DELETE FROM words_docsize WHERE id = 3", "OTHER words_docsize: 0 rows are new, and it has to be 1"),
        ("the search has other settings", "UPDATE words_config SET v = 5", "OTHER words_config: 1 rows have another v"),
        ("there is one account more", "INSERT INTO accounts(name, address) VALUES ('more', '')", "OTHER accounts: 2 rows are new, and it has to be 1"),
        ("there is one more that waits", "INSERT INTO letters(account, turn, done, whom, told) VALUES (1, 'own', 0, '', 0)", "OTHER letters: 2 rows are new, and it has to be 1"),
        ("the new message has one other letter in its text", "UPDATE raw SET data = CAST(replace(CAST(data AS TEXT), 'Hello from third.', 'Hallo from third.') AS BLOB) WHERE id = 3", "NOT KNOWN the message third"),
        ("the new message has its name and no text", "UPDATE raw SET data = CAST(replace(CAST(data AS TEXT), 'Hello from third.' || x'0d0a', '') AS BLOB) WHERE id = 3", "NOT KNOWN the message third"),
        ("the new message has other ends of lines", "UPDATE raw SET data = CAST(replace(CAST(data AS TEXT), x'0d0a', x'0a') AS BLOB) WHERE id = 3", "NOT KNOWN the message third"),
        ("the new message has nothing in it", "UPDATE raw SET data = x'' WHERE id = 3", "LOST the message third"),
        *((f"the new message has another {c}", f"UPDATE messages SET {c} = {c} {to} WHERE id = 3", f"NEW messages: 1 rows have another {c} than the command gives") for c, to in (
            ("date", "+ 1"), ("zone", "+ 1"), ("files", "+ 1"), ("size", "+ 1"), ("sender", "|| 'x'"), ("address", "|| 'x'"), ("account", "- 1"))),
        *((f"the new draft has another {c}", f"UPDATE drafts SET {c} = {to} WHERE subject = 'newdraft'", f"NEW drafts: 1 rows have another {c} than the command gives") for c, to in (
            ("account", "2"), ("kind", "'reply'"), ("about", "5"), ("copies", "'x'"), ("hidden", "'x'"), ("quote", "1"), ("changed", "9"), ("actor", "'agent'"), ("sender", "'x'"), ("unsigned", "1"), ("remind", "3"))),
        ("the new message is read", "UPDATE messages SET seen = 1 WHERE id = 3", "NEW messages: 1 rows have another seen than the command gives"),
        ("the new account has another name", "UPDATE accounts SET name = 'work2' WHERE id = 2", "NEW accounts: 1 rows have another name than the command gives"),
        ("the new account has another address", "UPDATE accounts SET address = '' WHERE id = 2", "NEW accounts: 1 rows have another address than the command gives"),
        ("the new draft has a signature that nobody chose", "UPDATE drafts SET sign = 5 WHERE subject = 'newdraft'", "NEW drafts: 1 rows have another sign than the command gives"),
        ("the new draft has a file", "UPDATE drafts SET files = '1' WHERE subject = 'newdraft'", "NEW drafts: 1 rows have another files than the command gives"),
        ("the new draft was changed", "UPDATE drafts SET version = 2 WHERE subject = 'newdraft'", "NEW drafts: 1 rows have another version than the command gives"),
        ("the new draft is for somebody else", "UPDATE drafts SET recipients = 'eve@example.test' WHERE subject = 'newdraft'", "LOST the draft newdraft"),
        ("the new draft cannot be undone", "UPDATE undos SET done = 1 WHERE id = 4", "NEW undos: 1 rows have another done than the command gives"),
        ("what is undone is another draft", "UPDATE draft_undos SET draft = 1 WHERE undo = 4", "NEW draft_undos: 1 rows have another draft than the command gives"),
        ("there is an attachment that nobody sent", "INSERT INTO files VALUES (99, 1, 1, 1, 0, 0, 'x', 'y')", "OTHER files: 1 rows are new, and it has to be 0"),
    ):
        bad, changed = spoil(top, s.db, sql)
        said = ask(top, bad, s.name, s.rule(*came))
        check(changed == 1 and right in said, f"it is not found beside a new message: {what}", said)
    # `update back` without `copy` is refused, and leaves two lines and a row. The store that makes way after that has them.
    quiet = os.path.join(top, "quiet.db")
    shutil.copyfile(s.db, quiet)
    before = s.rule(*came)
    r = s.run("update", "back")
    check(r.returncode == 1 and "update back copy" in r.stderr, "`update back` is refused", r.stderr)
    day = json.loads(s.run("update", "back", "copy", "--json").stdout)["copy"]
    gave = s.rule(*came)
    s.run("update", "back", "copy", "2000-01-01")
    s.since = int(time.time())
    r = s.run("update", "back", "copy", day)
    s.calls = {}
    way = s.db + ".replaced-1"
    check(" PASS letters counted" in ask(top, way, "v013", gave) and "update-back=1" in gave, "the store that made way after `update back`", (gave, ask(top, way, "v013", gave)))
    own, its = "(SELECT max(id) - 1 FROM audit)", "(SELECT max(id) FROM audit)"
    for what, sql, right in (
        ("one line of the program more", f"INSERT INTO audit(at, actor, action, account, outcome) SELECT at, actor, action, account, outcome FROM audit WHERE id = {its}", "OTHER audit: 2 rows are new for update-back-failed, and the trial gave 1"),
        ("one line of the owner more", f"INSERT INTO audit(at, actor, action, account, outcome) SELECT at, actor, action, account, outcome FROM audit WHERE id = {own}", "OTHER audit: 2 rows are new for update-back, and the trial gave 1"),
        ("no line of the program", f"DELETE FROM audit WHERE id = {its}", "OTHER audit: 0 rows are new for update-back-failed, and 1 have to be there"),
        ("no line of the owner", f"DELETE FROM audit WHERE id = {own}", "OTHER audit: 0 rows are new for update-back, and 1 have to be there"),
        ("it went well", f"UPDATE audit SET outcome = 'ok' WHERE id = {its}", "OTHER audit: 1 rows are new for undo-update, and the trial gave 0"),
        ("the owner did not end it", f"UPDATE audit SET outcome = 'started' WHERE id = {own}", "OTHER audit: 1 rows are new, and are from no command of this trial"),
        ("somebody else wanted it", f"UPDATE audit SET actor = 'agent' WHERE id = {own}", "OTHER audit: 1 rows are new, and are from no command of this trial"),
        ("it has an account", f"UPDATE audit SET account = 1 WHERE id = {own}", "OTHER audit: 1 new rows have another account than that of the command"),
        ("it is from another time", f"UPDATE audit SET at = at - 86400 WHERE id = {own}", "OTHER audit: 1 new rows are from another time than the trial"),
        ("the two stand the other way round", f"UPDATE audit SET id = id + 9 WHERE id = {own}", "OTHER audit: the two lines of `update back` do not stand last"),
        ("something was done after it", "UPDATE audit SET id = id + 9 WHERE id = 3", "OTHER audit: the two lines of `update back` do not stand last"),
        ("the owner wanted it after it was refused", f"UPDATE audit SET at = at - 1 WHERE id = {its}", "OTHER audit: the two lines of `update back` do not stand last"),
        ("a row more", "INSERT INTO updates SELECT 2, mode, dice, next, failures, asked, answered, problem, seen, found, stuck, ready, since, wish FROM updates", "OTHER updates: 2 rows are new, and it has to be 1"),
        ("no row", "DELETE FROM updates", "OTHER updates: 0 rows are new, and it has to be 1"),
        ("it asks again a second too soon", f"UPDATE updates SET next = 3599 + (SELECT at FROM audit WHERE id = {its})", "OTHER updates: 1 rows have another next"),
        ("it asks again a second too late", f"UPDATE updates SET next = 4050 + (SELECT at FROM audit WHERE id = {its})", "OTHER updates: 1 rows have another next"),
        ("it asks again as soon as it can", f"UPDATE updates SET next = 3600 + (SELECT at FROM audit WHERE id = {its})", " PASS letters counted"),
        ("it asks again as late as it can", f"UPDATE updates SET next = 4049 + (SELECT at FROM audit WHERE id = {its})", " PASS letters counted"),
        ("a message", "UPDATE messages SET flagged = 1 WHERE id = 2", "OTHER messages: 1 rows have another flagged"),
        ("the text of a message", "UPDATE raw SET data = CAST(data || x'0a' AS BLOB) WHERE id = 2", "NOT KNOWN the message second"),
        ("a draft", "UPDATE drafts SET body = 'Text' WHERE subject = 'newdraft'", "LOST the draft newdraft"),
        ("a setting", "UPDATE signs SET text = 'Other'", "OTHER signs: 1 rows have another text"),
        *((f"another {c}", f"UPDATE updates SET {c} = {to}", f"OTHER updates: 1 rows have another {c}") for c, to in (
            ("id", "2"), ("mode", "'tell'"), ("dice", "5"), ("failures", "2"), ("asked", "1"), ("answered", "5"), ("problem", "problem || '.'"), ("seen", "'0.1.6'"), ("found", "'x'"), ("stuck", "'x'"), ("ready", "'0.1.6'"), ("since", "5"), ("wish", "'back'"))),
    ):
        bad, changed = spoil(top, way, sql)
        said = ask(top, bad, "v013", gave)
        # A time that is a second before can also be before the trial, and then that is said too.
        check(changed == 1 and right in said and (" PASS " in right or " FAIL letters counted" in said), f"it is not found after `update back`: {what}", (changed, said))
    for what, path, rule, right in (
        ("nobody gave it", way, gave.replace(",update-back=1", ""), "OTHER updates: 1 rows are new, and it has to be 0"),
        ("nobody gave it, and it is in the log", way, gave.replace(",update-back=1", ""), "OTHER audit: 1 rows are new for update-back, and the trial gave 0"),
        ("it left nothing", quiet, gave, "OTHER updates: 0 rows are new, and it has to be 1"),
        ("it left nothing in the log", quiet, gave, "OTHER audit: 0 rows are new for update-back, and 1 have to be there"),
        ("it was not given, and left nothing", quiet, before, " PASS letters counted"),
        ("it may have been given", way, gave.replace("update-back=1", "update-back=0-1"), "BROKEN letters counted letters: // this trial does not know"),
        ("it was given two times", way, gave.replace("update-back=1", "update-back=2"), "BROKEN letters counted letters: // this trial does not know"),
        ("it was given to a copy that is used again", way, gave.replace("same", "back", 1), "BROKEN letters counted letters: // this trial does not know"),
    ):
        said = ask(top, path, "v013", rule)
        check(right in said, f"`update back`: {what}", said)
    held(top, s, "a store that has gone back", "back")
    check("FAIL" in ask(top, s.db, "v013", "same"), "a store that has gone back is not the same", r.stderr)
    for sql, right in ("UPDATE drafts SET gone = 1 WHERE id = 2", "LOST the draft queued"), ("UPDATE accounts SET name = 'x'", "OTHER accounts: 1 rows have another name"), ("DELETE FROM notices", "OTHER notices: 0 rows are new, and it has to be 1"), \
            ("UPDATE updates SET mode = ''", "OTHER updates: 1 rows have another mode"), ("UPDATE updates SET wish = 'back'", "OTHER updates: 1 rows have another wish"), ("UPDATE updates SET next = 5", "OTHER updates: 1 rows have another next"), \
            ("DELETE FROM audit WHERE action = 'undo-update'", "OTHER audit: 0 rows are new for undo-update, and 1 have to be there"), ("UPDATE audit SET at = 9 WHERE action = 'undo-update'", "OTHER audit: 1 new rows are from another time than the trial"):
        bad = os.path.join(top, "bad.db")
        shutil.copyfile(s.db, bad)
        db = sqlite3.connect(bad)
        db.execute(sql)
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.close()
        said = ask(top, bad, "v013", s.rule("back"))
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
            for sql, right in ("UPDATE signs SET name = 'x'", "OTHER signs: 1 rows have another name"), ("UPDATE sign_count SET last = 5", "OTHER sign_count: it is not the number of the last signature"), ("INSERT INTO sign_pictures VALUES (1, 'x', 'there', 1, 1, x'00')", "OTHER sign_pictures: 1 rows are new"), \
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
            for what, (sql, right) in SCHEMA.items():
                bad, _ = spoil(top, s.db, sql)
                said = ask(top, bad, "v013", s.rule())
                check(right in said, f"it is not found in the schema of 0.1.6: {what}", said)
    for v in "v010", "v011", "v012":
        s = Store(at, v, "v016")
        s.run("list")
        held(top, s, f"{v} that is spoiled, before it is")
        for what, (sql, right) in FILLED.items():
            if v != "v010" and " files" in sql:
                continue
            bad, changed = spoil(top, s.db, sql)
            said = ask(top, bad, v, s.rule())
            check(changed and right in said, f"it is not found in what the steps make of {v}: {what}", said)

    # The log: each command that ended well has its line, with its time and its account. One that was ended can have it or not.
    s = Store(at, "v013", "v013")
    for words in ["list"], ["list"], ["drafts"]:
        s.run(*words)
    good, now = s.rule(), int(time.time())
    held(top, s, "three commands")
    for what, sql, rule, right in (
        ("a line is missing", "DELETE FROM audit WHERE id = 3", good, "OTHER audit: 1 rows are new for list, and 2 have to be there"),
        ("a line is from long ago", "UPDATE audit SET at = -99 WHERE id = 4", good, "OTHER audit: 1 new rows are from another time than the trial"),
        ("a line is from a minute before", f"UPDATE audit SET at = {s.since - 60} WHERE id = 4", good, "OTHER audit: 1 new rows are from another time than the trial"),
        ("a line is from a minute after", f"UPDATE audit SET at = {now + 60} WHERE id = 4", good, "OTHER audit: 1 new rows are from another time than the trial"),
        ("a line has another account", "UPDATE audit SET account = 77 WHERE id = 5", good, "OTHER audit: 1 new rows have another account than that of the command"),
        ("a line has no account", "UPDATE audit SET account = 0 WHERE id = 5", good, "OTHER audit: 1 new rows have another account than that of the command"),
        ("one that was ended has its line", "UPDATE audit SET at = at", good.replace("list=2", "list=1-2"), " PASS letters counted"),
        ("one that was ended has no line", "DELETE FROM audit WHERE id = 3", good.replace("list=2", "list=1-2"), " PASS letters counted"),
        ("one that was ended has no line, and nor has one that was not", "DELETE FROM audit WHERE id < 5 AND id > 2", good.replace("list=2", "list=1-2"), "OTHER audit: 0 rows are new for list, and 1 have to be there"),
        ("nobody says when it was", "UPDATE audit SET at = at", good.split(" since:")[0], "BROKEN letters counted letters: // nobody says when the commands were given"),
    ):
        bad, changed = spoil(top, s.db, sql)
        said = ask(top, bad, "v013", rule)
        check(changed > 0 and right in said, f"the log: {what}", said)

    # A store that cannot be read is the fault of its own case, and what stands beside it in the list is looked at all the same.
    s = Store(at, "v013", "v013")
    beside = "\t".join(["week", "week", "{}", "-", "v013", "same"]) + "\n"
    with open(s.db, "rb") as f:
        whole = hashlib.sha256(f.read()).hexdigest()
    bad, _ = spoil(top, s.db, "DROP TABLE raw")
    no_raw = bad
    for what, line, right in (
        ("it is empty", beside.format("-"), r"FAIL week counted week: 1 wrong // LOST all of it: the store is empty"),
        ("it has no mail", None, r"FAIL letters counted letters: 1 wrong // DAMAGED: SQLite cannot read it: no such table: raw"),
        ("its line has no end", "week\tweek\n", r"BROKEN a line in the list of the stores is not whole"),
        ("nobody knows what it was", beside.format(whole).replace("v013", "v019"), r"BROKEN week counted week: // .* // it is a FileNotFoundError"),
        ("its disk is not there", beside.format("@SLOW:data/mail.db"), r"BROKEN week counted week: // the store is not there // it is a FileNotFoundError"),
    ):
        said = ask(top, s.db if line else no_raw, "v013", "same", *([line, beside.format(whole).replace("week", "damaged")] if line else ["", beside.format("-")]), whole="v019" not in (line or ""))
        check(re.search(right, said) and (not line or " PASS letters counted" in said and " PASS damaged counted" in said), f"one store that cannot be read, and two that can: {what}", said)
    # Zeros are what is left of a line that was lost. Then nothing in the list counts, and what is wrong in the others is said all the same.
    whole_line = beside.format(whole)
    for what, line, after in ("a line of zeros", "\0" * 90 + "\n", ""), ("zeros before a whole line", "\0" * 90 + whole_line, ""), ("zeros at the end", "", "\0" * 90), ("zeros in a line", "x\0y\n", ""):
        said = ask(top, s.db, "v013", "same", line, after)
        check("BROKEN there are zeros in the list of the stores" in said and " PASS " not in said, f"the list has zeros: {what}", said)
        said = ask(top, no_raw, "v013", "same", line.replace(whole, "-"), after)
        check("BROKEN there are zeros in the list of the stores" in said and "FAIL letters counted" in said and " PASS " not in said, f"the list has zeros, and a store is spoiled: {what}", said)
    # What is wrong with the store itself is a fault of the program, also when SQLite can read it and nobody can count with it. What is wrong with this computer is not.
    for what, sql, rule, right in (
        ("a time is a word", "UPDATE audit SET at = 'soon' WHERE id = 3", good, r"DAMAGED: something in the store is of another kind than it has to be // it is a ValueError"),
        ("a column has another name", "ALTER TABLE raw RENAME COLUMN data TO other", good, r"DAMAGED: something in the store is of another kind than it has to be // it is a ValueError"),
        ("a column that is read is gone", "ALTER TABLE drafts RENAME COLUMN recipients TO other", good, r"DAMAGED: SQLite cannot read it"),
    ):
        s = Store(at, "v013", "v013")
        for words in ["list"], ["list"], ["drafts"]:
            s.run(*words)
        bad, _ = spoil(top, s.db, sql)
        said = ask(top, bad, "v013", s.rule())
        check(re.search("FAIL letters counted letters: .*" + right, said) and "BROKEN" not in said, f"it is the store: {what}", said)
    slow = os.path.join(top, "slow", "data")
    s = Store(at, "v010-kill-log", "v010")
    for what, right in ("a folder", "unable to open database file"), ("full", "(?:disk I/O error|database or disk is full|unable to open database file)"):
        shutil.rmtree(slow, ignore_errors=True)
        os.makedirs(os.path.join(slow, "mail.db") if what == "a folder" else slow)
        if what == "full":
            shutil.copyfile(s.db, os.path.join(slow, "mail.db"))
            shutil.copyfile(s.db + "-wal", os.path.join(slow, "mail.db-wal"))
        line = "\t".join(["week", "week", "@SLOW:data/mail.db", "-", "v010-kill-log", "same"]) + "\n"
        with open(os.path.join(top, "empty.db"), "wb"):
            pass
        said = ask(top, os.path.join(top, "empty.db"), "v013", "same", line, slow=os.path.dirname(slow), small=what == "full")
        check(re.search(r"BROKEN week counted week: // SQLite could not read it here: " + right + " // it is a OperationalError", said) and "FAIL week" not in said, f"it is this computer: {what}", said)
    s = Store(at, "v013", "v013")
    # An index that is not what the table says. SQLite looks for that only with integrity_check.
    with open(s.db, "rb") as f:
        data = bytearray(f.read())
    db = sqlite3.connect(s.db)
    (page,), (size,) = db.execute("SELECT rootpage FROM sqlite_master WHERE name = 'files_size'").fetchone(), db.execute("PRAGMA page_size").fetchone()
    db.close()
    # The only entry: three bytes of header, for a number of one byte and the row 1, and then the size, which is 5.
    end = (page - 1) * size + data[(page - 1) * size:page * size].rindex(b"\x03\x01\x09\x05")
    data[end + 3] = 6
    bad = os.path.join(top, "index.db")
    with open(bad, "wb") as f:
        f.write(data)
    said = ask(top, bad, "v013", "same")
    check("FAIL letters counted" in said and "DAMAGED: SQLite finds a fault in the store" in said, "an index that lacks a row", said)
    # When much is wrong, it is said how much.
    bad, _ = spoil(top, s.db, ";;".join(["DELETE FROM messages", "DELETE FROM drafts", "DELETE FROM posts", "DELETE FROM signs", "DELETE FROM undos", "DELETE FROM draft_undos"]))
    said = ask(top, bad, "v013", "same")
    many = re.search(r"FAIL letters counted letters: ([0-9]+) wrong // (.*)", said)
    check(many and int(many[1]) > 9 and len(many[2].split(" // ")) == int(many[1]), "all that is wrong is said", said)
# The bytes after a refusal by hand. 0.1.0 and 0.1.1 leave a log, and the others do not.
with tempfile.TemporaryDirectory() as top:
    def sum_of(path):
        if not os.path.exists(path) or not os.path.getsize(path):
            return "-"
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    for v in "v010", "v011", "v012", "v013":
        for how in "as it is", "writes", "touches", "a byte", "longer", "the log stays":
            at = os.path.join(top, v + how.replace(" ", ""))
            s = Store(at, v + "-kill", v)
            s.run("list")
            was = [sum_of(s.db), sum_of(s.db + "-wal")]
            check((was[1] != "-") == (v in ("v010", "v011")), f"{v} leaves a log only when it is an old one", was)
            for x, name in (s.db, was[0]), (s.db + "-wal", was[1]):
                if name != "-":
                    shutil.copyfile(x, os.path.join(top, name))
            with open(os.path.join(at, ".free"), "w") as f:
                f.write("1000")
            env = dict(os.environ, GUEST_HOME=at, FAKE_PAUSE="0", FAKE_FAULT=how if how in ("writes", "touches") else "")
            r = subprocess.run([sys.executable, "-I", os.path.join(files, "v016", "mail.exe"), "--store", s.db, "list"], capture_output=True, text=True, env=env)
            check(r.returncode != 0 and "Nothing was changed" in r.stderr, f"{v} is refused, {how}", r.stderr)
            if how == "a byte":
                with open(s.db, "r+b") as f:
                    f.seek(70)
                    f.write(b"\x01")
            if how == "longer":
                with open(s.db, "ab") as f:
                    f.write(bytes(4096))
            # One line more is let through on purpose, so that only the bytes can say it.
            rule = f"same emptied:{was[0]}:{was[1]} calls:list=1-2 since:{s.since}-{int(time.time())}"
            log = b"x" * 40 if how == "the log stays" else b""
            said = ask(top, s.db, s.name, rule, gives=[os.path.join(top, x) for x in was if x != "-"], log=log)
            if how == "as it is":
                check(re.search(r"^[\d:]+ PASS letters counted, 1 times$", said, re.M), f"{v}: the bytes are what SQLite makes", said)
            else:
                right = {"writes": r"1 wrong // BYTES: \d+ pages are another than", "touches": r"BYTES: 1 pages are another than when SQLite writes the log in the store: 1\b", "a byte": r"BYTES: 1 pages .*: 1\b",
                         "longer": r"BYTES: the store has \d+ bytes, and it has to have \d+", "the log stays": "BYTES: the log is not empty"}[how]
                check(re.search("FAIL letters counted letters: .*" + right, said), f"{v}: other bytes are found, {how}", said)
    # With room, the second copy is the store with its log in it.
    for v in "v010", "v011", "v012", "v013":
        for how in "", "flip", "nolog":
            at = os.path.join(top, v + "copy" + how)
            s = Store(at, v + "-kill", v)
            s.run("list")
            was, rule = [sum_of(s.db), sum_of(s.db + "-wal")], s.rule()
            for x, name in (s.db, was[0]), (s.db + "-wal", was[1]):
                if name != "-":
                    shutil.copyfile(x, os.path.join(top, name))
            env = dict(os.environ, GUEST_HOME=at, FAKE_PAUSE="0", FAKE_FAULT=how)
            r = subprocess.run([sys.executable, "-I", os.path.join(files, "v016", "mail.exe"), "--store", s.db, "list"], capture_output=True, text=True, env=env)
            made = [os.path.join(at, x) for x in os.listdir(at) if re.fullmatch(r"mail\.db\.original-[0-9a-f]{16}", x)]
            if not check(r.returncode == 0 and len(made) == 1 and made[0].endswith(sum_of(made[0])[:16]), f"{v}: there is one second copy with its right name, {how}", (r.stderr, made)):
                continue
            said = ask(top, made[0], s.name, rule.replace("same", f"same emptied:{was[0]}:{was[1]}", 1), gives=[os.path.join(top, x) for x in was if x != "-"])
            # Without a log there is nothing to forget.
            if how == "flip" or how == "nolog" and was[1] != "-":
                check(re.search(r"FAIL letters counted letters: \d+ wrong // BYTES: \d+ pages are another", said), f"{v}: a second copy that is wrong is found, {how}", said)
            else:
                check(re.search(r"^[\d:]+ PASS letters counted, 1 times$", said, re.M), f"{v}: the second copy is the store with its log, {how}", said)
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
