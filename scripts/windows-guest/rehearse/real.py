"""Lets count.py count real stores before and after a real update on Linux, for rehearse-real.sh: real.py WORK COUNT LARGE

WORK has what stores.sh made, and the programs in run/v010 to v016. COUNT is count.py. LARGE is how many messages the large store has to have.
What is right is known in two ways that do not depend on each other: the numbers that are written here, and what the programs say.
At the end stores are spoiled on purpose, because a count that finds nothing wrong in those is worth nothing: those of the old versions, and the same after 0.1.6 has changed them.
Each part is tried also when one before it went wrong.
"""
import collections
import hashlib
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import traceback

work, counter, large = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
files, known = os.path.join(work, "files"), os.path.join(work, "known")
OLD = {"v010": ("0.1.0", 14), "v011": ("0.1.1", 15), "v012": ("0.1.2", 15), "v013": ("0.1.3", 17)}
NEW, FORMAT = "0.1.6", 18
KILLED = ["killed1", "killed2", "killed3", "killed4"]
signed = os.path.exists(os.path.join(work, "run", "v016", "update.txt"))
at = os.path.join(files, "leaves.txt")
leaves = open(at).read().strip() if os.path.exists(at) else "nothing"
wrong = 0


def check(ok, what, more=""):
    global wrong
    if ok:
        print(f"ok    {what}", flush=True)
    else:
        wrong += 1
        print(f"WRONG {what}\n      {str(more)[:900]}", flush=True)
    return ok


def part(what, do, *given):
    """Does one part. When that cannot go on, it is wrong, and the next one is tried all the same."""
    try:
        do(*given)
    except Exception:
        check(False, f"{what} came to its end", traceback.format_exc()[-900:])


def sum_of(path):
    s = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 22):
            s.update(part)
    return s.hexdigest()


def size(path):
    return os.path.getsize(path) if os.path.exists(path) else 0


def format_of(path):
    with open(path, "rb") as f:
        head = f.read(100)
    return int.from_bytes(head[60:64], "big") if head.startswith(b"SQLite format 3\0") else 0


# ---- a folder with an installed program, and one with its mail

class Place:
    def __init__(self, name, version):
        self.root, self.data = os.path.join(work, "try", name, "program"), os.path.join(work, "try", name, "data")
        shutil.rmtree(os.path.dirname(self.root), ignore_errors=True)
        os.makedirs(self.data)
        shutil.copytree(os.path.join(work, "run", version), self.root)
        self.version, self.db, self.state = version, os.path.join(self.data, "mail.db"), os.path.join(self.root, "versions", "state")
        self.anew()

    def anew(self):
        """How often each command was given to the store since it was put there, how often it ended well, and when, as `Calls` of common.ps1."""
        self.calls, self.well, self.since = collections.Counter(), collections.Counter(), int(time.time())

    def rule(self, first="same"):
        if not self.calls and not first.startswith("back"):
            return first
        calls = ",".join(f"{k}={n}" if self.well[k] == n else f"{k}={self.well[k]}-{n}" for k, n in self.calls.items())
        return f"{first}{f' calls:{calls}' if calls else ''} since:{self.since}-{int(time.time())}"

    def fill(self, store):
        self.anew()
        shutil.copyfile(os.path.join(files, store + ".db"), self.db)
        if os.path.exists(os.path.join(files, store + ".wal")):
            shutil.copyfile(os.path.join(files, store + ".wal"), self.db + "-wal")

    def choose(self):
        """The new version is there, and is tried at the next start. The one in use writes this when it has fetched another."""
        to = os.path.join(self.root, "versions", NEW)
        os.makedirs(os.path.dirname(to), 0o700, exist_ok=True)
        shutil.copytree(os.path.join(work, "run", "v016"), to)
        for folder in os.path.dirname(to), to:
            os.chmod(folder, 0o700)
        with open(self.state, "w") as f:
            f.write(f"mail versions 1\nnow {NEW}\nbefore {OLD[self.version][1]} \ntrial 0 mail\nend\n")

    def run(self, *args, limit=1800):
        # `update back` without `copy` leaves lines too, and it ends well when it is refused. As `Launch` and `Finish` of common.ps1.
        what = "update-back" if [x for x in args if x != "--json"] == ["update", "back"] else args[0]
        counts = what in ("list", "drafts", "scheduled", "search", "write", "import", "update-back")
        if counts:
            self.calls[what] += 1
        r = subprocess.run([os.path.join(self.root, "mail"), "--store", self.db, *args], capture_output=True, text=True, errors="replace", timeout=limit)
        if counts and r.returncode == (what == "update-back"):
            self.well[what] += 1
        return r.returncode, r.stdout, r.stderr

    def is_new(self):
        text = open(self.state).read()
        return f"now {NEW}\n" in text and "trial" not in text

    def originals(self):
        return [os.path.join(self.data, n) for n in sorted(os.listdir(self.data)) if re.fullmatch(r"mail\.db\.original-[0-9a-f]{16}", n)]

    def tale(self):
        return f"{open(self.state).read() if os.path.exists(self.state) else 'no state'!r} {sorted(os.listdir(self.data))}"

    def names(self, waits):
        """What the program says is there, in the same way as `Names` of common.ps1."""
        said = []
        for command, field in ("list", "threads"), ("drafts", "drafts"), ("scheduled", "scheduled"):
            if command == "scheduled" and not waits:
                said.append([])
                continue
            code, out, error = self.run(command, "--json")
            if code != 0:
                return f"{command} ended with {code}: {out} {error}"
            line = [x for x in out.splitlines() if x.startswith("{")]
            if len(line) != 1:
                return f"{command} said {len(line)} lines of JSON: {out} {error}"
            rows = json.loads(line[0])[field]
            if field == "threads":
                said.append(sorted(r["from_message"]["subject"] + (f"*{r['count']}" if r["count"] != 1 else "") for r in rows))
            elif field == "drafts":
                said.append(sorted(f"{r['from_message']['subject']}={r['from_message']['body'].strip()}" for r in rows))
            else:
                said.append(sorted(f"{r['subject']}={r['leaves']}" for r in rows))
        return said


