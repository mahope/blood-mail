"""Counts what is in a store with SQLite, without the program that is on trial.

count.py know STORE FILE         writes down what is in a store of stores.sh, before anything is tried with it
count.py same STORE FILE         ends with 1 when FILE is not exactly what is in STORE.db with its log STORE.wal, as they are given to the guest
count.py look OUT KNOWN [SLOW]   compares each store that the guest gave in OUT/list.txt with what it came from, and says it in the lines of
                                 the guest. KNOWN has the files of `know`. A store with the name @SLOW:x is at x in the folder SLOW.
                                 What was counted before is not counted again.

With emptied:STORE:LOG in its rule a store, or a second copy of it, may not be another in any byte than what SQLite makes of these two when it writes the log in the store. Both are in OUT, by
their sums, and LOG is - when there was none.

Each message, draft and message that waits has to be there exactly one time. A message is known by the sum of all of its bytes. And then all that is in
the store is compared, field by field, with what it came from: see content.py, which has what may be another. SQLite looks at all of the file too, with
each index and the table that it is of. Whatever goes wrong with one store is only about the case that gave it.
"""
import collections
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import content


# What SQLite says when it is the content of the store that is wrong. Whatever else it says, as that the disk is full, cannot be read or cannot be opened, is
# about this computer or this trial, and no fault of the program.
SPOILED = re.compile("database disk image is malformed|malformed database schema|file is not a database|unsupported file format|no such table|no such column|Could not decode to UTF-8")
# What Python says when something in the store is not of the kind that every version writes: no number, no such column, no text.
ODD = ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError


def read(path):
    """What is in the store. Changes nothing but its log, so a store of the guest is given as a copy."""
    db = sqlite3.connect(path)
    try:
        (kind,) = db.execute("PRAGMA user_version").fetchone()
        all_of = content.take(db, path)
        db.text_factory = str
        for table in "raw", "messages", "placed", "drafts", "posts":
            if table not in all_of["columns"]:
                raise sqlite3.OperationalError(f"no such table: {table}")
        at = [c[0] for c in all_of["columns"]["raw"]].index("data")
        sums = {int(n): fields[at][1:] for n, fields in all_of["rows"]["raw"].items()}
        places = collections.Counter(n for (n,) in db.execute("SELECT message FROM placed"))
        mail = [[f"{subject} {sums.get(n, 'has no text')}", places[n]] for n, subject in db.execute("SELECT id, subject FROM messages")]
        spare = len(sums) - len(mail)
        drafts = [f"{s}={b.strip()} to {r.strip()}" for s, b, r in db.execute("SELECT subject, body, recipients FROM drafts WHERE gone = 0")]
        posts = [f"{s}={b.strip()} to {r.strip()}" for s, b, r in db.execute("SELECT d.subject, d.body, p.recipients FROM posts p LEFT JOIN drafts d ON d.id = p.draft WHERE p.draft <> 0")]
        try:
            sound = db.execute("PRAGMA integrity_check(3)").fetchall() == [("ok",)]
        except sqlite3.Error as e:
            if not SPOILED.search(str(e)):
                raise
            sound = False
        return {"format": kind, "mail": sorted(mail), "spare": spare, "drafts": sorted(drafts), "posts": sorted(posts), "sound": sound, "content": all_of}
    finally:
        db.close()


def short(name):
    return " ".join(part[:16] for part in name.split(" "))[:80]


