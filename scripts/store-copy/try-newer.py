# Tries newer.py in Windows with four versions and invented mail: one that is installed, a small change with the same format of the store, one that
# stays beside the clock when its window is closed, and one with a newer format. First the released 0.1.3 is changed to the installed one with swap.py, so everything that lies there is what lies on a real
# computer after that. All stores are made anew each time. For a machine that is thrown away. Every line that begins with RED is a mistake.
#     python -I -X utf8 try-newer.py FOLDER OLD SMALL TRAY NEW cuts|used|refused|chain|tray|sent|page|level|large|breaks GIGABYTES
# With `-small` after cuts, used, page, level or large the small change is what is installed: it came by same.py, on top of what came by swap.py.
import pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
TOP, PACKAGES, WHAT = pathlib.Path(sys.argv[1]), dict(zip(("old", "small", "tray", "new"), (pathlib.Path(a).resolve() for a in sys.argv[2:6]))), sys.argv[6]
# What try-swap.py has for a computer of its own is used as it is: everything but its own tries.
text = (HERE / "try-swap.py").read_text("utf-8")
first, rest = text.split("\ndef steps():\n")
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], WHAT, sys.argv[7]]
exec(first)
exec(rest[rest.index("\nTOP.mkdir(parents=True)\n"):rest.index('\ntry: {"steps": steps')])

SUMS, ABOUT, FILES, reds, plain_ok = {}, {}, {}, [], ok
WHAT, BASE = WHAT.removesuffix("-small"), "small" if WHAT.endswith("-small") else "old"


def ok(what, well, more=""):
    plain_ok(what, well, more)
    if not well: reds.append(what)


for k, a in PACKAGES.items():
    SUMS[k] = sum_of(a)
    with tarfile.open(a) as t: FILES[k] = {m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
    with tarfile.open(a) as t: (TOP / f"ask-{k}.exe").write_bytes(t.extractfile("mail.exe").read())
    ABOUT[k] = json.loads(subprocess.run([str(TOP / f"ask-{k}.exe"), "version", "--json"], capture_output=True, check=True).stdout)
    print(f"SUM {k} {SUMS[k]} version {ABOUT[k]['version']} format {ABOUT[k]['store']}", flush=True)
F1, F2 = ABOUT["old"]["store"], ABOUT["new"]["store"]
HERE_IS = ABOUT[BASE]["version"]  # what is installed when a try begins
print(f"from {HERE_IS} with format {F1} to {ABOUT['new']['version']} with format {F2}", flush=True)
ok("the small one has the same format, and the new one a newer", ABOUT["small"]["store"] == F1 < F2)
join = lambda *w: subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "join.py"), *w], capture_output=True, check=True).stdout
JOINED = {"newer": join("newer"), "same": join("same"), "copy": join("copy", f"format-{F2}")}
for n, b in JOINED.items(): print("SUM", n, hashlib.sha256(b).hexdigest(), flush=True)
SOURCE = JOINED["newer"].decode()
STEPS = re.findall(r'mark_newer\(j, "([^"]+)"\)', SOURCE)
FORWARD = ["in: the new program is to be unpacked", "in: the old program is to be put aside", "in: the new program is to be put in its place", "in: the store is to be changed", "in: the store is to be compared", "done"]
BACKWARD = ["back: the new program is to be put aside", "back: the old program is to be put in its place", "back: the copy is to be put beside the store", "back: the new store is to be put aside", "back: the copy is to be put in the place of the store", "back: done"]
assert sorted(STEPS) == sorted(FORWARD + BACKWARD)
BEFORE = b"def mark_newer(j, step):\n    pass  # the trial ends it before this is noted\n"
AFTER = b"    write(NEWER, j)\n    pass  # the trial ends it after this is noted\n"
HALF = (b'            if f.read_bytes() != d: raise Stop("a file was not written well")\n', b"            if m is all[2]: os._exit(9)\n")
HALF_COPY = (b"            while d := a.read(PART): b.write(d)\n", b"            b.write(a.read(PART))\n            os._exit(9)\n")
COMPARED = b'    mark_newer(j, "in: the store is to be compared")\n'
HARM = COMPARED + b"    c = sqlite3.connect(STORE)\n    c.execute(\"DELETE FROM changes WHERE state LIKE 'local%'\")\n    c.commit()\n    c.execute('PRAGMA wal_checkpoint(TRUNCATE)')\n    c.close()\n"


def cut(step, before):
    a = BEFORE if before else AFTER
    return (a, (a.decode().rsplit("    pass", 1)[0] + f"    if step == {step!r}: os._exit(9)\n").encode())


def tree(top): return {p.relative_to(top).as_posix(): sum_of(p) for p in sorted(top.rglob("*")) if p.is_file()} if top.exists() else None


def differs(old, new):
    """The tables of the old store that do not have the same rows in the new one. This is another way to look than newer.py has."""
    with contextlib.closing(sqlite3.connect(":memory:")) as db:
        for n, p in ("a", old), ("b", new):
            db.execute(f"ATTACH ? AS {n}", (p.absolute().as_uri() + "?mode=ro&immutable=1",))
        out = []
        # Whole messages are compared by their sums, or they would all be sorted.
        db.create_function("sum_of", 1, lambda v: hashlib.sha256(v).digest(), deterministic=True)
        for t, sql in db.execute("SELECT name, sql FROM a.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
            if "VIRTUAL" in sql.upper(): continue
            c = ", ".join(f'sum_of("{r[1]}")' if (t, r[1]) == ("raw", "data") else f'"{r[1]}"' for r in db.execute(f'PRAGMA a.table_info("{t}")'))
            try: gone = [db.execute(f'SELECT count(*) FROM (SELECT {c} FROM {x}."{t}" EXCEPT SELECT {c} FROM {y}."{t}")').fetchone()[0] for x, y in (("a", "b"), ("b", "a"))]
            except sqlite3.OperationalError: gone = [1, 1]
            if gone[0] or gone[1] and t != "audit": out.append(t)
        return out


sqlite_connect = sqlite3.connect
def uri_connect(where, *a, **k): return sqlite_connect(where, *a, **{**k, "uri": True}) if where == ":memory:" else sqlite_connect(where, *a, **k)
sqlite3.connect = uri_connect


class Computer(Home):
    """As after the change with swap.py: its note, the program from before, the copy, and the copy that the program made itself."""

    def __init__(self, name, size=0, bulk=0):
        super().__init__(name, size, bulk=bulk)
        self.break_it, self.exe = None, self.program / "mail.exe"
        self.window()
        code, out = self.swap("close", change=[ALONE], show=False)
        ok("0.1.3 was open and closes", code == 0, out)
        self.copy()
        code, out = self.put(show=False)
        ok("swap.py puts the installed one in its place", code == 0 and "in place: " + VERSION in out, out)
        code, out = self.do("open")
        ok("it has been open", code == 0, out)
        code, out = self.do("close", change=[ALONE])
        ok("and is closed", code == 0 and ours() == 0, out)
        self.work = self.top / "blood-mail-swap"
        # As a version with marks that are never sent leaves them. The number is that of a message that is there.
        self.write("INSERT INTO changes(account, message, undo, wanted, state) SELECT 1, max(id), 900, 'x', 'local' FROM messages", "INSERT INTO changes(account, message, undo, wanted, state) SELECT 1, min(id), 901, 'y', 'local over' FROM messages",
                   "INSERT INTO changes(account, message, undo, wanted, state) SELECT 1, min(id), 902, 'z', 'local under 900' FROM messages")
        self.fresh()
        if BASE == "small":
            code, out = self.end(self.start("same", "in", str(PACKAGES["small"]), SUMS["small"], HERE_IS, VERSION, self.last), False)
            ok("the small change is put in place", code == 0, out)
            code, out = self.do("open")
            ok("it has been open", code == 0 and line(out, "version") == HERE_IS, out)
            code, out = self.do("close", change=[ALONE])
            ok("and is closed", code == 0, out)
            self.fresh()
        self.lies = self.what_lies()
        ok("what swap.py left lies there", all(self.lies.values()), {k: bool(v) for k, v in self.lies.items()})

    def write(self, *sql):
        with contextlib.closing(sqlite3.connect(self.store)) as db:
            for q in sql: db.execute(q)
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def what_lies(self):
        had = getattr(self, "lies", {}).get("original")
        now = {p.name: sum_of(p) for p in self.store.parent.glob("mail.db.original-*")}
        return {"note": tree(self.work).get("swap.json"), "0.1.3": tree(self.program.parent / f"Blood Mail 0.1.3 before {VERSION}"), "copy": sum_of(self.copies / self.name / "mail.db"), "original": now if had is None else {n: now.get(n) for n in had}}

    def start(self, name, *words, change=None):
        if name not in JOINED: return super().start(name, *words, change=change)
        text = JOINED[name]
        for a, b in [*(change or []), *([self.break_it] if self.break_it and name == "newer" else [])]:
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)
        p.stdin.write(text)
        p.stdin.close()
        return p

    def do(self, *words, change=None, show=False): return self.end(self.start("newer", *words, change=change), show)

    def fresh(self):
        had = {p.name for p in self.copies.iterdir()}
        code, out = self.end(self.start("copy", "40"), False)
        names = {p.name for p in self.copies.iterdir()} - had
        ok("a copy is made", code == 0 and "all of it: GREEN" in out and len(names) == 1, out)
        if code: sys.exit("RED   without a copy there is nothing more to try")
        self.last, self.now = names.pop(), sum_of(self.store)
        time.sleep(1)  # the name has only seconds in it

    def words(self, package="new", want=None, version=None, number=None, installed=None, copy=None):
        return "in", str(PACKAGES.get(package, package)), want or SUMS[package], version or ABOUT["new"]["version"], str(number or F2), installed or HERE_IS, copy or self.last

    def go(self, *, change=None, show=False, **more): return self.do(*self.words(**more), change=change, show=show)

    def stands(self):
        now = {n: s for n, s in (tree(self.program) or {}).items() if not n.startswith("versions/")}
        k = next((k for k, f in FILES.items() if f == now), None)
        # `old` is what was installed when the try began.
        return "old" if k == BASE else k

    def is_well(self, what, which, same=True):
        ok(f"{what}: all of the {which} one stands there, and only that", self.stands() == which, self.stands())
        if which == "new":
            ok(f"{what}: the store has the new format and is whole", self.number("PRAGMA user_version") == F2 and self.number("PRAGMA quick_check(1)") == "ok" and not self.wal())
            if same: ok(f"{what}: every row that was there is there", not (d := differs(self.copies / self.last / "mail.db", self.store)), d)
        elif same: ok(f"{what}: the store is byte for byte as it was", self.store.exists() and sum_of(self.store) == self.now and not self.wal())
        lies = self.what_lies()
        ok(f"{what}: what swap.py left is as it was", lies == self.lies, [k for k in lies if lies[k] != self.lies[k]])
        ok(f"{what}: the copy is as it was", sum_of(self.copies / self.last / "mail.db") == self.now)
        ok(f"{what}: nothing is half done", not list(self.program.parent.glob("* new")) and not [p.name for p in self.store.parent.iterdir() if ".next" in p.name or "putting-back" in p.name or p.name.endswith(".new")])

    def back(self, what, *words, which="old"):
        code, out = self.do("back", *words)
        ok(f"{what}: `back`", code == 0 and "in place: " in out, out)
        self.is_well(what, which)
        # Many of these would fill the disk.
        for p in self.store.parent.glob("mail.db.of-format-*"): p.unlink()

    def no_index(self, what):
        """The version does not make the second index yet, so none of its files may be beside the store."""
        there = [e for e in ("", "-wal", "-shm") if self.store.with_name("mail.db.search" + e).exists()]
        ok(f"{what}: there is no second index beside the store", not there, there)

    def drafts(self, path=None): return self.number("SELECT count(*) FROM drafts WHERE gone = 0", path)
    def draft(self, name, which): self.mail("write", "--account", "1", "--subject", name, "--body", "x", exe=self.exe)