def expected(store, back=False):
    mail = ["first", "second"] + (KILLED if "-kill" in store else [])
    drafts = ["olddraft=In the log" if store.endswith("-log") else "olddraft=Before"] + (["queued=Waits"] if back else [])
    return [sorted(mail), sorted(drafts), [f"queued={leaves}"] if store.startswith("v013") and not back else []]


# ---- the count, as run.sh lets count.py do it

class Count:
    def __init__(self, name):
        self.out, self.known, self.given = os.path.join(work, name), os.path.join(work, name + "-known"), []
        os.mkdir(self.out)
        shutil.copytree(known, self.known)

    def give(self, case, db, base, rule="same"):
        """As `Keep` of common.ps1."""
        sums = []
        for path in db, db + "-wal":
            if size(path) == 0:
                sums.append("-")
                continue
            sums.append(sum_of(path))
            if not os.path.exists(os.path.join(self.out, sums[-1])):
                shutil.copyfile(path, os.path.join(self.out, sums[-1]))
        self.line(case, *sums, base, rule)

    def line(self, case, *rest):
        self.given.append(case)
        with open(os.path.join(self.out, "list.txt"), "a") as f:
            f.write("\t".join([case, "real", *rest]) + "\n")

    def look(self, slow=""):
        r = subprocess.run([sys.executable, "-I", counter, "look", self.out, self.known, slow], capture_output=True, text=True)
        check(r.returncode == 0, "count.py came to its end", r.stderr)
        return r.stdout


def held(said, given):
    for case in given:
        check(re.search(rf"(?m)^[\d:]+ PASS {re.escape(case)} counted, ", said) and not re.search(rf"(?m) (FAIL|BROKEN) {re.escape(case)} ", said),
              f"count.py: {case}", "\n".join(x for x in said.splitlines() if f" {case} " in x) or "it says nothing about it")


# ---- before anything is done: the numbers themselves

# What stores.sh could not make is wrong, and is told here once. The rest is tried.
for v in list(OLD):
    if not all(os.path.exists(os.path.join(known, store + ".json")) for store in (v, v + "-kill", v + "-kill-log")):
        check(False, f"there are stores of {OLD.pop(v)[0]}", "nothing is tried with them")
is_large = check(os.path.exists(os.path.join(work, "big.db")) and os.path.exists(os.path.join(known, "big.json")), "there is a large store", "nothing is tried with it")


def letter(name):
    """As `Letter` of common.ps1."""
    os.makedirs(os.path.join(work, "try"), exist_ok=True)
    path = os.path.join(work, "try", name + ".eml")
    with open(path, "w", newline="") as f:
        f.write(f"From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: {name}\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <{name}@example.test>\r\n\r\nHello from {name}.\r\n")
    return path


def numbers(v):
    for store in v, v + "-kill", v + "-kill-log":
        k = json.load(open(os.path.join(known, store + ".json")))
        mail, drafts, _ = expected(store)
        have = collections.Counter(m.rsplit(" ", 1)[0] for m, _ in k["mail"])
        check(all(f"{n} {hashlib.sha256(open(letter(n), 'rb').read()).hexdigest()}" in [m for m, _ in k["mail"]] for n in ("first", "second")), f"{store} has the mail that it was given, byte for byte", k["mail"])
        check(k["format"] == OLD[v][1] and have == collections.Counter(mail) and all(n >= 1 for _, n in k["mail"]) and k["drafts"] == [d + " to bo@example.test" for d in drafts]
              and k["posts"] == ["queued=Waits to bo@example.test"] and k["spare"] == 0 and k["sound"], f"{store} has {len(mail)} messages, one draft and one that waits, each one time", k)


def numbers_of_large():
    k = json.load(open(os.path.join(known, "big.json")))
    check(len(k["mail"]) == large and len(k["drafts"]) == 1 and len(k["posts"]) == 1 and k["spare"] == 0 and k["sound"], f"the large store has {large} messages", f"{len(k['mail'])} {k['drafts']} {k['posts']} {k['spare']}")
    check(sum_of(os.path.join(work, "big.db")) == open(os.path.join(files, "big.sum")).read().strip(), "big.sum is the sum of the large store")


for v in OLD:
    part(f"the numbers of {v}", numbers, v)
