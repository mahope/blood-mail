#!/usr/bin/python3 -I
"""NOT the program. It behaves as mail does from the outside, for the rehearsal on Linux, so that the scripts of the trial can be tried.

It reads which version it is from the file `version` beside it. The steps of an update are the ones of docs/adr/0011-updates.md, as it is in 0.1.6, in the same
order and with the same names of files, with a short pause at each. The older versions start the newer one, count its starts, and put the
store back, as they do. Its stores are those of rehearse/stores.py.

A disk with a file `.speed` is as slow as that says, if it is not 0. FAKE_PROVING is how many seconds a version on trial gets, instead of 900.

FAKE_SAYS puts a marked link and a marked secret in what every version says: `answer`, `stderr` or `json`. With `fault` and `notjson` they are in what
the two faults with these names say. FAKE_WHERE is a word that the path of the store has to have for standstill.

FAKE_FAULT makes the new version wrong in one way: lost, quiet, twice, missing, half, nocopy, noask, never, hang, hangday, standstill, fault, notjson. With noempty it is right, but
the moment when its log is emptied cannot be seen from outside. With flag, forget, gist and seven all of the mail is there, and something else in the store is not as it has to be.
With waits it does nothing that can be seen for half a second. With touches it changes a byte of the store when it is installed by hand and refuses, and with writes
a line of its log. By hand too, flip gives the second copy one other byte, and nolog makes it without what was in the log.
With tried-flip and tried-nolog the version on trial does the same, to both of its copies.
With early it gives up at once when somebody has the log open, and has not touched anything.
With greedy it asks for one copy more than it needs, and with reuse it does not have the known fault P3: it uses a second copy that nobody noted.
With scratch it changes one byte of such a copy when it refuses, and with taken something else fills the disk before it asks for room.
With unreadable and dear a copy that nobody noted makes it refuse too, but not as the known fault does: it says that it cannot read the mail, or asks for ten copies more.
A disk with a file `.size` is as large as that says, so that a copy takes room as it does on a real one. Without it there is always room.
"""
import datetime
import email
import hashlib
import json
import os
import random
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(sys.argv[0]))
ME = open(os.path.join(HERE, "version")).read().strip()
FORMAT = {"0.1.0": 14, "0.1.1": 15, "0.1.2": 15, "0.1.3": 17, "0.1.6": 18}
NEW = "0.1.6"
FAULT = os.environ.get("FAKE_FAULT", "") if ME == NEW else ""
STARTED = os.environ.get("FAKE_STARTED", "")
SAYS = os.environ.get("FAKE_SAYS", "")
MARK = "https://files.example.test/draft?sig=MARKED-LINK&token=MARKED-SECRET"
SPARE = 67108864
# The steps of store/schema.blood, word for word: content.py sees that. FILL is what the program itself does after them. rehearse/stores.py takes both from here.
STEPS = {
    15: """
        CREATE TABLE draft_files(id INTEGER PRIMARY KEY, draft INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, size INTEGER NOT NULL, data BLOB NOT NULL);
        CREATE INDEX draft_files_draft ON draft_files(draft);
        ALTER TABLE drafts ADD COLUMN files TEXT NOT NULL DEFAULT '';
        ALTER TABLE draft_undos ADD COLUMN files TEXT NOT NULL DEFAULT '';
        ALTER TABLE servers ADD COLUMN largest INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE outlets ADD COLUMN largest INTEGER NOT NULL DEFAULT 0;
        CREATE TABLE files(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, sort INTEGER NOT NULL, size INTEGER NOT NULL, layout INTEGER NOT NULL, hash INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL);
        CREATE INDEX files_hash ON files(hash);
        CREATE INDEX files_sort ON files(sort, layout);
        CREATE INDEX files_size ON files(size);
    """,
    16: """
        CREATE TABLE snoozes(thread INTEGER PRIMARY KEY, account INTEGER NOT NULL, until INTEGER NOT NULL, why TEXT NOT NULL, place INTEGER NOT NULL, at INTEGER NOT NULL);
        CREATE TABLE snooze_undos(id INTEGER PRIMARY KEY, undo INTEGER NOT NULL, thread INTEGER NOT NULL, account INTEGER NOT NULL, before TEXT NOT NULL, after TEXT NOT NULL);
        CREATE INDEX snooze_undos_undo ON snooze_undos(undo);
        CREATE INDEX snooze_undos_thread ON snooze_undos(thread);
        ALTER TABLE posts ADD COLUMN at INTEGER NOT NULL DEFAULT 0;
        CREATE TABLE letters(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, turn TEXT NOT NULL, done INTEGER NOT NULL, whom TEXT NOT NULL, told INTEGER NOT NULL);
        CREATE TABLE letter_undos(id INTEGER PRIMARY KEY, undo INTEGER NOT NULL, message INTEGER NOT NULL, thread INTEGER NOT NULL, account INTEGER NOT NULL, was INTEGER NOT NULL);
        CREATE INDEX letter_undos_undo ON letter_undos(undo);
        CREATE TABLE watches(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, message_id TEXT NOT NULL, since INTEGER NOT NULL, due INTEGER NOT NULL);
        ALTER TABLE drafts ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE draft_undos ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE posts ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
    """,
    17: "",
    18: """
        CREATE TABLE sign_pictures(id INTEGER PRIMARY KEY, address TEXT NOT NULL, state TEXT NOT NULL, begun INTEGER NOT NULL, came INTEGER NOT NULL, data BLOB NOT NULL);
        CREATE TABLE sign_count(id INTEGER PRIMARY KEY, last INTEGER NOT NULL);
        INSERT INTO sign_count(id, last) SELECT 1, coalesce(max(id), 0) FROM signs;
        ALTER TABLE signs ADD COLUMN name TEXT NOT NULL DEFAULT '';
        ALTER TABLE sign_uses ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE drafts ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE draft_undos ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
    """,
}
FILL = {
    15: """INSERT INTO files(account, sort, size, layout, hash, name, kind) SELECT 1, 1, 5, 0, id, 'file.bin', 'application/octet-stream' FROM messages WHERE subject = 'second'""",
    16: """INSERT INTO letters(id, account, turn, done, whom, told) SELECT id, 1, 'asks', 0, '', 0 FROM messages""",
    17: """UPDATE messages SET preview = 'Hello from ' || subject""",
}
WEEK = 7 * 86400