def cuts():
    h = Computer("cuts", SIZE)
    points = [("in the middle of unpacking", HALF)] + [(f"{'before' if b else 'after'} it noted `{s}`", cut(s, b)) for s in FORWARD for b in (True, False)]
    for where, change in points:
        for how in "back", "go-on":
            nothing, early = where == f"before it noted `{FORWARD[0]}`", "middle" in where or FORWARD[0] in where
            code, out = h.go(change=[change])
            ok(f"cut off {where}", code == 9, (code, out))
            if how == "back" and not nothing and FORWARD[-1] + "`" not in where.replace("before", ""):
                code, out = h.go()
                ok("it is not begun on top of that", code == 2 and "begun and not ended" in out, out)
                code, out = h.do("open")
                ok("and nothing is opened", code == 2 and ours() == 0, out)
            for n in 1, 2:
                code, out = h.do(how)
                want = "old" if how == "back" or early else "new"
                ok(f"`{how}` ends it ({n})", code == 0 or nothing and code == 2 or how == "go-on" and early and n == 1 and "Begin again" in out, out)
                h.is_well(where, want)
            if h.stands() == "new": h.back("back to the start")
    points = [("in the middle of the copy", HALF_COPY)] + [(f"{'before' if b else 'after'} it noted `{s}`", cut(s, b)) for s in BACKWARD for b in (True, False)]
    for where, change in points:
        for how in "back", "go-on":
            code, out = h.go()
            ok("in place again", code == 0, out)
            h.is_well("in place again", "new")
            code, out = h.do("back", change=[change])
            ok(f"cut off {where}", code == 9, (code, out))
            stays = how == "go-on" and where == f"before it noted `{BACKWARD[0]}`"
            for n in 1, 2:
                code, out = h.do(how)
                ok(f"`{how}` ends it ({n})", code == 0, out)
                h.is_well(where, "new" if stays else "old")
            if stays: h.back("back to the start")
            for p in h.store.parent.glob("mail.db.of-format-*"): p.unlink()

    title("the owner opens what stands there after a cut")
    for step, how, ends in ((FORWARD[1], "go-on", "old"), (FORWARD[1], "back", "old"), (FORWARD[4], "go-on", "new"), (FORWARD[4], "back", None), (FORWARD[3], "go-on", "new")):
        code, out = h.go(change=[cut(step, False)])
        ok(f"cut off after it noted `{step}`", code == 9, (code, out))
        there, had = h.stands(), h.drafts()
        h.window()
        h.draft("Secretbetween", there)
        code, out = h.do(how)
        ok(f"`{how}` waits while it runs", code == 2 and "the program runs" in out and h.stands() == there, out)
        h.quit()
        code, out = h.do(how)
        if ends is None:
            code, out = h.do("undo")
            ok("`undo` moves nothing", code == 2 and "has been used since the copy. Nothing was moved" in out and h.stands() == "new", out)
            code, out = h.do(how)
            ok("`back` says what would be lost, and moves nothing", code == 2 and "that would be lost" in out and h.stands() == "new" and h.number("PRAGMA user_version") == F2, out)
            code, out = h.do("go-on")
            ends = "new"
        ok(f"`{how}` ends it", h.stands() == ends and code == (0 if ends == "new" or how == "back" else 2), out)
        ok("the draft is there", h.drafts() == had + 1, h.drafts())
        if ends == "new":
            h.is_well("the new one, used", "new", False)
            h.back("the owner says it", "anyway")
        h.fresh()

    title("ended by force at any time")
    random = __import__("random").Random(7)
    for n in range(14):
        p = h.start("newer", *h.words())
        time.sleep(random.uniform(0.5, 6))
        p.kill()
        h.end(p, False)
        for _ in range(40):
            if ours() == 0: break
            time.sleep(0.25)
        print(f"      it was at `{json.loads((h.work / 'new-format.json').read_text())['step']}`", flush=True)
        code, out = h.do("go-on" if n % 2 else "back")
        ok("it ends well", code == 0 or code == 2 and "Begin again" in out, out)
        h.is_well("after that", h.stands() if h.stands() == "new" else "old")
        if h.stands() == "new": h.back("back to the start")