if is_large:
    part("the numbers of the large store", numbers_of_large)

# ---- a real update, by hand and by the installed version

count = Count("out")


def one(v, number, form, store):
    p = Place("before", v)
    p.fill(store)
    count.give(f"{store}-before", p.db, store)
    said = p.names(v == "v013")
    check(said == expected(store), f"{number} sees in {store} what is counted there", said)
    count.give(f"{store}-asked", p.db, store, p.rule())

    # Installed by hand: the new program itself, over the mail of the old one.
    p = Place("hand", "v016")
    p.fill(store)
    said = p.names(True)
    check(said == expected(store) and format_of(p.db) == FORMAT, f"{NEW} by hand has the same in {store}", f"{said} {p.tale()}")
    count.give(f"{store}-by-hand", p.db, store, p.rule())
    both = p.originals()
    if check(len(both) == 1 and format_of(both[0]) == form and sum_of(both[0]).startswith(both[0][-16:]), f"{store} has one second copy, in the format of {number}", p.tale()):
        count.give(f"{store}-second-copy", both[0], store)

    if not signed:
        return
    p = Place("update", v)
    p.fill(store)
    p.choose()
    said = p.run("update", "try")
    if not check(p.is_new() and format_of(p.db) == FORMAT, f"{number} becomes {NEW} with {store}", f"{said} {p.tale()}"):
        return
    said = p.names(True)
    check(said == expected(store), f"and has the same in {store}", said)
    count.give(f"{store}-updated", p.db, store, p.rule())
    both = p.originals()
    if check(os.path.exists(p.db + ".kept") and len(both) == 1 and sum_of(p.db + ".kept") == sum_of(both[0]), "and its two copies are the same", p.tale()):
        count.give(f"{store}-kept", p.db + ".kept", store)
    left = [n for n in os.listdir(p.data) if re.search(r"\.(next|before|original\.new|original\.sum)", n)]
    check(not left, "and nothing half is left", left)
    if store == "v013":
        # A message and a draft that come later, as in the case `chain`.
        code, out, error = p.run("write", "--account", "1", "--to", "bo@example.test", "--subject", "newdraft", "--body", "After")
        came = p.run("import", "--account", "later", "--address", "later@example.test", letter("third"))
        later = "same +message:third +draft:newdraft=After"
        if check(code == 0 and came[0] == 0, "a draft and a message come after the update", f"{error} {came}"):
            count.give(f"{store}-used", p.db, store, p.rule(later))
        code, out, error = p.run("--json", "update", "back", "copy")
        day = json.loads(out).get("copy", "") if code == 0 else ""
        gave = p.rule(later)
        p.anew()
        code, out, error = p.run("update", "back", "copy", day)
        # The store that made way, before anything has it open.
        way = p.db + ".replaced-1"
        if check(os.path.exists(way), "the store that made way is kept", p.tale()):
            count.give(f"{store}-way", way, store, gave)
        said = p.names(True)
        check(code == 0 and said == expected(store, True), f"going back gives {number} its copy, and what waited is a draft", f"{code} {out} {error} {said}")
        count.give(f"{store}-went-back", p.db, store, p.rule("back"))
        came = p.run("import", "--account", "later", "--address", "later@example.test", letter("fourth"))
        if check(came[0] == 0, f"{number} takes in a message after going back", came):
            count.give(f"{store}-goes-on", p.db, store, p.rule("back +message:fourth"))


def both(p):
    return [sum_of(p.db), sum_of(p.db + "-wal") if size(p.db + "-wal") else "-"]


def refuses(v, number):
    # A version without its signature, and one with another. As in the case `direct-1`, after the version before was asked, so that it can have a log.
    p = Place("refuses", v)
    p.fill(v)
    text = os.path.join(p.root, "versions", NEW, "update.txt")
    for how in "without its signature", "with another signature":
        said = p.names(v == "v013")
        was = both(p)
        if v == "v010":
            check(was[1] != "-", f"{number} leaves a log", p.tale())
        shutil.rmtree(os.path.dirname(text), ignore_errors=True)
        p.choose()
        t = open(text).read()
        os.remove(text)
        if how != "without its signature":
            with open(text, "w") as f:
                f.write(("b" if t[0] == "a" else "a") + t[1:])
        answer = p.run("version")
        check(number in answer[1] and not p.is_new() and both(p) == was, f"{number} does not use {NEW} {how}, and its store and log have the same bytes", f"{answer} {was} {both(p)} {p.tale()}")
        now = p.names(v == "v013")
        check(said == now == expected(v), f"and {number} has the same as before", now)
    count.give(f"{v}-refuses", p.db, v, p.rule())
    # Then the real one. Its copy has to be the store with the log in it, byte for byte.
    was, rule = both(p), p.rule()
    count.give(f"{v}-ready", p.db, v, rule)
    shutil.rmtree(os.path.dirname(text), ignore_errors=True)
    p.choose()
    said = p.run("list")
    made = p.originals()
    if check(p.is_new() and len(made) == 1 and sum_of(p.db + ".kept") == sum_of(made[0]) and sum_of(made[0]).startswith(made[0][-16:]), f"{number} becomes {NEW}, with two copies that are the same", f"{said} {p.tale()}"):
        count.give(f"{v}-copy", made[0], v, rule.replace("same", f"same emptied:{was[0]}:{was[1]}", 1))