def rest():
    time.sleep(float(os.environ.get("FAKE_PAUSE", "0.04")))


def out(text, code=0):
    print(text, flush=True)
    return code


def bad(text, code=1):
    print(text, file=sys.stderr, flush=True)
    return code


def mark(where, other=""):
    """The marked text when it is asked for here. The file shows that it was said, or the trial of it would show nothing."""
    if SAYS != where:
        return other
    open(os.path.join(os.environ["GUEST_HOME"], "marked"), "w").close()
    return MARK


# ---- files, with somebody else who holds one of them

def held(*paths):
    """Whether another program has one of them open, also by another name of the same file."""
    for path in paths:
        folder = os.path.dirname(path)
        for name in os.listdir(folder):
            other = os.path.join(folder, name.removesuffix(".held"))
            if name.endswith(".held") and (other == path or os.path.exists(other) and os.path.exists(path) and os.path.samefile(other, path)):
                return True
    return False


def rename(a, b):
    """As on Windows: a file that another program has open cannot be renamed or replaced. It tries for a second."""
    for n in range(5):
        if not held(a, b):
            os.rename(a, b)
            return True
        time.sleep(0.2)
    return False


def remove(path):
    if os.path.exists(path) and not held(path):
        os.remove(path)


def size(path):
    return os.path.getsize(path) if os.path.exists(path) else 0


def sum_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def look(path):
    """The format, 0 for something that is no store, and -1 for nothing."""
    if not os.path.exists(path):
        return -1
    with open(path, "rb") as f:
        head = f.read(100)
    if len(head) < 100 or not head.startswith(b"SQLite format 3\0"):
        return 0
    return int.from_bytes(head[60:64], "big")


def disk(path):
    """What the rehearsal says about the disk: how much is free, and whether a file can have two names."""
    free, names, at = 10**12, True, os.path.dirname(path)
    while at != "/":
        if os.path.exists(os.path.join(at, ".size")):
            # A file with two names takes its room once.
            files = {x.st_ino: x.st_size for d, _, ff in os.walk(at) for f in ff if not f.startswith(".") for x in [os.stat(os.path.join(d, f))]}
            free = int(open(os.path.join(at, ".size")).read()) - sum(files.values())
        if os.path.exists(os.path.join(at, ".free")):
            free = int(open(os.path.join(at, ".free")).read())
        if os.path.basename(at) == "EXFAT":
            names = False
        at = os.path.dirname(at)
    return free, names