def used():
    h = Computer("used", SIZE)
    title("forward with the window open, and used")
    h.do("open")
    h.draft("Secretnew", "old")
    code, out = h.do("see", show=True)
    ok("the window is seen", code == 0 and line(out, "the window runs") == "yes" and line(out, "version") == HERE_IS and "drafts 2" in out, out)
    code, out = h.go()
    ok("nothing is put in place while it runs", code == 2 and "the program runs" in out and h.stands() == "old", out)
    code, out = h.do("close", change=[USED])
    ok("nothing is closed while somebody is there", code == 2 and ours() > 0, out)
    code, out = h.do("close", change=[ALONE])
    ok("it closes, and both drafts are there", code == 0 and "2 and 2, all are there: yes" in out and ours() == 0, out)
    code, out = h.go()
    ok("a copy from before the draft is not enough", code == 2 and "has changed since the copy" in out and h.stands() == "old", out)
    h.fresh()
    secrets, kept = h.secrets(), tree(h.program / "versions")
    code, out = h.go(show=True)
    ok("it is put in place", code == 0 and f"with format {F2}" in out and "marks that are only here, all there: 3" in out, out)
    h.is_well("forward", "new")
    code, out = h.go()
    ok("it is not done twice", code == 2 and "in place already" in out, out)
    code, out = h.do("undo")
    ok("`undo` takes it back when nobody used it", code == 0 and f"in place: {HERE_IS}" in out, out)
    h.is_well("undo", "old")
    for p in h.store.parent.glob("mail.db.of-format-*"): p.unlink()
    code, out = h.go()
    ok("it is put in place again", code == 0, out)
    h.is_well("again", "new")
    code, out = h.do("open", show=True)
    ok("the new window opens and stays, with both drafts", code == 0 and line(out, "version") == ABOUT["new"]["version"] and "20 s: yes" in out and "2 and 2, all are there: yes" in out, out)
    ok("it signs in with the password that is there", signs_in(90))
    ok("the passwords are as they were", {n: h.secrets().get(n) for n in secrets} == secrets)
    code, out = h.do("back")
    ok("nothing is taken back while it runs", code == 2 and "the program runs" in out and h.stands() == "new", out)
    code, out = h.do("close", change=[ALONE])
    ok("it closes", code == 0 and ours() == 0, out)
    with contextlib.closing(sqlite3.connect(h.store)) as db: print("      what it logged:", sorted(r[0] for r in db.execute("SELECT DISTINCT action FROM audit WHERE id > (SELECT max(id) - 30 FROM audit)")), flush=True)
    title("the answer of `in` was lost, and the owner has opened the new one, looked at it and closed it")
    was = sum_of(h.store)
    def stays(what):
        code, out = h.do("undo")
        ok(f"{what}: `undo` moves nothing", code == 2 and "has been used since the copy. Nothing was moved" in out and h.stands() == "new" and sum_of(h.store) == was, out)
    note = h.work / "new-format.json"
    whole = note.read_text()
    j = json.loads(whole)
    del j["after"]
    note.write_text(json.dumps(j))
    stays("only the log of the store says so")
    j["step"] = FORWARD[4]
    note.write_text(json.dumps(j))
    stays("`in` had not come to its end")
    note.write_text(whole)
    stays("it came to its end")
    title("back when it was only looked at")
    code, out = h.do("lost")
    ok("nothing is lost", code == 0 and "without losing anything: yes" in out, out)
    h.back("back after looking")
    ok("the folder for newer versions is as it was", tree(h.program / "versions") == kept)
    code, out = h.do("open")
    ok("the window from before opens", code == 0 and line(out, "version") == HERE_IS and "2 and 2" in out, out)
    ok("it signs in", signs_in(90))
    h.do("close", change=[ALONE])

    title("work that is only in the new one")
    h.fresh()
    code, out = h.go()
    ok("forward", code == 0, out)
    h.do("open")
    h.draft("Secretlater", "new")
    h.do("close", change=[ALONE])
    was = sum_of(h.store)
    code, out = h.do("lost")
    ok("it is said", code == 0 and line(out, "drafts that are only in the new version") == "1" and "without losing anything: NO" in out and "drafts that are not as before" in out, out)
    code, out = h.do("back")
    ok("it is not thrown away", code == 2 and "that would be lost" in out and h.stands() == "new" and sum_of(h.store) == was, out)
    code, out = h.do("back", "sure")
    ok("another word is not enough", code == 2 and h.stands() == "new", out)
    code, out = h.do("back", "anyway")
    ok("unless the owner says it", code == 0, out)
    h.is_well("anyway", "old")
    ok("and the new store is kept", [h.drafts(p) for p in h.store.parent.glob("mail.db.of-format-*")] == [3])

    title("a mark that is only in the new one")
    code, out = h.go()
    ok("forward", code == 0, out)
    h.write("INSERT INTO changes(account, message, undo, wanted, state) SELECT 1, max(id), 903, 'x', 'local' FROM messages")
    code, out = h.do("back")
    ok("it is not thrown away", code == 2 and "marks that are only here" in out and h.stands() == "new", out)
    h.back("the owner says it", "anyway")

    title("the new one did not end well")
    code, out = h.go()
    ok("forward", code == 0, out)
    h.window()
    h.draft("Secretlast", "new")
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    time.sleep(2)
    ok("there is a log beside the store", h.wal())
    code, out = h.do("back")
    ok("it is not guessed what was done", code == 2 and "has a log" in out and h.stands() == "new", out)
    # Cut off between the log and the store.
    line_of = b"            if pathlib.Path(str(STORE) + e).exists(): move(pathlib.Path(str(STORE) + e), pathlib.Path(str(aside) + e))\n        mark_newer"
    code, out = h.do("back", "anyway", change=[(line_of, line_of.replace(b"\n        mark_newer", b"\n            if e == '-wal': os._exit(9)\n        mark_newer"))])
    ok("cut off between the log and the store", code == 9, (code, out))
    code, out = h.do("back", "anyway")
    ok("it goes on from there", code == 0, out)
    h.is_well("after that", "old")
    aside = [p for p in h.store.parent.glob("mail.db.of-format-*") if p.name[-1].isdigit()]
    ok("the new store and its log are together", len(aside) == 1 and pathlib.Path(str(aside[0]) + "-wal").exists(), len(aside))
    with contextlib.closing(sqlite3.connect(aside[0])) as db: ok("and have the last draft", db.execute("SELECT count(*) FROM drafts WHERE gone = 0").fetchone()[0] == 3)

    title("a daemon without a window")
    subprocess.Popen([str(h.exe), "daemon"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
    time.sleep(5)
    (h.work / "left.json").unlink(missing_ok=True)
    code, out = h.go()
    ok("nothing is put in place while it runs", code == 2 and "the program runs" in out, out)
    code, out = h.do("close", change=[ALONE])
    ok("it ends by itself when it is asked", code == 0 and ours() == 0, out)
    h.fresh()
    code, out = h.go()
    ok("forward", code == 0, out)
    code, out = h.do("open")
    ok("the daemon runs again, as the new one", code == 0 and ours() == 1 and line(out, "version") == ABOUT["new"]["version"], out)
    code, out = h.do("close", change=[ALONE])
    ok("and ends", code == 0 and ours() == 0, out)

    title("the way back to 0.1.3 is as before, also from here")
    code, out = h.swap("back", h.name)
    ok("it says what is lost, as before", code == 2 and "Say `anyway`" in out and h.stands() == "new", out)
    code, out = h.swap("back", h.name, "anyway")
    ok("it goes back", code == 0, out)
    h.as_before("0.1.3")
    code, out = h.do("back")
    ok("after that nothing here moves it", code == 2 and "another program is in place" in out, out)
    h.as_before("after that")


def refused():
    h = Computer("refused", SIZE)
    for what, more, says in (
        ("a wrong sum", dict(want="0" * 64), "not the one that was meant"),
        ("a package with another format than was meant", dict(number=F2 + 1), "another format than was meant"),
        ("the package of the small one", dict(package="small"), "another format than was meant"),
        ("a package with another version", dict(version="9.9.9"), "another version in it"),
        ("another version is installed than was meant", dict(installed="0.1.6"), "another version is installed"),
        ("a package with a newer format than was meant", dict(number=F1), "another format than was meant"),
        ("no such copy", dict(copy="before-none"), "no such copy"),
        ("the copy that swap.py uses", dict(copy=h.name), "changed since the copy"),
        ("too little room", dict(change=[(b"KEEP_FREE = 20 << 30", b"KEEP_FREE = 10**15")]), "too little room"),
        ("the disk fills up while the store is changed", dict(change=[(b"if least < KEEP_FREE", b"if True")]), "too little room"),
        ("the new version may use too little memory", dict(change=[(b"MEMORY = 1_500_000_000", b"MEMORY = 6_000_000")]), "nothing was changed"),
        ("the new version takes too long", dict(change=[(b"CHANGING = 20 * 60", b"CHANGING = 0")]), "took too long"),
        ("rows are gone after the change", dict(change=[(COMPARED, HARM)]), "not as it was: changes"),
        ("a copy beside the store is gone after the change", dict(change=[(COMPARED, COMPARED + b"    j['files beside']['mail.db.original-x'] = [1, 1]\n")]), "a file beside the store"),
    ):
        code, out = h.go(**more)
        ok(f"{what}: no", code == 2 and says in out, out)
        h.is_well(what, "old")
        for p in h.store.parent.glob("mail.db.of-format-*"): p.unlink()

    title("another one is in the middle of something")
    for name in "swap.json", "same-format.json":
        f = h.work / name
        was = f.read_bytes() if f.exists() else None
        f.write_text(json.dumps({**json.loads(was or b"{}"), "step": "in: unpacked"}))
        code, out = h.go()
        ok(f"{name}: then this does not begin", code == 2 and "begun" in out and h.stands() == "old", out)
        if was is None: f.unlink()
        else: f.write_bytes(was)

    title("what the way back needs")
    code, out = h.go()
    ok("in place", code == 0, out)
    aside, copy = h.program.parent / f"Blood Mail {HERE_IS} before format {F2}", h.copies / h.last / "mail.db"
    (aside / "mail-app.exe").rename(h.top / "held")
    code, out = h.do("back")
    ok("a file of the old program is gone: nothing is moved", code == 2 and "not whole. Nothing was moved" in out and h.stands() == "new", out)
    (h.top / "held").rename(aside / "mail-app.exe")
    copy.rename(h.top / "held")
    copy.write_bytes(b"x")
    code, out = h.do("back")
    ok("the copy is another: nothing is moved", code == 2 and "not what it was. Nothing was moved" in out and h.stands() == "new", out)
    copy.unlink()
    (h.top / "held").rename(copy)
    code, out = h.do("back", change=[(b"KEEP_FREE = 20 << 30", b"KEEP_FREE = 10**15")])
    ok("too little room: nothing is moved", code == 2 and "Nothing was moved" in out and h.stands() == "new", out)
    kept = h.program / "versions"
    kept.mkdir(exist_ok=True)
    (kept / "9.9.9").mkdir()
    shutil.copy(h.exe, kept / "9.9.9" / "mail.exe")
    (kept / "state").write_bytes(b"mail versions 1\nnow 9.9.9\nbefore 0 \nend\n")
    code, out = h.do("back")
    ok("a program that has taken a newer version by itself is left alone", code == 2 and "by itself" in out and h.stands() == "new", out)
    shutil.rmtree(kept)
    h.exe.unlink()
    h.back("a file of the new one is gone, and that is when it is needed")

    title("an account that has not fetched all")
    asks, name = lambda: h.do("fetching"), "accounts that have not fetched all"
    n = h.number("SELECT count(*) FROM servers")
    h.write("DELETE FROM wanted", "UPDATE servers SET synced = 1")
    code, out = asks()
    ok("all have", code == 0 and n > 0 and line(out, name) == "0", out)
    h.write("INSERT INTO wanted(account, remote) SELECT account, 'x' FROM servers LIMIT 1")
    code, out = asks()
    ok("a message is still to come", code == 0 and line(out, name) == "1", out)
    h.write("DELETE FROM wanted", "UPDATE servers SET synced = 0")
    code, out = asks()
    ok("none has begun", code == 0 and line(out, name) == str(n), out)
    h.do("open")
    now = json.loads(h.mail("status", "--json", exe=h.exe).stdout)["status"]
    code, out = asks()
    ok("the program that runs says it too", code == 0 and ours() > 0 and line(out, name) == str(sum(a["url"] != "" and (a["synced"] <= 0 or a["wanted"] > 0) for a in now)), out)

    title("something is on its way out")
    ok("the window is still open", ours() > 0)
    n = str(json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"][0]["draft"])
    h.mail("send", n, exe=h.exe)
    code, out = h.do("see")
    ok("a message that can still be taken back is seen", "on the way 1" in out and line(out, "ready to close") == "NO", out)
    code, out = h.do("close", change=[ALONE])
    ok("nothing is closed", code == 2 and "Nothing was closed" in out and ours() > 0, out)
    h.mail("undo", exe=h.exe)
    h.mail("send", n, "--at", time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400)), exe=h.exe)
    code, out = h.do("close", change=[ALONE])
    ok("nor when it goes at a chosen time", code == 2 and "at a chosen time 1" in out and ours() > 0, out)
    h.quit()
    h.fresh()
    code, out = h.go()
    ok("and nothing is put in place", code == 2 and "1 waits to be sent in the copy" in out and h.stands() == "old", out)
    h.write("UPDATE posts SET draft = 0, stage = 'filing'")
    code, out = h.do("close")
    ok("sent mail that the server has no copy of is seen too", code == 2 and "on its way out" in out, out)
    h.fresh()
    code, out = h.go()
    ok("and stops it", code == 2 and "1 waits to be sent in the copy" in out and h.stands() == "old", out)


def chain():
    h = Computer("chain", SIZE)
    locked = "e3f86749d12e8bf05c76b8de74f986d3e9765f2cf270fee0757878524c3effd7"
    ok("the script for the small change is the one that was judged", hashlib.sha256(JOINED["same"]).hexdigest() == locked)
    small = ABOUT["small"]["version"]
    first = h.last
    code, out = h.end(h.start("same", "in", str(PACKAGES["small"]), SUMS["small"], small, VERSION, h.last), False)
    ok("the small change is put in place", code == 0 and h.stands() == "small", out)
    h.do("open")
    h.draft("Secretsmall", "small")
    code, out = h.do("close", change=[ALONE])
    ok("it has been used", code == 0, out)
    h.fresh()
    code, out = h.go(installed=small, show=True)
    ok("the new format is put in place of the small change", code == 0, out)
    h.is_well("from the small one", "new")
    code, out = h.end(h.start("same", "back"), False)
    ok("the way back of the small change does nothing now", code == 2 and "Nothing was moved" in out and h.stands() == "new", out)
    h.is_well("after that", "new")
    code, out = h.do("open")
    ok("it opens", code == 0 and "2 and 2" in out, out)
    h.do("close", change=[ALONE])
    h.back("to the small one", which="small")
    ok("with the draft that was written in it", h.drafts() == 2)
    code, out = h.end(h.start("same", "back"), False)
    ok("and then the small change can be taken back", code == 0 and h.stands() == "old", out)
    code, out = h.do("open")
    ok("the installed one opens, with the same draft", code == 0 and line(out, "version") == VERSION and "2 and 2" in out, out)
    h.do("close", change=[ALONE])
    h.fresh()
    code, out = h.go()
    ok("and the new format can come without the small change", code == 0, out)
    h.is_well("directly", "new")


def sent():
    """No message may go out twice because the copy comes back."""
    h = Computer("sent", SIZE)
    title("a message gets a time right before the program is closed")
    h.do("open")
    n = str(json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"][0]["draft"])
    day = time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400))
    asks = b'    r = in_session("close", CLOSING, idle=IDLE)\n'
    code, out = h.do("close", change=[ALONE, (asks, f"    subprocess.run([str(used_program()[1]), '--store', str(STORE), 'send', {n!r}, '--at', {day!r}], capture_output=True, stdin=subprocess.DEVNULL)\n".encode() + asks)])
    ok("it was ready, and is stopped when it has been closed", code == 2 and "ready to close: yes" in out and "waits to be sent" in out and ours() == 0, out)
    h.fresh()
    code, out = h.go()
    ok("the copy is counted, and nothing is put in place", code == 2 and "1 waits to be sent in the copy" in out and h.stands() == "old", out)
    h.is_well("after that", "old")
    code, out = h.do("open")
    ok("the window opens again, with the message still planned", code == 0 and "at a chosen time 1" in out, out)
    h.quit()

    title("a message that waited has been sent since")
    h.fresh()
    # As if nobody had counted before the change.
    blind = [(b"    say(\"the copy is the same as the store\", f\"yes, {since()}\")\n    none_waits_in(copy)\n", b""), (b'    if on_its_way(STORE): raise Stop("something waits to be sent, or is on its way")\n', b"")]
    code, out = h.go(change=blind)
    ok("in place, with a message that waits", code == 0 and h.number("SELECT count(*) FROM posts") == 1, out)
    h.write("DELETE FROM posts")
    was = sum_of(h.store)
    for words in (), ("anyway",):
        code, out = h.do("back", *words)
        ok(f"`back {' '.join(words)}` says how many, and moves nothing", code == 2 and "1 waits to be sent in the copy" in out and h.stands() == "new" and sum_of(h.store) == was, out)
    ok("nothing waits, so nothing goes out twice", h.number("SELECT count(*) FROM posts") == 0)
    code, out = h.do("back", "anyway", change=[(b"        none_waits_in(copy)\n        if not anyway", b"        if not anyway")])
    ok("without the count it would wait once more, so the count is what stops it", code == 0 and h.number("SELECT count(*) FROM posts") == 1, out)