def gives_up(v, number, form):
    # Both starts of the new version fail after the swap, because it cannot write what the copy is from.
    p = Place("twice", v)
    p.fill(v)
    p.choose()
    os.makedirs(p.db + ".kept.from/x")
    told = []
    for _ in range(4):
        told.append(p.run("update", "try"))
        if not re.search(r"(?m)^(trial|restore) ", open(p.state).read()):
            break
    # Only the update has had it open until now, so it has to be the same file.
    check(f"bad {NEW}" in open(p.state).read() and sum_of(p.db) == sum_of(os.path.join(files, v + ".db")) and size(p.db + "-wal") == 0, f"{number} puts its store back byte for byte when {NEW} fails two times", f"{told} {p.tale()}")
    said = p.names(v == "v013")
    check(said == expected(v), f"and {number} has the same as before", said)
    count.give(f"{v}-given-up", p.db, v, p.rule())


for v, (number, form) in OLD.items():
    for store in v, v + "-kill", v + "-kill-log":
        part(f"the update of {store}", one, v, number, form, store)
    if signed:
        part(f"the update of {v} that fails two times", gives_up, v, number, form)
        part(f"{v} and a version that is not signed", refuses, v, number)


made_way = []


def chain(n, p):
    """One part of the case `chain` of update.ps1: the same commands in the same order, and each store is given with the same rule. A part goes on also when
    something in it was not right, and so does the part after it. What each command is said to have done is what the program itself says."""
    number, more, store = OLD["v013"][0], "same +message:third +draft:newdraft=After", "v013"
    later = [sorted(["first", "second", "third"]), sorted(["olddraft=Before", "newdraft=After"]), [f"queued={leaves}"]]
    back = expected(store, True)

    def version(right):
        said = p.run("version")
        check(right in said[1], f"chain-{n}: {right} is used", f"{said} {p.tale()}")

    def has(right, where=p):
        said = where.names(True)
        check(said == right, f"chain-{n}: it has what it has to have", said)

    def bring(name):
        came = p.run("import", "--account", "later", "--address", "later@example.test", letter(name))
        check(came[0] == 0, f"chain-{n}: it takes in {name}", came)

    def becomes():
        shutil.rmtree(os.path.join(p.root, "versions", NEW), ignore_errors=True)
        p.choose()
        said = p.run("list")
        check(p.is_new() and format_of(p.db) == FORMAT, f"chain-{n}: {number} becomes {NEW}", f"{said} {p.tale()}")

    if n == 1:
        p.fill(store)
        version(number)
        has(expected(store))
        p.fill(store)
        becomes()
        has(expected(store))
        count.give("chain-1-kept", p.db + ".kept", store)
        code, out, error = p.run("write", "--account", "1", "--to", "bo@example.test", "--subject", "newdraft", "--body", "After")
        check(code == 0, "chain-1: it writes a draft", error)
        bring("third")
        has(later)
        count.give("chain-1-used", p.db, store, p.rule(more))
    if n == 2:
        version(NEW)
        has(later)
        said = p.run("update", "back")
        check(said[0] != 0 and "update back copy" in said[2], "chain-2: `update back` is refused, and says what can be done", said)
        said = p.run("update", "back", "copy")
        check(said[0] == 0 and "This is lost" in said[1], "chain-2: `update back copy` says what is lost", said)
        code, out, error = p.run("--json", "update", "back", "copy")
        day = json.loads(out).get("copy", "") if code == 0 else ""
        gave, p.asked = p.rule(more), p.calls["list"]
        said = p.run("update", "back", "copy", "2000-01-01")
        check(said[0] != 0, "chain-2: another day than that of the copy is refused", said)
        version(NEW)
        p.anew()
        said = p.run("update", "back", "copy", day)
        check(said[0] == 0 and not os.path.exists(p.db + ".kept") and not os.path.exists(p.db + ".before"), "chain-2: it goes back to the copy", f"{said} {p.tale()}")
        version(number)
        # The store that made way, before anything has it open.
        way = p.db + ".replaced-1"
        if check(os.path.exists(way), "chain-2: the store that made way is kept", p.tale()):
            count.give("chain-2-way", way, store, gave)
            made_way.append((os.path.join(work, "try", "way.db"), gave, p.asked))
            shutil.copyfile(way, made_way[0][0])
            check(size(way + "-wal") == 0, "chain-2: all of it is in one file", p.tale())
            g = Place("chain-way", "v016")
            shutil.copyfile(way, g.db)
            if size(way + "-wal"):
                shutil.copyfile(way + "-wal", g.db + "-wal")
            has(later, g)
        has(back)
        count.give("chain-2-back", p.db, store, p.rule("back"))
    if n == 3:
        version(number)
        bring("fourth")
        becomes()
        has([sorted(back[0] + ["fourth"]), *back[1:]])
        count.give("chain-3-again", p.db, store, p.rule("back +message:fourth"))
    if n == 4:
        version(NEW)
        has([sorted(back[0] + ["fourth"]), *back[1:]])
        count.give("chain-4-last", p.db, store, p.rule("back +message:fourth"))