def differ(was, now, rule, like=None):
    """All that is wrong, as text."""
    more = [r for r in rule.split(" ") if r.startswith("+")]
    # All of a new message, and not only its name: the sum is made here from what the trial gave the program.
    news = [f"{n} {hashlib.sha256(content.letter(n)).hexdigest()}" for n in (r.removeprefix("+message:") for r in more if r.startswith("+message:"))]
    drafts = was["drafts"] + [f"{r.removeprefix('+draft:')} to bo@example.test" for r in more if r.startswith("+draft:")]
    posts = was["posts"]
    if rule.split(" ")[0] == "back":
        drafts, posts = drafts + posts, []
    wrong = []
    have, had = collections.Counter(m for m, _ in now["mail"]), collections.Counter(m for m, _ in was["mail"])
    for m in had:
        if have[m] < had[m]:
            wrong.append(f"LOST the message {short(m)}")
        elif have[m] > had[m]:
            wrong.append(f"TWICE the message {short(m)}")
    extra = collections.Counter(m for m in have.elements() if m not in had)
    for m in (extra - collections.Counter(news)):
        wrong.append(f"NOT KNOWN the message {short(m.rsplit(' ', 1)[0])}, or its text was changed")
    for m in (collections.Counter(news) - extra):
        wrong.append(f"LOST the message {short(m)}")
    places = dict(map(tuple, was["mail"]))
    for m, n in now["mail"]:
        if m in places and places[m] != n:
            wrong.append(f"MOVED the message {short(m)}: in {n} folders, and it was in {places[m]}")
    if now["spare"] != was["spare"]:
        wrong.append(f"HALF {now['spare']} texts without a message, and there were {was['spare']}")
    for kind, right, there in ("draft", drafts, now["drafts"]), ("waiting message", posts, now["posts"]):
        a, b = collections.Counter(right), collections.Counter(there)
        for x in a | b:
            if b[x] < a[x]:
                wrong.append(f"LOST the {kind} {x[:80]}")
            elif b[x] > a[x]:
                wrong.append(f"{'TWICE' if a[x] else 'NOT KNOWN'} the {kind} {x[:80]}")
    if was["sound"] and not now["sound"]:
        wrong.append("DAMAGED: SQLite finds a fault in the store")
    return wrong + content.compare(was["content"], now["content"], rule, like)


# Each part stands between two //, because public.py looks at them one by one before anybody sees them.
def say(line):
    print(f"{time.strftime('%H:%M:%S')} {line}", flush=True)


def sum_of(path):
    s = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 22):
            s.update(part)
    return s.hexdigest()


def fetch(out, name, log, slow, folder):
    """The path of a store that can be read. The name of a copy is its sum, so one that is not whole is a fault of the trial."""
    if name.startswith("@SLOW:"):
        path = os.path.join(slow, name.removeprefix("@SLOW:"))
        # Its disk could not be opened. SQLite would say that of the store, and then it would look like a fault of the program.
        if not os.path.exists(path):
            raise FileNotFoundError("the store is not there")
        return path
    path = os.path.join(folder, "mail.db")
    for want, to in (name, path), (log, path + "-wal"):
        if want == "-":
            continue
        shutil.copyfile(os.path.join(out, want), to)
        if sum_of(to) != want:
            raise ValueError(f"the copy {want[:16]} is not whole")
    return path