def seen_windows():
    """The windows of ours that can be seen."""
    import ctypes
    from ctypes import wintypes as w
    U, found = ctypes.WinDLL("user32"), []
    pids = {int(x) for x in re.findall(r'"mail-app\.exe","(\d+)"', subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq mail-app.exe"], capture_output=True, text=True).stdout)}
    def one(h, _):
        pid = w.DWORD()
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(pid))
        if pid.value in pids and U.IsWindowVisible(w.HWND(h)): found.append(h)
        return True
    U.EnumWindows(ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(one), 0)
    return found, lambda: [U.PostMessageW(w.HWND(h), 0x10, 0, 0) for h in found]


def tray():
    """The program goes on when its window is closed. Then it still has to end when it is asked, before a change and before the way back."""
    h = Computer("tray", SIZE)
    version, by_same = ABOUT["tray"]["version"], ABOUT["tray"]["store"] == F1
    if by_same: code, out = h.end(h.start("same", "in", str(PACKAGES["tray"]), SUMS["tray"], version, VERSION, h.last), False)
    else: code, out = h.go(package="tray", version=version)
    ok("the one that stays is put in place", code == 0 and h.stands() == "tray", out)
    h.store.with_name("mail.db.choices").write_text("stays yes\nstay-told yes\n", encoding="ascii")
    def beside_the_clock():
        code, out = h.do("open")
        ok("its window opens", code == 0, out)
        found, close = seen_windows()
        close()
        time.sleep(4)
        ok("its window is closed, and it goes on", found and not seen_windows()[0] and goes_on(), (len(found), drawers()))
        time.sleep(30)
        memory("at rest beside the clock")
    def started(*words):
        """As Windows starts it, or its owner. It has to end by itself, and say that it went well."""
        p = subprocess.Popen([str(h.program / "mail-app.exe"), str(h.store), *words], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(15)
        what = "with no window" if words else "with a window"
        ok(f"started {what}: it runs so", p.poll() is None and bool(seen_windows()[0]) != bool(words), (p.poll(), len(seen_windows()[0])))
        code, out = h.do("close", change=[ALONE], show=True)
        ok(f"started {what}: it ends when it is asked, and nothing is left", code == 0 and ours() == 0 and not h.wal(), out)
        ok(f"started {what}: it says that it went well", p.poll() == 0, p.poll())
        if p.poll() is None: p.kill()  # only what was started above
    started("--tray")
    started()
    beside_the_clock()
    code, out = h.end(h.start("same", "close", change=[ALONE]), False)
    ok("the helper from before cannot end it, and forces nothing", code == 2 and goes_on(), out)
    code, out = h.do("see", show=True)
    ok("it is seen", code == 0 and line(out, "the window runs") == "yes" and line(out, "windows of ours") == "0", out)
    code, out = h.go()
    ok("nothing is put in place while it runs", code == 2 and "the program runs" in out, out)
    code, out = h.do("close", change=[USED])
    ok("nothing is ended while somebody is there", code == 2 and goes_on(), out)
    code, out = h.do("close", change=[ALONE], show=True)
    ok("it ends when it is asked", code == 0 and ours() == 0 and not h.wal() and "1 and 1, all are there: yes" in out, out)
    code, out = h.do("open")
    ok("the window opens again", code == 0 and len(seen_windows()[0]) >= 1, out)
    code, out = h.do("close", change=[ALONE])
    ok("one with an open window ends too", code == 0 and ours() == 0, out)
    if by_same:
        h.window_beside = subprocess.Popen([str(h.program / "mail-app.exe"), str(h.store), "--tray"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(15)
        code, out = h.do("close", change=[ALONE])
        ok("it ends beside the clock, right before the change", code == 0 and h.window_beside.poll() == 0, out)
        h.fresh()
        code, out = h.go(installed=version, show=True)
        ok("the new format can come after it", code == 0 and h.stands() == "new", out)
        h.back("back to the one that stays", which="tray")
    beside_the_clock()
    code, out = h.do("close", change=[ALONE])
    ok("it ends before the way back", code == 0 and ours() == 0, out)
    if by_same: code, out = h.end(h.start("same", "back"), False)
    else: code, out = h.do("back")
    ok("back from the one that stays", code == 0 and h.stands() == "old", out)
    code, out = h.do("open")
    ok("the one from before opens", code == 0 and line(out, "version") == VERSION, out)
    code, out = h.do("close", change=[ALONE])
    ok("and closes", code == 0 and ours() == 0, out)
    h.no_index("at the end")


def drawers():
    """The processes of our window: those with no word, and those that draw a message. Each with the number of the one that started it."""
    ask = "Get-CimInstance Win32_Process -Filter \"Name='mail-app.exe'\" | ForEach-Object { '' + $_.ProcessId + ' ' + $_.ParentProcessId + ' ' + $_.CommandLine }"
    lines = [l.split(" ", 2) for l in subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True).stdout.splitlines() if l.strip()]
    of = lambda draws: {int(a): int(b) for a, b, c in lines if (" --" in c.replace("--tray", "")) == draws}
    return of(False), of(True)


def memory(when):
    """Says how much memory the program and the process that draws messages use. It is only said, and nothing is asked of it."""
    first, draw = drawers()
    for what, pids in (("the program", first), ("the one that draws", draw)):
        for p in pids:
            ask = f"$p = Get-Process -Id {p}; '' + $p.WorkingSet64 + ' ' + $p.PrivateMemorySize64 + ' ' + $p.PeakWorkingSet64"
            n = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True).stdout.split()
            said = "in memory {:.0f} MB, its own {:.0f} MB, at most {:.0f} MB".format(*(int(x) / 1e6 for x in n)) if len(n) == 3 else "not measured"
            print(f"    MEMORY {when}, {what}: {said}", flush=True)


def goes_on():
    """One program of ours runs. It can have one process that draws messages: from 0.1.9 that starts with the program and ends with it."""
    first, draw = drawers()
    return len(first) == 1 and len(draw) <= 1 and set(draw.values()) <= set(first) and ours() == len(first) + len(draw)


def page():
    """A message in HTML is open, so the program is two processes. Closing waits for both, and one that is left does not keep the program shut."""
    h = Computer("page", SIZE)
    eml = h.top / "eml"
    eml.mkdir()
    (eml / "1.eml").write_bytes(b"From: Ann <ann@example.test>\r\nTo: Me <me@example.test>\r\nSubject: Secretpage\r\nDate: Tue, 29 Dec 2026 10:00:00 +0000\r\nMessage-ID: <page@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<table><tr><td style='color:red'>Secretred</td><td><b>Secretbold</b></td></tr></table>\r\n")
    # Mail cannot be added to an account that has a server.
    h.mail("import", "--account", "Secretother", "--address", "me@example.test", str(eml), exe=h.exe)
    shutil.rmtree(eml)
    message = h.number("SELECT max(id) FROM messages")

    def shown(what):
        # What a version leaves for the next one, so that the same message is open again.
        h.store.with_name("mail.db.view").write_text(f"mail view 1\n1280 800\ninboxes 0\n{message} 1\n0\n", encoding="ascii", newline="\n")
        h.window()
        first, draw = drawers()
        ok(f"{what}: the message is open, and is drawn by a process of its own", len(first) == 1 and len(draw) >= 1 and set(draw.values()) <= {*first, *draw}, (len(first), len(draw)))
        memory(f"{what}, with a message in HTML open")
        return first, draw

    def both(what):
        shown(what)
        began = time.monotonic()
        code, out = h.do("close", change=[ALONE])
        ok(f"{what}: both end when it is asked to close", code == 0 and ours() == 0 and not h.wal(), out)
        print(f"      closed in {time.monotonic() - began:.1f} s", flush=True)
        code, out = h.do("open")
        ok(f"{what}: it opens again", code == 0 and len(drawers()[0]) == 1, out)
        code, out = h.do("close", change=[ALONE])
        ok(f"{what}: and closes", code == 0 and ours() == 0, out)

    def one_left(what, before=False):
        # The window ends the process that draws for it, also one that hangs. So this one belongs to no window, as after a window that was ended by force.
        shown(what)
        slow = subprocess.Popen([str(h.program / "mail-app.exe"), "--place-messages"], env=h.env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        code, out = h.do("close", change=[ALONE, (b"CLOSING = 90  #", b"CLOSING = 10  #")])
        ok(f"{what}: it is said that not all has ended, and nothing is forced", code == 2 and "did not close in time. Nothing was forced" in out and slow.poll() is None and set(drawers()[1]) == {slow.pid} and not drawers()[0], out)
        code, out = h.go()
        ok(f"{what}: and nothing is changed", code == 2 and "the program runs" in out, out)
        if before:
            code, out = h.end(h.start("same", "open"), False)
            ok(f"{what}: the helper from before opens nothing now", code == 2 and "no window came" in out, out)
        code, out = h.do("open")
        ok(f"{what}: the window opens beside the one that is left", code == 0 and len(drawers()[0]) == 1 and slow.poll() is None, out)
        slow.stdin.close()
        slow.wait(20)
        code, out = h.do("close", change=[ALONE])
        ok(f"{what}: and the program closes", code == 0 and ours() == 0, out)

    title("what is installed")
    both("installed")
    one_left("installed", True)
    # Add "new" for a version with a newer format.
    for which in ("tray",):
        title(f"with format {ABOUT[which]['store']}")
        h.fresh()
        code, out = h.go(package=which, version=ABOUT[which]["version"], number=ABOUT[which]["store"])
        ok("it is put in place", code == 0, out)
        h.is_well("forward", which)
        both(which)
        one_left(which)
        h.no_index(f"{which}, opened and closed four times")
        code, out = h.do("back", "anyway")
        ok("back", code == 0 and h.stands() == "old", out)
        code, out = h.do("open")
        ok("the one from before opens again", code == 0 and line(out, "version") == HERE_IS, out)
        code, out = h.do("close", change=[ALONE])
        ok("and closes", code == 0 and ours() == 0, out)
        h.no_index("after the way back")


def level():
    """The new version has the same format. Then nothing is written in the store, and the old program can go on with all that was done."""
    h = Computer("level", SIZE)
    more = dict(package="tray", version=ABOUT["tray"]["version"], number=F1)
    ok("the one that comes has the same format", ABOUT["tray"]["store"] == F1)
    title("the number that was said has to be right")
    for what, words in ("the package has the same format, and a newer was meant", {**more, "number": F2}), ("the package has a newer format, and the same was meant", dict(number=F1)):
        code, out = h.go(**words)
        ok(f"{what}: no", code == 2 and "another format than was meant" in out and "nothing was changed" in out, out)
        h.is_well(what, "old")

    title("ended at every step")
    steps = [s for s in FORWARD if s != "in: the store is to be changed"]
    for where, change in [("in the middle of unpacking", HALF)] + [(f"{'before' if b else 'after'} it noted `{s}`", cut(s, b)) for s in steps for b in (True, False)]:
        for how in "back", "undo", "go-on":
            nothing, early = where == f"before it noted `{steps[0]}`", "middle" in where or steps[0] in where
            code, out = h.go(change=[change], **more)
            ok(f"cut off {where}", code == 9, (code, out))
            for n in 1, 2:
                code, out = h.do(how)
                ok(f"`{how}` ends it ({n})", code == 0 or nothing and code == 2 or how == "go-on" and early and n == 1 and "Begin again" in out, out)
                h.is_well(where, "tray" if how == "go-on" and not early else "old")
            if h.stands() == "tray": h.back("back to the start")
    for step in "back: the new program is to be put aside", "back: the old program is to be put in its place", "back: done":
        for b in True, False:
            for how in "back", "go-on":
                code, out = h.go(**more)
                ok("in place again", code == 0, out)
                code, out = h.do("back", change=[cut(step, b)])
                ok(f"cut off {'before' if b else 'after'} it noted `{step}`", code == 9, (code, out))
                code, out = h.do(how)
                ok(f"`{how}` ends it", code == 0, out)
                stays = how == "go-on" and b and step.endswith("put aside")
                h.is_well("after that", "tray" if stays else "old")
                if stays: h.back("back to the start")

    title("used, and then back")
    code, out = h.go(show=True, **more)
    ok("it is put in place", code == 0 and f"with format {F1}" in out and "and it is whole: yes" in out, out)
    h.is_well("forward", "tray")
    h.no_index("right after the change")
    code, out = h.go(**more)
    ok("it is not done twice", code == 2 and "in place already" in out, out)
    code, out = h.do("undo")
    ok("`undo` takes it back when nobody used it", code == 0, out)
    h.is_well("undo", "old")
    code, out = h.go(**more)
    ok("in place again", code == 0, out)
    code, out = h.do("open")
    ok("it opens", code == 0 and line(out, "version") == ABOUT["tray"]["version"], out)
    time.sleep(60)
    h.no_index("open for more than a minute")
    had = h.drafts()
    code, out = h.do("close", change=[ALONE])
    ok("it closes", code == 0, out)
    def stays(what):
        was = sum_of(h.store)
        code, out = h.do("undo")
        ok(f"{what}: `undo` moves nothing", code == 2 and "has been used since the copy. Nothing was moved" in out and h.stands() == "tray" and sum_of(h.store) == was, out)
    stays("only looked at")
    h.draft("Secretlevel", "tray")
    stays("a draft was written")
    code, out = h.do("lost")
    ok("nothing is lost by going back", code == 0 and "without losing anything: yes" in out, out)
    was = sum_of(h.store)
    code, out = h.do("back")
    ok("when somebody asks for it, it goes back, and the store with all that was done stays", code == 0 and h.stands() == "old" and sum_of(h.store) == was and h.drafts() == had + 1, out)
    code, out = h.do("open")
    ok("the one from before opens with the draft", code == 0 and h.drafts() == had + 1 and line(out, "version") == HERE_IS, out)
    h.do("close", change=[ALONE])
    h.no_index("after the way back")
    global red
    was, seen = red, h.store.with_name("mail.db.search-wal")
    seen.write_bytes(b"")
    h.no_index("MISTAKE: one is there")
    found, red = red > was, was
    seen.unlink()
    print(f"{'SEEN ' if found else 'RED  '} an index beside the store", flush=True)
    red += not found

    title("used after a cut")
    h.fresh()
    code, out = h.go(change=[cut("in: the store is to be compared", False)], **more)
    ok("cut off when it stood there", code == 9 and h.stands() == "tray", (code, out))
    h.draft("Secretcut", "tray")
    stays("used after a cut")
    code, out = h.do("go-on")
    ok("`go-on` lets it stay", code == 0 and h.stands() == "tray" and h.drafts() == had + 2, out)
    stays("and after that")
    code, out = h.do("undo", change=[(b"        if not is_same(j): raise Stop(says)\n        return\n", b"        return\n")])
    ok("without the look at the store it would have gone back, so that look is what stops it", code == 0 and h.stands() == "old", out)


U = __import__("ctypes").WinDLL("user32")


def boxes(title="Blood Mail"):
    """The message boxes that are seen, each with what it says."""
    import ctypes
    from ctypes import wintypes as w
    U.SendMessageW.restype, U.SendMessageW.argtypes = ctypes.c_ssize_t, (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
    U.PostMessageW.argtypes, U.GetDlgItem.restype, U.GetDlgItem.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM), w.HWND, (w.HWND, ctypes.c_int)
    found, call = [], ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def one(h, _):
        room, kind = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(60)
        U.GetWindowTextW(w.HWND(h), room, 300)
        U.GetClassNameW(w.HWND(h), kind, 60)
        if room.value == title and kind.value == "#32770" and U.IsWindowVisible(w.HWND(h)):
            text = ctypes.create_unicode_buffer(1000)
            U.GetWindowTextW(w.HWND(U.GetDlgItem(h, 0xFFFF)), text, 1000)
            found.append((h, text.value))
        return True
    U.EnumWindows(call(one), 0)
    return found


def wait_box(most=30):
    end = time.monotonic() + most
    while time.monotonic() < end:
        if b := boxes(): return b[0]
        time.sleep(0.25)
    return None, ""


def own():
    """The way back that the owner takes himself, from the shortcut in the Start menu, as he sees it."""
    import ctypes, threading
    from ctypes import wintypes as w
    h = Computer("own", SIZE)
    was, now = HERE_IS, ABOUT["tray"]["version"]
    file = h.top / "came.pyw"
    file.write_bytes(join("own", was, now))
    print("SUM own", sum_of(file), flush=True)
    link, there = h.top / "roam/Microsoft/Windows/Start Menu/Programs" / f"G\u00e5 tilbage til Blood Mail {was}.lnk", h.work / f"back to {was}.pyw"

    blinks = set()

    def consoles():
        found, call = set(), ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

        def one(b, _):
            kind = ctypes.create_unicode_buffer(60)
            U.GetClassNameW(w.HWND(b), kind, 60)
            if kind.value in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS") and U.IsWindowVisible(w.HWND(b)): found.add(b)
            return True
        U.EnumWindows(call(one), 0)
        return found

    def apps(): return set(re.findall(r'"mail-app.exe","(\d+)"', subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq mail-app.exe"], capture_output=True, text=True).stdout))

    def altered(*pairs):
        """The same file with something in it changed, where the shortcut finds it."""
        text = file.read_bytes()
        for a, b in pairs:
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        there.write_bytes(text)

    def noted(): return json.loads((h.work / "new-format.json").read_text())["step"]

    def run(word):
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(file), word], env=h.env, stdin=subprocess.DEVNULL, capture_output=True)
        out = r.stdout.decode("utf-8", "replace").replace("\r", "")
        said.append(out)
        return r.returncode, out

    def click():
        """As a click on it in the Start menu."""
        keep = dict(os.environ)
        os.environ.update(h.env)
        try: os.startfile(link)
        finally:
            os.environ.clear()
            os.environ.update(keep)
        return wait_box()

    def answer(b, yes):
        U.PostMessageW(b, 0x111, 6 if yes else 7, 0)
        time.sleep(1)

    def end(most=240):
        """What it says when it is done. Until then no black window for a program may be seen."""
        stop, before, b, text = time.monotonic() + most, consoles(), None, ""
        while time.monotonic() < stop and not b:
            blinks.update(consoles() - before)
            if x := boxes(): b, text = x[0]
            time.sleep(0.02)
        if b: U.PostMessageW(b, 0x111, 2, 0)  # its only button
        time.sleep(2)
        return text

    title("before the change")
    code, out = run("put")
    ok("there is no shortcut to a version that nobody has left", code == 2 and not link.exists() and not there.exists(), out)
    code, out = h.go(package="tray", version=now, number=F1)
    ok("the change is made", code == 0 and h.stands() == "tray", out)
    code, out = run("put")
    ok("the shortcut is made", code == 0 and link.exists() and sum_of(there) == sum_of(file), out)
    (h.work / "left.json").write_text('{"window": true, "daemon": false}')
    code, out = h.do("open")
    ok("the new one is open", code == 0 and line(out, "version") == now, out)

    title("by accident")
    b, text = click()
    ok("it asks, and says what it does", b and f"tilbage til Blood Mail {was}?" in text and "mails, kladder og indstillinger bliver" in text, text)
    ok("no is chosen beforehand", U.SendMessageW(b, 0x400, 0, 0) & 0xFFFF == 7)
    answer(b, False)
    ok("after a no nothing is closed or moved", not boxes() and ours() > 0 and h.stands() == "tray" and link.exists() and not (h.work / "own.log").exists())
    b, text = click()
    U.PostMessageW(b, 0x10, 0, 0)
    time.sleep(1)
    # Windows gives a question with yes and no no way to be closed, so it stays until it is answered.
    ok("the question cannot be closed without an answer", len(boxes()) == 1 and ours() > 0 and h.stands() == "tray")
    answer(b, False)

    title("a message is on its way out")
    n = str(json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"][0]["draft"])
    had = apps()
    b, text = click()
    h.mail("send", n, exe=h.exe)
    U.PostMessageW(b, 0x111, 6, 0)
    time.sleep(0.5)
    text = end()
    ok("it says so before anything is closed", "ved at blive sendt" in text and "Intet er ændret" in text and h.stands() == "tray" and had <= apps(), (text, had, apps()))
    took = h.mail("undo", "--json", exe=h.exe, may_fail=True)
    ok("it can still be taken back", took.returncode == 0 and any(str(d["draft"]) == n for d in json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"]) and sum(a["outbox"] for a in json.loads(h.mail("status", "--json", exe=h.exe).stdout)["status"]) == 0, (took.stdout, took.stderr))
    # It is sent between the question to the program and its end.
    altered((b"if leaves_now(): return WAITS", b"pass"))
    b, text = click()
    h.mail("send", n, exe=h.exe)
    U.PostMessageW(b, 0x111, 6, 0)
    time.sleep(0.5)
    text = end()
    ok("one that came after that is seen too, nothing is moved, and the new one is open again", ("er åbnet igen" in text or "Blood Mail er, som den var" in text) and h.stands() == "tray" and ours() > 0 and noted() == "done", text)
    print("    " + text.replace("\n", " "), flush=True)
    there.write_bytes(file.read_bytes())
    h.quit()
    # The invented server never answers, so what was sent is taken out of the line here.
    h.write("DELETE FROM posts", "UPDATE drafts SET gone = 0")

    title("he goes back")
    h.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretown", "--body", "x", exe=h.exe)
    h.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretplanned", "--body", "x", exe=h.exe)
    last = str(h.number("SELECT max(id) FROM drafts"))
    h.mail("send", last, "--at", "in 6 hours", exe=h.exe)
    h.store.with_name("mail.db.choices").write_text("stays yes\nstay-told yes\n", encoding="ascii")
    h.do("open") if (h.work / "left.json").exists() else h.window()
    drafts, letters, secrets_, choices = h.drafts(), h.number("SELECT count(*) FROM messages"), h.secrets(), h.store.with_name("mail.db.choices").read_bytes()
    began = time.monotonic()
    b, text = click()
    answer(b, True)
    text = end()
    print(f"      it took {time.monotonic() - began:.0f} s", flush=True)
    ok("it says that it is done", f"Du har nu Blood Mail {was} igen" in text, text)
    ok("the one from before stands there, and its window is open", h.stands() == "old" and ours() > 0 and bool(seen_windows()[0]))
    said_ = h.mail("status", "--json", exe=h.exe)
    ok("it can read the store", said_.returncode == 0)
    ok("the mail, the drafts and the choices are there", h.drafts() == drafts and h.number("SELECT count(*) FROM messages") == letters and h.secrets() == secrets_ and h.store.with_name("mail.db.choices").read_bytes() == choices, (h.drafts(), drafts))
    ok("what was planned is still planned, once", len(json.loads(h.mail("scheduled", "--json", exe=h.exe).stdout)["scheduled"]) == 1)
    ok("the shortcut is gone, and so is its file", not link.exists() and not there.exists())
    log = (h.work / "own.log").read_text("utf-8")
    said.append(log)
    print("\n".join("    " + x for x in log.splitlines()), flush=True)

    title("once more, when it has been done")
    subprocess.Popen([str(pathlib.Path(sys.executable).with_name("pythonw.exe")), "-I", "-X", "utf8", str(file)], env=h.env)
    b, text = wait_box()
    answer(b, True)
    text = end()
    ok("it does nothing", "ikke den udgave" in text and h.stands() == "old" and ours() > 0, text)
    code, out = h.do("close", change=[ALONE])
    h.quit() if ours() else None
    h.write("DELETE FROM posts")

    title("cut off in the middle, and taken up again with the same shortcut")
    h.fresh()
    code, out = h.go(package="tray", version=now, number=F1)
    ok("the change is made again", code == 0 and h.stands() == "tray", out)
    whole = file.read_bytes()
    for step in "back: the new program is to be put aside", "back: the old program is to be put in its place":
        a, b_ = cut(step, False)
        assert whole.count(a) == 1
        file.write_bytes(whole.replace(a, b_))
        code, out = run("put")
        ok("the shortcut is made", code == 0, out)
        b, text = click()
        answer(b, True)
        for _ in range(240):
            if not json.loads((h.work / "new-format.json").read_text())["step"] == "done": break
            time.sleep(0.5)
        time.sleep(3)
        ok(f"it was cut off at `{step}`", json.loads((h.work / "new-format.json").read_text())["step"] == step and not boxes())
        there.write_bytes(whole)
        b, text = click()
        answer(b, True)
        text = end()
        ok("the same shortcut ends it", f"Du har nu Blood Mail {was} igen" in text and h.stands() == "old" and ours() > 0, text)
        h.quit()
        file.write_bytes(whole)
        h.fresh()
        code, out = h.go(package="tray", version=now, number=F1)
        ok("and forward again", code == 0 and h.stands() == "tray", out)

    title("a file of the program is held by another program")
    aside = h.program.parent / f"Blood Mail {was} before format {F1}"
    code, out = run("put")
    ok("the shortcut is made", code == 0, out)
    h.window()
    held = open(h.program / "mail.exe", "rb")
    began = time.monotonic()
    b, text = click()
    answer(b, True)
    text = end()
    print(f"      it took {time.monotonic() - began:.0f} s", flush=True)
    ok("the first move cannot be made: the new one stands there and is open", "Blood Mail er, som den var" in text and h.stands() == "tray" and ours() > 0 and bool(seen_windows()[0]) and noted() == "done" and link.exists(), (text, noted()))
    held.close()
    held = open(aside / "mail.exe", "rb")
    b, text = click()
    answer(b, True)
    text = end()
    ok("the second cannot be made: he is told to choose the same again", "i Startmenuen igen" in text and h.stands() is None and ours() == 0 and link.exists(), text)
    held.close()
    b, text = click()
    answer(b, True)
    text = end()
    ok("and then it is done", f"Du har nu Blood Mail {was} igen" in text and h.stands() == "old" and ours() > 0, text)
    h.quit()
    h.fresh()
    code, out = h.go(package="tray", version=now, number=F1)
    ok("and forward again", code == 0 and h.stands() == "tray", out)
    code, out = run("put")
    h.window()
    held = open(h.program / "mail.exe", "rb")
    b, text = click()
    threading.Timer(35, held.close).start()
    answer(b, True)
    text = end()
    ok("one that is held for 35 seconds is waited for", f"Du har nu Blood Mail {was} igen" in text and h.stands() == "old" and ours() > 0, text)
    h.quit()
    h.fresh()
    code, out = h.go(package="tray", version=now, number=F1)
    ok("and forward again", code == 0 and h.stands() == "tray", out)

    title("nothing can be written in the log")
    code, out = run("put")
    h.window()
    (h.work / "own.log").rename(h.top / "own.log")
    (h.work / "own.log").mkdir()
    b, text = click()
    answer(b, True)
    text = end()
    ok("he is told, and nothing is closed or moved", "Skriv til os" in text and h.stands() == "tray" and ours() > 0, text)
    (h.work / "own.log").rmdir()
    code, out = h.do("close", change=[ALONE])
    ok("the program closes", code == 0 and ours() == 0, out)

    title("the one from before is not whole")
    code, out = run("put")
    aside = h.program.parent / f"Blood Mail {was} before format {F1}"
    (aside / "mail-app.exe").rename(h.top / "held")
    h.window()
    b, text = click()
    answer(b, True)
    text = end()
    ok("nothing is closed or moved, and he is told to write", "Skriv til os" in text and h.stands() == "tray" and ours() > 0, text)
    (h.top / "held").rename(aside / "mail-app.exe")
    code, out = h.do("close", change=[ALONE])
    ok("the program closes", code == 0 and ours() == 0, out)
    code, out = run("take")
    ok("both can be taken away again", code == 0 and not link.exists() and not there.exists(), out)
    ok("no black window was seen at any time", not blinks, len(blinks))


def large():
    # As many messages as a real owner has, when a large store is asked for.
    letters = 33_000 if SIZE >= 2_000_000_000 else 3000
    h = Computer("large", SIZE, bulk=letters)
    ok("the store is large", h.store.stat().st_size >= 1_000_000_000, h.store.stat().st_size)
    half = pathlib.Path(str(h.store) + ".next")
    for who in "the command that changes the store", "all of it, then back", "all of it, then go-on":
        title(f"{who} is ended in the middle of the change")
        p = h.start("newer", *h.words())
        while p.poll() is None and not (half.exists() and half.stat().st_size > h.store.stat().st_size // 2): time.sleep(0.02)
        ok("it is in the middle", p.poll() is None)
        if who.startswith("the command"):
            subprocess.run(["taskkill", "/F", "/IM", "mail.exe"], capture_output=True)
            code, out = h.end(p, False)
            ok("it goes back by itself", code == 2 and "nothing was changed" in out, out)
            h.is_well(who, "old")
            continue
        p.kill()
        h.end(p, False)
        for _ in range(40):
            if ours() == 0: break
            time.sleep(0.25)
        ok("nothing of it goes on alone, and the store is as it was", ours() == 0 and sum_of(h.store) == h.now)
        code, out = h.do(who.rsplit(" ", 1)[1])
        ok("it is ended", code == 0, out)
        h.is_well(who, "old" if "back" in who else "new")
    h.back("back to the start")
    for p in h.store.parent.glob("mail.db.original-*"):
        if p.name not in h.lies["original"]: p.unlink()
    title("to the end")
    free, began = shutil.disk_usage(TOP).free, time.monotonic()
    code, out = h.go(show=True)
    ok("forward", code == 0, out)
    print(f"      `in` took {time.monotonic() - began:.1f} s for {h.now and h.store.stat().st_size / 1e9:.2f} GB, and the disk has {(free - shutil.disk_usage(TOP).free) / 1e9:.2f} GB less", flush=True)
    h.is_well("forward", "new")
    ok("all messages are there", h.number("SELECT count(*) FROM messages") == letters + 3)
    (h.work / "left.json").write_text('{"window": true, "daemon": false}')
    code, out = h.do("open")
    ok("the new window opens and stays", code == 0 and f"messages {letters + 3}," in out, out)
    h.do("close", change=[ALONE])
    began = time.monotonic()
    code, out = h.do("back", show=True)
    ok("back", code == 0, out)
    print(f"      `back` took {time.monotonic() - began:.1f} s", flush=True)
    h.is_well("back", "old")


def breaks():
    """Each of these is a mistake in newer.py. The tries have to see it, or they say nothing."""
    global red, reds
    h = Computer("breaks", SIZE)
    def once():
        code, out = h.go(change=[HALF])
        ok("cut off in the middle", code == 9, out)
        h.do("go-on")
        h.is_well("the middle", "old")
        if h.stands() != "old": return
        code, out = h.go(change=[] if h.break_it and h.break_it[0] == COMPARED else [(COMPARED, HARM)])
        h.is_well("rows are gone", "old")
        if h.stands() == "new": return
        code, out = h.go()
        h.is_well("forward", "new")
        h.mail("status", exe=h.exe)
        code, out = h.do("undo")
        ok("undo after use: it stays", h.stands() == "new", out)
        h.draft("Secretlater", "new")
        code, out = h.do("back")
        ok("work that is only there: it stays", h.stands() == "new", out)
        h.do("back", "anyway")
        h.is_well("back", "old")
    keep = h.top.with_name("as it was")
    shutil.copytree(h.top, keep)
    for what, sees, change in (
        ("none", None, None),
        ("half a program counts as a whole one", "the middle: all of", (b"    try: return bool(files) and all((folder / n).is_file() and sum_of(folder / n) == s for n, s in files.items())", b"    try: return folder.is_dir() and (folder.name != 'Blood Mail' or all((folder / n).is_file() and sum_of(folder / n) == s for n, s in files.items()))")),
        ("the tables are not compared", "rows are gone: ", (b"    if differs: raise", b"    j['here only'] = here_only(STORE)\n    if False: raise")),
        ("it is not looked at what would be lost", "work that is only there", (b"        if not anyway: none_lost(j)\n", b"")),
        ("it goes back by itself after use", "undo after use: it stays", (b"    if by_itself and here not in (\"old\", None): none_used(j)\n", b"")),
        ("the store is not put back", "back: the store is byte for byte", (b'        mark_newer(j, "back: the new store is to be put aside")\n', b"        mark_newer(j, 'back: done')\n        return\n")),
        ("a copy from before is cleaned up", "forward: what swap.py left", (b"    mark_newer(j, \"done\")\n", b"    for p in STORE.parent.glob('mail.db.original-*'): p.unlink()\n    mark_newer(j, \"done\")\n")),
        ("the note of swap.py is used", "the middle: what swap.py left", (b'NEWER = WORK / "new-format.json"', b"NEWER = NOTE")),
    ):
        title(f"MISTAKE: {what}")
        shutil.rmtree(h.top)
        shutil.copytree(keep, h.top)
        h.break_it, was, red, reds, h.now = change, red, 0, [], sum_of(h.store)
        try: once()
        except Exception as e: ok("it went on", False, type(e).__name__)
        found, red = red, was
        # The lines above are of something that was broken on purpose.
        good = found == 0 if sees is None else any(x.startswith(sees) for x in reds)
        print(f"{'SEEN ' if good else 'RED  '} {what}: {found} lines were red, the first is `{(reds or ['none'])[0]}`", flush=True)
        red += not good


try: {"cuts": cuts, "used": used, "refused": refused, "chain": chain, "tray": tray, "sent": sent, "own": own, "page": page, "level": level, "large": large, "breaks": breaks}[WHAT]()
finally:
    if ours(): print(f"      {ours()} of ours still run", flush=True)
left = subprocess.run(["schtasks", "/Query", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
ok("no hidden task is left", "blood-mail-swap" not in left)
hidden = [w for w in ("secret", "example.test", str(TOP).lower(), os.environ["USERNAME"].lower()) if w in "\n".join(said).lower()]
ok("no mail, address, name or path was written", not hidden, len(hidden))
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