# ---- which version is used, and whether it is on trial

class State:
    def __init__(self, folder):
        self.path = os.path.join(folder, "versions", "state")
        self.now, self.format, self.before, self.trial, self.lead, self.lines = "", 0, "", None, "mail", []
        if not os.path.exists(self.path):
            return
        for line in open(self.path).read().splitlines()[1:]:
            word, _, more = line.partition(" ")
            if word == "now":
                self.now = more
            elif word == "before":
                number, _, self.before = more.partition(" ")
                self.format = int(number)
            elif word == "trial":
                number, self.lead = more.split(" ")
                self.trial = int(number)
            elif word != "end":
                self.lines.append(line)

    def has(self, word):
        return [x.split(" ", 1)[1] for x in self.lines if x.startswith(word + " ")]

    def drop(self, word):
        self.lines = [x for x in self.lines if not x.startswith(word + " ")]

    def save(self):
        text = f"mail versions 1\nnow {self.now}\nbefore {self.format} {self.before}\n"
        if self.trial is not None:
            text += f"trial {self.trial} {self.lead}\n"
        with open(self.path + ".new", "w") as f:
            f.write(text + "".join(x + "\n" for x in self.lines) + "end\n")
        return rename(self.path + ".new", self.path)

    def give_up(self, version):
        self.now, self.trial = self.before, None
        self.drop("copy")
        self.lines.append("bad " + version)

    def refuse(self, why):
        """The version on trial gives itself up and writes down why. Only the window clears that, so it is still there after a command."""
        self.give_up(ME)
        self.drop("note")
        self.lines.append(f"note back {ME} {why}. {ME}")
        self.save()
        return bad(f"{ME} {why}", 77)


def is_approved(folder, version):
    """The text has the sum of the program in it, and stands for the signature too."""
    try:
        return open(os.path.join(folder, "update.txt")).read().strip() == sum_of(os.path.join(folder, "mail.exe"))
    except FileNotFoundError:
        return False


def start(root, version, trial):
    env = dict(os.environ, FAKE_STARTED="trial" if trial else "yes", FAKE_ROOT=root)
    try:
        return subprocess.run([os.path.join(root, "versions", version, "mail.exe"), *sys.argv[1:]], env=env, timeout=int(os.environ.get("FAKE_PROVING", "900")) if trial else None).returncode
    except subprocess.TimeoutExpired:
        return 1


def put_back(state, store):
    """The copy takes the place of a store that is too new or cannot be read."""
    now, copy = look(store), store + ".before"
    if not os.path.exists(copy):
        state.drop("restore")
        return
    if 0 < now <= state.format:
        remove(copy)
        state.drop("restore")
        return
    if now == 0:
        for end in "", "-wal":
            if os.path.exists(store + end):
                rename(store + end, store + ".damaged" + end)
    if rename(copy, store):
        for end in "-wal", "-shm":
            remove(store + end)
        state.drop("restore")
    elif not state.has("restore"):
        state.lines.append(f"restore {state.format} {store}")


def launch(store):
    """What an installed version does before anything else. None when it is to do the work itself."""
    while True:
        s = State(HERE)
        if s.has("restore"):
            put_back(s, store)
            s.save()
        if not s.now or s.now == ME:
            return None
        if s.trial is None:
            return start(HERE, s.now, False)
        if any(not os.path.exists(c + ".before") for c in s.has("copy")):
            # A copy that was noted and is gone has its last name, so the version had worked, and was ended before that was written down.
            s.trial = None
            s.drop("copy")
            if not s.save():
                return None
            continue
        version, older = s.now, (lambda: start(HERE, s.before, False) if s.before else None)
        if s.trial >= 2:
            copied = s.has("copy")
            s.give_up(version)
            if copied:
                put_back(s, store)
            if not s.save():
                return older()
            continue
        s.trial += 1
        if not s.save():
            # What cannot be written down is not tried.
            return older()
        if not is_approved(os.path.join(HERE, "versions", version), version):
            s.give_up(version)
            s.save()
            return older()
        code = start(HERE, version, True)
        if code == 0:
            return 0
        if code == 77:
            return older()


# ---- an update, step by step

def needs(length, copies):
    copies += FAULT == "greedy"
    return length * copies + length // 5 + SPARE