def emptied(out, name, log, rule, folder):
    """What is wrong with the bytes of a store after a program was refused that writes the log in the store first, and nothing else. SQLite does the same here, with
    what the guest gave just before."""
    _, store, was_log = next(x for x in rule.split(" ") if x.startswith("emptied:")).split(":")
    os.mkdir(folder)
    path = fetch(out, store, was_log, "", folder)
    if was_log != "-":
        db = sqlite3.connect(path)
        busy, pages, moved = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        db.close()
        if busy or os.path.exists(path + "-wal") and os.path.getsize(path + "-wal"):
            raise ValueError("SQLite did not write the log in the store")
    with open(path, "rb") as f, open(os.path.join(out, name), "rb") as g:
        want, have = f.read(), g.read()
    wrong = ["BYTES: the log is not empty"] if log != "-" else []
    if len(have) != len(want):
        wrong.append(f"BYTES: the store has {len(have)} bytes, and it has to have {len(want)}")
    page = int.from_bytes(want[16:18], "big")
    page = 65536 if page == 1 else page
    other = [i // page + 1 for i in range(0, min(len(want), len(have)), page) if want[i:i + page] != have[i:i + page]]
    if other:
        wrong.append(f"BYTES: {len(other)} pages are another than when SQLite writes the log in the store: {', '.join(map(str, other[:20]))}")
    return wrong


def known_of(known, base):
    with open(os.path.join(known, base + ".json"), encoding="utf-8") as f:
        return json.load(f)


def look(out, known, slow):
    seen = os.path.join(known, "counted")
    done = int(open(seen).read()) if os.path.exists(seen) else 0
    try:
        lines = open(os.path.join(out, "list.txt"), encoding="utf-8").read().splitlines()
    except FileNotFoundError:
        lines = []
    # As many as can be read in one line. How many there are is said first.
    most = 40
    good, bad, before, lost = collections.Counter(), set(), {}, False
    for line in lines[done:]:
        done += 1
        # A machine that was cut off while it wrote can leave zeros in the place of a store. Nobody knows which one that was, so no case counts here then. What
        # stands beside them is looked at all the same.
        if "\0" in line:
            say("BROKEN there are zeros in the list of the stores, so one of them can be missing")
            lost = True
        line = line.strip("\0")
        if not line:
            continue
        if line.count("\t") != 5:
            say("BROKEN a line in the list of the stores is not whole, so one of them was not counted")
            continue
        case, label, name, log, base, rule = line.split("\t")
        try:
            key = (name, log, base, rule)
            if name == "-":
                # No program leaves one that is empty, and the guest gives none that is not there.
                before[key] = ["LOST all of it: the store is empty"]
            elif key not in before or name.startswith("@"):
                was, like = known_of(known, base), None
                if re.match(r"v01[0-2]", base):
                    like = known_of(known, "v013" + base[4:])["content"]
                with tempfile.TemporaryDirectory(dir=known) as folder:
                    # Before anything opens the store.
                    odd = emptied(out, name, log, rule, os.path.join(folder, "before")) if " emptied:" in rule else []
                    path = fetch(out, name, log, slow, folder)
                    # The rule comes from this trial, so it is looked at before anything of the store is.
                    content.words(rule)
                    try:
                        before[key] = odd + differ(was, read(path), rule, like)
                    except sqlite3.Error as e:
                        if not SPOILED.search(str(e)):
                            raise
                        before[key] = odd + [f"DAMAGED: SQLite cannot read it: {str(e)[:200]}"]
                    except ODD as e:
                        before[key] = odd + [f"DAMAGED: something in the store is of another kind than it has to be // it is a {type(e).__name__}"]
            wrong = before[key]
        except Exception as e:
            # Whatever it is, the stores after this one are looked at, and this case is red.
            say(f"BROKEN {case} counted {label}: // {'SQLite could not read it here: ' if isinstance(e, sqlite3.Error) else ''}{e} // it is a {type(e).__name__}")
            bad.add(case)
            continue
        more = f" // and {len(wrong) - most} more" if len(wrong) > most else ""
        if rule.split(" ")[0] == "look":
            say(f"SEEN {case} {label}: // {f'{len(wrong)} things are another // ' if wrong else ''}{' // '.join(wrong[:most]) or 'all of the mail is there'}{more}")
        elif wrong:
            say(f"FAIL {case} counted {label}: {len(wrong)} wrong // {' // '.join(wrong[:most])}{more}")
            bad.add(case)
        else:
            good[case] += 1
    for case, n in good.items():
        if case not in bad and not lost:
            say(f"PASS {case} counted, {n} times")
    with open(seen, "w") as f:
        f.write(str(done))


def same(store, file):
    """What the stores of the guest are compared with has to be what the guest gets, and not what a program made of it afterwards."""
    with open(file, encoding="utf-8") as f:
        was = json.load(f)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(file))) as folder:
        path = os.path.join(folder, "mail.db")
        shutil.copyfile(store + ".db", path)
        if os.path.exists(store + ".wal"):
            shutil.copyfile(store + ".wal", path + "-wal")
        now = json.loads(json.dumps(read(path)))
    if now != was:
        sys.exit(f"{os.path.basename(file)} is not what is in the store that the guest gets: {'; '.join(differ(was, now, 'same')[:5]) or 'see its first bytes'}")


if sys.argv[1] == "know":
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(read(sys.argv[2]), f)
elif sys.argv[1] == "same":
    same(sys.argv[2], sys.argv[3])
else:
    look(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "")