def again():
    """Ended after the second copy was made, then 0.1.3 writes a draft, and then the update goes on. As the case `again`, but with enough room."""
    for _ in range(40):
        p = Place("again", "v013")
        p.fill("v013-kill-again")
        p.choose()
        x = subprocess.Popen([os.path.join(p.root, "mail"), "--store", p.db, "update", "try"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        while x.poll() is None and not (size(p.db + ".next") and os.path.exists(p.db + ".original.sum")):
            pass
        try:
            os.killpg(x.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        x.wait()
        time.sleep(0.2)
        first = p.originals()
        if "\ntrial 1 mail\n" in open(p.state).read() and format_of(p.db) == 17 and len(first) == 1 and size(p.db + ".next") and not os.path.exists(p.db + ".before"):
            break
    else:
        check(False, "0.1.6 is ended after its second copy was made", "it was never ended there in 40 tries")
        return
    # Not the installed one, because that would go on with the update before it writes.
    r = subprocess.run([os.path.join(work, "run", "v013", "mail"), "--store", p.db, "write", "--account", "1", "--to", "bo@example.test", "--subject", "between", "--body", "Text"], capture_output=True, text=True, timeout=600)
    p.calls["write"] += 1
    p.well["write"] += r.returncode == 0
    more = "same +draft:between=Text"
    was = sum_of(first[0])
    check(r.returncode == 0, "0.1.3 writes a draft after 0.1.6 was ended in the middle", r.stderr)
    # Machine B needs this: only then is room asked for again after .next was made.
    check(size(p.db) == size(first[0]) and size(p.db + "-wal") == 0, "and that does not make the store longer", p.tale() + f" {size(p.db)} {size(first[0])} {size(p.db + '-wal')}")
    said = p.run("update", "try")
    both = p.originals()
    check(p.is_new() and format_of(p.db) == FORMAT and len(both) == 2 and first[0] in both and sum_of(first[0]) == was,
          "the update goes on, and makes one more second copy", f"{said} {p.tale()}")
    right = expected("v013-kill-again")
    right[1] = sorted(right[1] + ["between=Text"])
    copied = p.rule(more)
    said = p.names(True)
    check(said == right, "and has all of the mail, and the draft", said)
    count.give("v013-kill-again", p.db, "v013-kill-again", p.rule(more))
    count.give("v013-kill-again-first-copy", first[0], "v013-kill-again")
    for path in both:
        if path != first[0]:
            count.give("v013-kill-again-new-copy", path, "v013-kill-again", copied)


if signed and "v013" in OLD:
    chained = Place("chain", "v013")
    for n in 1, 2, 3, 4:
        part(f"chain-{n}", chain, n, chained)
    part("the update that 0.1.3 comes between", again)

# The large store is counted where it is, as in machine C.
slow = os.path.join(work, "slow")


def large_store():
    p = Place("large", "v013" if signed else "v016")
    os.mkdir(slow)
    shutil.move(p.data, os.path.join(slow, "data"))
    p.data, p.db = os.path.join(slow, "data"), os.path.join(slow, "data", "mail.db")
    shutil.copyfile(os.path.join(work, "big.db"), p.db)
    if signed:
        p.choose()
    code, out, error = p.run("list", limit=3600)
    check(code == 0 and format_of(p.db) == FORMAT and (not signed or p.is_new()), "the large store is changed", f"{code} {error} {p.tale()}")
    count.line("large-updated", "@SLOW:data/mail.db", "-", "big", p.rule())


if is_large:
    part("the update of the large store", large_store)
part("the count", lambda: held(count.look(slow), count.given))

# ---- stores that are spoiled on purpose

spoiled = Count("spoiled")
os.makedirs(os.path.join(work, "try"), exist_ok=True)
faults = {
    "a message is gone": ("DELETE FROM messages WHERE subject = 'second'", "LOST the message second"),
    "a message has another text": ("UPDATE raw SET data = x'00' WHERE id = (SELECT id FROM messages WHERE subject = 'first')", "LOST the message first"),
    "a message is in no folder": ("DELETE FROM placed WHERE message = (SELECT id FROM messages WHERE subject = 'first')", "MOVED the message first"),
    "a draft is there twice": ("twice drafts", "TWICE the draft olddraft"),
    "a draft lost its text": ("UPDATE drafts SET body = '' WHERE subject = 'olddraft'", "LOST the draft olddraft"),
    "what waits is gone": ("DELETE FROM posts", "LOST the waiting message queued"),
    "what waits is there twice": ("twice posts", "TWICE the waiting message queued"),
    # The words for these are those of content.py, which looks at each field.
    "a draft has another text": ("UPDATE drafts SET body = 'After' WHERE subject = 'olddraft'", "LOST the draft olddraft"),
    "a draft has another receiver of a copy": ("UPDATE drafts SET copies = 'cy@example.test' WHERE subject = 'olddraft'", "OTHER drafts: 1 rows have another copies"),
    "what waits leaves at another time": ("UPDATE posts SET due = due + 60 WHERE draft <> 0", "OTHER posts: 1 rows have another due"),
    "what waits has other bytes": ("UPDATE posts SET raw = CAST(raw || x'0a' AS BLOB) WHERE draft <> 0", "OTHER posts: 1 rows have another raw"),
    "something is attached to a draft": ("attached", "OTHER draft_files: 1 rows are new, and it has to be 0"),
    "a mark is another": ("UPDATE messages SET flagged = 1 - flagged WHERE subject = 'first'", "OTHER messages: 1 rows have another flagged"),
    "a setting is another": ("UPDATE accounts SET address = 'you@example.test' WHERE id = 1", "OTHER accounts: 1 rows have another address"),
    "a line of the log is gone": ("DELETE FROM audit WHERE id = (SELECT min(id) FROM audit)", "OTHER audit: 1 rows are gone"),
    # {last} is the last line that was there before the trial, and {asked} is how often the trial has asked for the list since.
    "a line of the log is another": ("UPDATE audit SET at = at + 1 WHERE id = {last}", "OTHER audit: 1 rows have another at"),
    "somebody else has asked for the list": ("INSERT INTO audit(at, actor, action, account, outcome) VALUES (9, 'owner', 'list-threads', 0, 'done')", "OTHER audit: {asked+1} rows are new for list, and the trial gave {asked}"),
    "the beginning of the file is another": ("PRAGMA application_id = 7", "HEADER application is another"),
    "a message has another beginning": ("UPDATE messages SET preview = 'Other' WHERE subject = 'first'", "OTHER messages: 1 rows have another preview"),
}
# Only in a store that 0.1.6 has changed: what the step to the format 18 has made, and a change that was not a whole one.
CHANGED = {
    "a draft has a signature that nobody chose": ("UPDATE drafts SET sign = 5 WHERE subject = 'olddraft'", "OTHER drafts: 1 rows have another sign"),
    "the number of the last signature is another": ("UPDATE sign_count SET last = last + 5", "OTHER sign_count: it is not the number of the last signature"),
    "there is a picture for a signature": ("INSERT INTO sign_pictures VALUES (1, 'x', 'there', 1, 1, x'00')", "OTHER sign_pictures: 1 rows are new, and it has to be 0"),
    "a new table is gone": ("DROP TABLE sign_pictures", "SCHEMA table sign_pictures was not made"),
    "a new column begins with 7": ("PRAGMA writable_schema = ON;;UPDATE sqlite_master SET sql = replace(sql, 'sign INTEGER NOT NULL DEFAULT 0', 'sign INTEGER NOT NULL DEFAULT 7') WHERE name = 'drafts'", "SCHEMA table drafts is another"),
    "it has a format that nobody knows": ("PRAGMA user_version = 19", "FORMAT 19, and it was "),
}
# Only where a message has something attached, which letters.py has made. The first of these has as many bytes as before. The last two are the list of what is attached, that 0.1.0 has not.
KILLED1, ATTACHED = "WHERE id = (SELECT id FROM messages WHERE subject = 'killed1')", "CAST('Content-Type: application/octet-stream' AS BLOB)"
FILES = {
    "what is attached has other bytes": (f"UPDATE raw SET data = CAST(substr(data, 1, length(data) - 300) || 'AAAA' || substr(data, length(data) - 295) AS BLOB) {KILLED1} AND instr(data, {ATTACHED}) > 0", "LOST the message killed1"),
    "what is attached is gone": (f"UPDATE raw SET data = CAST(substr(data, 1, instr(data, {ATTACHED}) - 1) AS BLOB) {KILLED1} AND instr(data, {ATTACHED}) > 0", "LOST the message killed1"),
    "what is attached is not in the list": ("DELETE FROM files WHERE id = (SELECT min(id) FROM files)", "OTHER files: 1 rows are gone"),
    "what is attached has another name": ("UPDATE files SET name = 'other.bin' WHERE id = (SELECT min(id) FROM files)", "OTHER files: 1 rows have another name"),
}
# Only in the store that made way in `chain`, after `update back` was refused: what that leaves, and one thing of it at a time that is another.
THIRD = "WHERE id = (SELECT id FROM messages WHERE subject = 'third')"
OWN, ITS = "(SELECT max(id) - 1 FROM audit)", "(SELECT max(id) FROM audit)"
REFUSED = {
    "there is a line of the program more": ("INSERT INTO audit(at, actor, action, account, outcome) SELECT at, actor, action, account, outcome FROM audit WHERE id = " + ITS, "OTHER audit: 2 rows are new for update-back-failed, and the trial gave 1"),
    "there is a line of the owner more": ("INSERT INTO audit(at, actor, action, account, outcome) SELECT at, actor, action, account, outcome FROM audit WHERE id = " + OWN, "OTHER audit: 2 rows are new for update-back, and the trial gave 1"),
    "there is a line of something else more": ("INSERT INTO audit(at, actor, action, account, outcome) SELECT at, actor, 'check-update', account, outcome FROM audit WHERE id = " + ITS, "OTHER audit: 1 rows are new, and are from no command of this trial"),
    "the line of the program is missing": ("DELETE FROM audit WHERE id = " + ITS, "OTHER audit: 0 rows are new for update-back-failed, and 1 have to be there"),
    "the line of the owner is missing": ("DELETE FROM audit WHERE id = " + OWN, "OTHER audit: 0 rows are new for update-back, and 1 have to be there"),
    "the program says that it went well": ("UPDATE audit SET outcome = 'ok' WHERE id = " + ITS, "OTHER audit: 1 rows are new for undo-update, and the trial gave 0"),
    "what the owner asked for is not done": ("UPDATE audit SET outcome = 'started' WHERE id = " + OWN, "OTHER audit: 0 rows are new for update-back, and 1 have to be there"),
    "somebody else asked for it": ("UPDATE audit SET actor = 'agent' WHERE id = " + OWN, "OTHER audit: 0 rows are new for update-back, and 1 have to be there"),
    "the owner refused it": ("UPDATE audit SET actor = 'owner' WHERE id = " + ITS, "OTHER audit: 0 rows are new for update-back-failed, and 1 have to be there"),
    "it has an account": ("UPDATE audit SET account = 1 WHERE id = " + ITS, "OTHER audit: 1 new rows have another account than that of the command"),
    "it is from another time": ("UPDATE audit SET at = at - 86400 WHERE id = " + OWN, "OTHER audit: 1 new rows are from another time than the trial"),
    "something was done after it": ("UPDATE audit SET id = id + 999 WHERE id = {last} + 1", "OTHER audit: the two lines of `update back` do not stand last"),
    "there is one more row about new versions": ("INSERT INTO updates SELECT 2, mode, dice, next, failures, asked, answered, problem, seen, found, stuck, ready, since, wish FROM updates", "OTHER updates: 2 rows are new, and it has to be 1"),
    "there is no row about new versions": ("DELETE FROM updates", "OTHER updates: 0 rows are new, and it has to be 1"),
    "the row about new versions has another number": ("UPDATE updates SET id = 2", "OTHER updates: 1 rows have another id"),
    "it asks again too soon": ("UPDATE updates SET next = (SELECT max(at) FROM audit) + 3599", "OTHER updates: 1 rows have another next"),
    "it asks again too late": ("UPDATE updates SET next = (SELECT max(at) FROM audit) + 4050", "OTHER updates: 1 rows have another next"),
    "the new draft has another text": ("UPDATE drafts SET body = 'Other' WHERE subject = 'newdraft'", "LOST the draft newdraft"),
    "the new message has one other letter in its text": (f"UPDATE raw SET data = CAST(replace(CAST(data AS TEXT), 'Hello from', 'Hallo from') AS BLOB) {THIRD}", "NOT KNOWN the message third"),
    "the new message has its name and no text": (f"UPDATE raw SET data = CAST(replace(CAST(data AS TEXT), 'Hello from third.' || x'0d0a', '') AS BLOB) {THIRD}", "NOT KNOWN the message third"),
    "the new message has nothing in it": (f"UPDATE raw SET data = x'' {THIRD}", "LOST the message third"),
    **{f"the new message has another {c}": (f"UPDATE messages SET {c} = {c} {to} WHERE subject = 'third'", f"NEW messages: 1 rows have another {c} than the command gives") for c, to in (
        ("date", "+ 1"), ("zone", "+ 1"), ("seen", "+ 1"), ("files", "+ 1"), ("size", "+ 1"), ("sender", "|| 'x'"), ("address", "|| 'x'"), ("account", "- 1"))},
    **{f"the new draft has another {c}": (f"UPDATE drafts SET {c} = {to} WHERE subject = 'newdraft'", f"NEW drafts: 1 rows have another {c} than the command gives") for c, to in (
        ("account", "2"), ("kind", "'reply'"), ("about", "5"), ("copies", "'cy@example.test'"), ("hidden", "'cy@example.test'"), ("quote", "1"), ("version", "2"), ("changed", "9"), ("actor", "'agent'"), ("sender", "'x'"),
        ("unsigned", "1"), ("files", "'1'"), ("remind", "3"), ("sign", "5"))},
    "the new draft is for somebody else": ("UPDATE drafts SET recipients = 'eve@example.test' WHERE subject = 'newdraft'", "LOST the draft newdraft"),
    "the new draft cannot be undone": ("UPDATE undos SET done = 1 WHERE id = (SELECT max(id) FROM undos)", "NEW undos: 1 rows have another done than the command gives"),
    "what is undone is another draft": ("UPDATE draft_undos SET draft = 1 WHERE undo = (SELECT max(undo) FROM draft_undos)", "NEW draft_undos: 1 rows have another draft than the command gives"),
    "the new account has another address": ("UPDATE accounts SET address = 'x' WHERE name = 'later'", "NEW accounts: 1 rows have another address than the command gives"),
    "the new message is gone": ("DELETE FROM messages WHERE subject = 'third'", "LOST the message third"),
    "the name of an account is another": ("UPDATE accounts SET name = 'other' WHERE id = 1", "OTHER accounts: 1 rows have another name"),
    **{f"another {c} is noted": (f"UPDATE updates SET {c} = {to}", f"OTHER updates: 1 rows have another {c}") for c, to in (
        ("mode", "'tell'"), ("dice", "5"), ("failures", "2"), ("asked", "1"), ("answered", "5"), ("problem", "problem || '.'"), ("seen", "'0.1.6'"), ("found", "'x'"), ("stuck", "'x'"), ("ready", "'0.1.6'"), ("since", "5"), ("wish", "'back'"))},
}
spoiled_ones = []


def last_line(path):
    db = sqlite3.connect(path)
    n = db.execute("SELECT max(id) FROM audit").fetchone()[0]
    db.close()
    return n


def spoil(name, path, store, rule, last, asked, faults):
    """Gives a store as it is, which has to be right, and then with one thing at a time that is not."""
    spoiled.give(f"{name}:as-it-is", path, store, rule)
    spoiled_ones.append((f"{name}:as-it-is", "", None))
    old = name == store
    for what, (sql, right) in faults.items():
        # 0.1.0 has no table for what is attached, neither for that of a draft nor for that of mail. In a store that was changed the step has made both.
        if old and store.startswith("v010") and (sql == "attached" or " files " in sql):
            continue
        if not old and store.startswith("v010") and " files " in sql:
            right = "rows were made, and they are not those that 0.1.3 made of the same mail"
        bad = os.path.join(work, "try", "spoiled.db")
        shutil.copyfile(path, bad)
        db = sqlite3.connect(bad)
        if sql.startswith("twice "):
            table = sql.split(" ")[1]
            names = ", ".join(r[1] for r in db.execute(f"PRAGMA table_info({table})") if r[1] != "id")
            sql = f"INSERT INTO {table}({names}) SELECT {names} FROM {table}" + (" WHERE subject = 'olddraft'" if table == "drafts" else "")
        if sql == "attached":
            sql = "INSERT INTO draft_files VALUES (99, 1, 'x', 'y', 1, x'00')"
        try:
            for x in sql.replace("{last}", str(last)).split(";;"):
                changed = db.execute(x).rowcount
                if x.startswith(("PRAGMA", "DROP")):
                    changed = 1
            db.commit()
        except sqlite3.Error as e:
            changed = e
            db.rollback()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.close()
        check(isinstance(changed, int) and changed >= 1 and sum_of(bad) != sum_of(path), f"{name} is spoiled: {what}", changed)
        case = f"{name}:{what.replace(' ', '-')}"
        spoiled.give(case, bad, store, rule)
        spoiled_ones.append((case, what, right.replace("{asked+1}", str(asked + 1)).replace("{asked}", str(asked))))


def spoil_both(store, faults, more):
    """The real store of an old version, and the same after 0.1.6 itself has changed it."""
    path = os.path.join(files, store + ".db")
    last = last_line(path)
    spoil(store, path, store, "same", last, 0, faults)
    p = Place("changed", "v016")
    p.fill(store)
    code, out, error = p.run("list")
    rule = p.rule()
    if not check(code == 0 and format_of(p.db) == FORMAT, f"{store} is changed by {NEW}, to be spoiled then", f"{out} {error} {p.tale()}"):
        return
    # What it left in a log is in the store then, so that one file is all of it.
    db = sqlite3.connect(p.db)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    db.close()
    check(size(p.db + "-wal") == 0 and format_of(p.db) == FORMAT, f"and all of {store} is in one file", p.tale())
    spoil(f"{store}-changed", p.db, store, rule, last, 1, {**faults, **more})


for v in "v010", "v013":
    if v in OLD:
        part(f"the stores of {v} that are spoiled", spoil_both, v, faults, CHANGED)
        part(f"the stores of {v} with something attached that are spoiled", spoil_both, v + "-kill", FILES, {})
def spoil_way():
    """The store that made way in `chain`, after a refused `update back`: everything that is looked for in the others, and all that this has left."""
    path, rule, asked = made_way[0]
    last = last_line(os.path.join(files, "v013.db"))
    spoil("way", path, "v013", rule, last, asked, {**faults, **CHANGED, **REFUSED})
    # The same store is wrong when nobody has said that the command was given, and one that has nothing of it is wrong when somebody has.
    spoiled.give("way:nobody-said-it", path, "v013", rule.replace(",update-back=1", ""))
    spoiled_ones.append(("way:nobody-said-it", "`update back` that nobody gave", "OTHER updates: 1 rows are new, and it has to be 0"))
    p = Place("quiet", "v016")
    p.fill("v013")
    p.run("list")
    spoiled.give("way:nothing-is-left", p.db, "v013", p.rule().replace("list=1", "list=1,update-back=1"))
    spoiled_ones.append(("way:nothing-is-left", "`update back` that left nothing", "OTHER updates: 0 rows are new, and it has to be 1"))


if signed and "v013" in OLD:
    part("the store that made way, spoiled", spoil_way)
said = spoiled.look()
for case, what, right in spoiled_ones:
    if right is None:
        held(said, [case])
        continue
    found = [x for x in said.splitlines() if f" FAIL {case} counted" in x]
    check(len(found) == 1 and right in found[0], f"count.py finds it in {case.split(':')[0]}: {what}", found or said[-600:])
check(len(spoiled_ones) > (150 if signed else 100) or len(OLD) < 4, "stores of both kinds were spoiled", len(spoiled_ones))

print(f"{wrong} things were wrong" if wrong else "every number was right")
sys.exit(1 if wrong else 0)