def gigabytes(n):
    """Rounded up, as the program does."""
    tenths = (n + 99_999_999) // 100_000_000
    return f"{tenths // 10}.{tenths % 10}"


def copy_file(a, b):
    speed = os.path.join(os.path.dirname(os.path.dirname(a)), ".speed")
    speed = int(open(speed).read()) if os.path.exists(speed) else 0
    slow = size(a) / (speed * 250000) if speed else 0
    with open(a, "rb") as f, open(b, "wb") as t:
        data = f.read()
        t.write(data[: len(data) // 2])
        t.flush()
        rest()
        time.sleep(slow)
        t.write(data[len(data) // 2:])
    rest()


def migrate(path):
    db = sqlite3.connect(path, isolation_level=None)
    have = db.execute("PRAGMA user_version").fetchone()[0]
    db.execute("PRAGMA wal_autocheckpoint = 0")
    db.execute("BEGIN")
    for step in range(have + 1, FORMAT[ME] + 1):
        for line in STEPS[step].split(";\n") + [FILL.get(step, "")]:
            db.execute(line)
    if FAULT == "flag":
        db.execute("UPDATE messages SET flagged = 1 WHERE subject = 'second'")
    # Only something that has the right preview, file and letter of each message can see these.
    if FAULT == "gist":
        db.execute("UPDATE messages SET preview = 'Hello' WHERE subject = 'second'")
    if FAULT == "seven":
        db.execute("PRAGMA writable_schema = ON")
        db.execute("UPDATE sqlite_master SET sql = replace(sql, 'sign INTEGER NOT NULL DEFAULT 0', 'sign INTEGER NOT NULL DEFAULT 7') WHERE name = 'drafts'")
    if FAULT == "forget":
        db.execute("DELETE FROM audit WHERE id = 1")
    if FAULT == "lost":
        db.execute("DELETE FROM messages WHERE subject = 'second'")
    # Only the count can see this one.
    if FAULT == "quiet":
        db.execute("UPDATE raw SET data = CAST(data || x'0a' AS BLOB) WHERE id = (SELECT min(id) FROM raw)")
    if FAULT == "twice":
        db.execute("INSERT INTO raw(id, data) SELECT 900, data FROM raw WHERE id = 1")
        db.execute("INSERT INTO messages(id, subject, preview) SELECT 900, subject, preview FROM messages WHERE id = 1")
        db.execute("INSERT INTO placed(message) VALUES (900)")
    db.execute(f"PRAGMA user_version = {FORMAT[ME]}")
    db.execute("COMMIT")
    rest()
    # The store itself has the new format now, and its log is still there. It is emptied after that.
    db.execute("PRAGMA wal_checkpoint(FULL)")
    rest()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()


def empty_log(store):
    db = sqlite3.connect(store)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()
    # SQLite removes it when it is done, and cannot on Windows when somebody has it open. Then it stays, with nothing in it.
    if held(store + "-wal"):
        open(store + "-wal", "ab").close()


NOLOG = []


def read_second(store):
    """The sum of the second copy that a start before this one has made, or nothing. The store can have changed since, and that is seen later."""
    note = store + ".original.sum"
    if not os.path.exists(note):
        if FAULT == "reuse" and os.path.exists(store):
            s = sum_of(store)
            return s if os.path.exists(f"{store}.original-{s[:16]}") else ""
        return ""
    s, _, length = open(note).read().partition(" ")
    path = f"{store}.original-{s[:16]}"
    return s if os.path.exists(path) and f"{size(path)}" == length == f"{size(store)}" else ""


def second(store, trial=True):
    note = store + ".original.sum"
    copy_file(store, store + ".original.new")
    if FAULT == ("tried-flip" if trial else "flip"):
        with open(store + ".original.new", "r+b") as f:
            f.seek(70)
            f.write(b"\x01")
    if FAULT == ("tried-nolog" if trial else "nolog"):
        with open(store + ".original.new", "wb") as f:
            f.write(NOLOG[0])
    s = sum_of(store + ".original.new")
    os.rename(store + ".original.new", f"{store}.original-{s[:16]}")
    with open(note, "w") as f:
        f.write(f"{s} {size(store)}")
    rest()


def no_room(store, most, free):
    """Nothing when there is room. Otherwise what is half done goes, and this is said."""
    if free >= most:
        return ""
    for end in ".original.new", ".before.new", ".next", ".next-wal", ".next-shm", ".next.lock":
        remove(store + end)
    return f"there is no room to copy the mail first, or it cannot be seen how much there is. It needs {most // 1000000 + 1} MB. Nothing was changed"


def change(store, trial, state):
    """Changes a copy, and puts it in the place of the store in one step. Gives why it could not, or nothing."""
    free, two_names = disk(store)
    before = store + ".before"
    # What a start before this one left half done goes when the log has been emptied, also when the second copy of that start is used again.
    for end in ".before.new", ".next", ".next-wal", ".next-shm", ".next-journal", ".next.lock", ".original.new":
        if FAULT != "noempty" or end != ".original.new":
            remove(store + end)
    used = read_second(store)
    # A copy that is noted stays: one that is noted and gone means that the new version has worked.
    to_note = trial and not state.has("copy")
    third = 1 if to_note and not two_names else 0
    if why := no_room(store, needs(size(store), (1 if used else 2) + third), free):
        return why
    if to_note and two_names:
        # Another name of the store, from the beginning. It takes no room.
        os.link(store, before + ".new")
    if FAULT != "nocopy" and not used:
        second(store, trial)
    # With noempty this file hides that the log is empty, so it stays until there is a second copy.
    remove(store + ".original.new")
    following = store + ".next"
    copy_file(store, following)
    if used and sum_of(following) != used:
        # The version before was used since. That copy is whole, but old, so there has to be one more, and .next has taken room already.
        why = no_room(store, needs(size(store), 1 + third), free - size(following)) if FAULT != "noask" else ""
        if why:
            return why
        second(store)
    if FAULT == "never":
        # The step `changing` cannot be seen from outside.
        shutil.copyfile(following, store + ".elsewhere")
        migrate(store + ".elsewhere")
        os.rename(store + ".elsewhere", following)
    else:
        for end in "-wal", "-shm", ".lock":
            open(following + end, "wb").close()
        # For a moment there is a log with nothing in it, and nothing is changed yet.
        for _ in range(3):
            rest()
        migrate(following)
        os.remove(following + ".lock")
    rest()
    if to_note:
        remove(before)
        if not two_names:
            copy_file(store, before + ".new")
        if FAULT in ("tried-flip", "tried-nolog"):
            # Both copies are wrong in the same way, so the guest cannot see it: only the host knows the bytes.
            remove(before + ".new")
            copy_file(originals(store)[0], before + ".new")
        if not rename(before + ".new", before):
            return "the copy could not have its name"
        rest()
        state.lines.append("copy " + store)
        if not state.save():
            return "it could not be noted that there is a copy"
        rest()
    if FAULT == "missing":
        os.remove(store)
        time.sleep(0.3)
    if FAULT == "half":
        with open(following, "rb") as f, open(store, "r+b") as t:
            data = f.read()
            t.write(data[: len(data) // 2])
            t.flush()
            time.sleep(0.3)
            t.write(data[len(data) // 2:])
        os.remove(following)
    elif not rename(following, store):
        remove(following)
        return "the changed copy could not take the place of the store"
    rest()
    remove(store + ".original.sum")
    return ""


def prove(store, state):
    kept = store + ".kept"
    if os.path.isdir(kept + ".from"):
        return False
    if os.path.exists(store + ".before"):
        with open(kept + ".from", "w") as f:
            f.write(f"mail copy 1\nnow {state.now}\nbefore {state.before or VERSION_BEFORE.get(state.format, '')}\nmade {int(time.time())}\nend\n")
        if not rename(store + ".before", kept):
            return False
        # The copy has its last name, and the trial is not over yet.
        rest()
    state.trial = None
    state.drop("copy")
    if not state.save():
        return False
    for path in originals(store):
        open(path + ".seen", "w").close()
    return True


VERSION_BEFORE = {14: "0.1.0", 15: "0.1.2", 17: "0.1.3"}


def originals(store):
    folder = os.path.dirname(store)
    return [os.path.join(folder, n) for n in os.listdir(folder) if re.fullmatch(r"mail\.db\.original-[0-9a-f]{16}", n)]


def linked(store):
    """The new version uses no store that is only a link to a file. A link to its folder does no harm."""
    return f"{store} is a link to a file in another place, and a store like that cannot be used" if os.path.islink(store) and FAULT != "link" else ""


def on_trial(store):
    """The number that it ends with when it cannot go on, or None when the store can be used and the trial is over."""
    root = os.environ["FAKE_ROOT"]
    s = State(root)
    if FAULT == "hang":
        time.sleep(3600)
    if FAULT == "standstill" and os.environ.get("FAKE_WHERE", "") in store:
        stand_still()
    if FAULT == "fault":
        return bad("it does not work " + mark("fault"))
    if FAULT == "waits":
        time.sleep(0.5)
    if FAULT == "early" and held(store + "-wal"):
        return bad("the log could not be emptied")
    if why := linked(store):
        return bad(why)
    have, noted = look(store), bool(s.has("copy"))
    if noted and have <= 0:
        return s.refuse("cannot read your mail, and has put nothing in its place. An older copy ends in .before, beside mail.db")
    if 0 < have < FORMAT[ME]:
        length = size(store) + size(store + "-wal")
        for end in ".original.new", ".before.new", ".next", ".next-wal", ".next-shm", ".next.lock":
            remove(store + end)
        if not noted:
            remove(store + ".before")
        free, two_names = disk(store)
        if FAULT == "taken" and free > 0:
            with open(os.path.join(os.path.dirname(os.path.dirname(store)), "other"), "wb") as f:
                f.truncate(free)
            free = 0
        bare = [os.path.basename(x) for x in originals(store)] if not os.path.exists(store + ".original.sum") else []
        if FAULT == "unreadable" and bare:
            return s.refuse(f"cannot read your mail, and has put nothing in its place. An older copy ends in {bare[0][7:]}, beside mail.db")
        most = needs(length, (1 if read_second(store) else 2) + (0 if two_names else 1) + (10 if FAULT == "dear" and bare else 0))
        if ME == NEW and free < most:
            remove(store + ".original.sum")
            if FAULT == "scratch" and bare:
                with open(originals(store)[0], "r+b") as f:
                    f.seek(70)
                    f.write(b"\x01")
            return s.refuse(f"needs {gigabytes(most)} GB of free room to copy your mail first, and {gigabytes(most - free)} GB of it is missing. Make room, and then install it by hand")
        rest()
        if FAULT == "noempty":
            open(store + ".original.new", "wb").close()
        with open(store, "rb") as f:
            NOLOG.append(f.read() if FAULT == "tried-nolog" else b"")
        empty_log(store)
        rest()
        if size(store + "-wal"):
            return bad("the log could not be emptied")
        if why := change(store, True, s):
            return bad(why)
    return None if prove(store, State(root)) else 1


def stand_still():
    """Once: everything in the machine stops, and nothing says so. rehearse/machine.sh leads the group, and is what the host talks to."""
    mark = os.path.join(os.environ["GUEST_HOME"], "stood")
    if os.path.exists(mark):
        return
    open(mark, "w").close()
    group = os.getpgid(0)
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) not in (group, os.getpid()):
            try:
                if os.getpgid(int(name)) == group:
                    os.kill(int(name), signal.SIGSTOP)
            except ProcessLookupError:
                pass
    os.kill(os.getpid(), signal.SIGSTOP)


def tend(store, root):
    """What the new version does each time that it has opened the store: what a trial left half done goes, and the copies after seven days."""
    s = State(root)
    if s.trial is None and not s.has("copy") and not s.has("restore"):
        for end in ".next", ".next-wal", ".next-shm", ".next-journal", ".next.lock", ".original.sum":
            remove(store + end)
        for path in originals(store):
            if not os.path.exists(path + ".seen"):
                open(path + ".seen", "w").close()
    note = store + ".kept.from"
    if os.path.isfile(note) and int(re.search(r"(?m)^made (\d+)", open(note).read())[1]) < time.time() - WEEK:
        remove(store + ".kept")
        remove(note)
    for path in originals(store):
        if os.path.exists(path + ".seen") and os.path.getmtime(path + ".seen") < time.time() - WEEK:
            remove(path)
            remove(path + ".seen")


# ---- what a command does

def log(db, actor, action, account=0, outcome="done"):
    db.execute("INSERT INTO audit(at, actor, action, account, outcome) VALUES (?, ?, ?, ?, ?)", (int(time.time()), actor, action, account, outcome))


def one_of(db):
    """What a command that reads has in the log: the account when there is only one, and else 0."""
    all_of = db.execute("SELECT id FROM accounts").fetchall()
    return all_of[0][0] if len(all_of) == 1 else 0


ACTIONS = {"list": "list-threads", "drafts": "list-drafts", "scheduled": "list-scheduled", "write": "write-draft"}


def set_updates(db, **what):
    """The one row about new versions, as store/updates.blood writes it when nothing was known before."""
    row = dict({"id": 1, "mode": "", "dice": 0, "next": 0, "failures": 0, "asked": 0, "answered": 0, "problem": "", "seen": "", "found": "", "stuck": "", "ready": "", "since": 0, "wish": ""}, **what)
    db.execute(f"INSERT OR REPLACE INTO updates({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def go_back(store, root, words, as_json):
    s, note = State(root), store + ".kept.from"
    if words[2:3] != ["copy"]:
        # actions/perform.blood notes what the owner wants, and then daemon/renew.blood why it cannot be. Both are in the log.
        why = "the version before cannot use the store any more, because it was changed. Mail would be lost"
        if os.path.exists(store + ".kept"):
            why += ". There is a copy from before that. What going back to it means is said by: update back copy"
        db = sqlite3.connect(store)
        log(db, "owner", "undo-update")
        set_updates(db, failures=1, next=int(time.time()) + 3600 + random.randrange(450), problem=why)
        log(db, "program", "undo-update", outcome="failed")
        db.commit()
        db.close()
        return bad("mail: " + why)
    if not os.path.isfile(note) or not os.path.exists(store + ".kept"):
        return bad("there is no copy")
    text = open(note).read()
    before, day = re.search(r"(?m)^before (.*)", text)[1], datetime.date.fromtimestamp(int(re.search(r"(?m)^made (\d+)", text)[1])).isoformat()
    if look(store + ".kept") < FORMAT["0.1.3"]:
        return bad("that copy cannot be used, because it is from before 0.1.3")
    if len(words) < 4:
        return out(json.dumps({"copy": day}) if as_json else f"The copy is from {day}, and from {before}. This is lost: what came later")
    if words[3] != day:
        return bad(f"the copy is from {day}")
    empty_log(store)
    os.rename(store, store + ".replaced-1")
    os.rename(store + ".kept", store)
    remove(note)
    db = sqlite3.connect(store)
    db.execute("UPDATE drafts SET gone = 0, version = version + 1 WHERE id IN (SELECT draft FROM posts)")
    db.execute("UPDATE undos SET done = 1 WHERE id IN (SELECT undo FROM posts)")
    db.execute("INSERT INTO notices(why) SELECT 'this waited' FROM posts")
    db.execute("DELETE FROM posts")
    set_updates(db, mode="tell")
    log(db, "program", "undo-update", outcome="ok")
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()
    s.now = s.before
    s.lines.append("back " + NEW)
    s.save()
    return out(f"{before} is used again")


def work(store, args, trial_code=None):
    as_json = "--json" in args
    words = [a for a in args if a != "--json"]
    if words == ["version"]:
        return out(f"mail {ME}")
    root = os.environ.get("FAKE_ROOT", HERE)
    if words[0] == "update" and (ME != NEW or words[1:2] != ["back"]):
        return out("there is nothing to try")
    have = look(store)
    if have > FORMAT[ME]:
        return bad(f"the mail store was made by a newer version of this program (format {have})")
    if have == 0:
        return bad("the store cannot be read")
    if 0 < have < FORMAT[ME]:
        # Installed by hand, over the mail of an older version.
        with open(store, "rb") as f:
            NOLOG.append(f.read() if FAULT == "nolog" else b"")
        empty_log(store)
        if why := change(store, False, None):
            if FAULT == "touches":
                # Which version of the store its first page is of. No program of ours minds.
                with open(store, "r+b") as f:
                    f.seek(95)
                    f.write(b"\x7f")
            if FAULT == "writes":
                db = sqlite3.connect(store)
                log(db, "owner", ACTIONS.get("list", "list"), one_of(db))
                db.commit()
                db.close()
            return bad(why)
    if ME == NEW:
        tend(store, root)
        if STARTED and words[0] == "update":
            return go_back(store, root, words, as_json)
    db = sqlite3.connect(store)
    if words[0] != "import":
        log(db, "owner", ACTIONS.get(words[0], words[0]), one_of(db))
    if words[0] == "list":
        found = [s for (s,) in db.execute("SELECT subject FROM messages ORDER BY id DESC LIMIT 30")]
        text = json.dumps({"threads": [{"count": 1, "from_message": {"subject": s}} for s in found], "more": mark("json")}) if as_json else "\n".join(found + [mark("answer")])
        # No answer at all, and what Windows says of it has some of it in its own words.
        if as_json and FAULT == "notjson":
            text = '{"' + mark("notjson", "threads") + '": x'
    elif words[0] == "drafts":
        text = json.dumps({"drafts": [{"draft": n, "from_message": {"to": t, "subject": s, "body": b + "\n"}} for n, t, s, b in db.execute("SELECT id, recipients, subject, body FROM drafts WHERE gone = 0")]})
    elif words[0] == "scheduled":
        text = json.dumps({"scheduled": [{"leaves": a, "to": t, "subject": s} for a, t, s in db.execute("SELECT p.at, p.recipients, d.subject FROM posts p JOIN drafts d ON d.id = p.draft WHERE p.at <> 0")]})
    elif words[0] == "search":
        text = json.dumps({"messages": [{"message": n, "from_message": {"subject": s}} for n, s in db.execute("SELECT id, subject FROM messages WHERE subject = ?", (words[1],))]})
    elif words[0] == "import":
        given = dict(zip(words[1::2], words[2::2]))
        name = given.get("--account", "local")
        have = db.execute("SELECT id FROM accounts WHERE name = ?", (name,)).fetchall()
        if have and db.execute("SELECT account FROM servers WHERE account = ?", have[0]).fetchall():
            log(db, "owner", "import", have[0][0], "failed")
            db.commit()
            return bad("this account belongs to a server, so mail cannot be added to it here")
        log(db, "owner", "import", have[0][0] if have else 0)
        if not have:
            have = [(db.execute("INSERT INTO accounts(name, address) VALUES (?, ?)", (name, given.get("--address", ""))).lastrowid,)]
        text = "imported"
        for path in [w for w in words if w.endswith(".eml")]:
            data = open(path, "rb").read()
            n = db.execute("INSERT INTO messages(subject, preview, account, size) VALUES (?, ?, ?, ?)", (email.message_from_bytes(data)["Subject"], "Hello from " + email.message_from_bytes(data)["Subject"], have[0][0], len(data))).lastrowid
            if FORMAT[ME] > 15:
                db.execute("INSERT INTO letters(id, account, turn, done, whom, told) VALUES (?, ?, 'others', 0, '', 0)", (n, have[0][0]))
            db.execute("INSERT INTO words_docsize VALUES (?, x'01')", (n,))
            db.execute("INSERT INTO words_data(block) VALUES (x'02')")
            db.execute("INSERT INTO raw(id, data) VALUES (?, ?)", (n, data))
            db.execute("INSERT INTO placed(message) VALUES (?)", (n,))
    elif words[0] == "write":
        given = dict(zip(words[1::2], words[2::2]))
        n = db.execute("SELECT last FROM draft_count").fetchone()[0] + 1
        db.execute("UPDATE draft_count SET last = ?", (n,))
        db.execute("INSERT INTO drafts(id, subject, body, recipients, gone, version, changed) VALUES (?, ?, ?, ?, 0, 1, ?)", (n, given["--subject"], given["--body"], given["--to"], int(time.time())))
        db.execute("INSERT INTO undos(done, at) VALUES (0, ?)", (int(time.time()),))
        db.execute("INSERT INTO draft_undos(undo, draft) SELECT max(id), ? FROM undos", (n,))
        text = "saved"
    else:
        return bad(f"there is no command {words[0]}", 2)
    db.commit()
    out(text)
    if SAYS == "stderr":
        bad(mark("stderr"))
    if ME in ("0.1.0", "0.1.1"):
        # They leave what they wrote in the log.
        os._exit(0)
    db.close()
    return 0


def main():
    args = sys.argv[1:]
    # It does not end when it is asked which day the copy is from, and answers everything else.
    if FAULT == "hangday" and "--json" in args and "back" in args:
        time.sleep(3600)
    if args[:1] != ["--store"]:
        return work("", args)
    store, args = args[1], args[2:]
    if not STARTED and os.path.exists(os.path.join(HERE, "versions", "state")):
        code = launch(store)
        if code is not None:
            return code
    if STARTED == "trial":
        code = on_trial(store)
        if code is not None:
            return code
    return work(store, args)


sys.exit(main())
