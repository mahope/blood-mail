# Tries same.py in Windows, with two released versions that have the same format of the store and invented mail. First the released 0.1.3 is changed
# to the older of the two with swap.py, so everything that lies there is what lies on a real computer after that. For a machine that is thrown away.
# Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-same.py FOLDER OLD NEW cuts|used|refused|large|breaks GIGABYTES
import pathlib, random, sys

HERE = pathlib.Path(__file__).resolve().parent
TOP, OLD, LATER, WHAT, SIZE = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).resolve(), pathlib.Path(sys.argv[3]).resolve(), sys.argv[4], sys.argv[5]
# What try-swap.py has for a computer of its own is used as it is: everything but its own tries.
text = (HERE / "try-swap.py").read_text("utf-8")
first, rest = text.split("\ndef steps():\n")
setup = rest[rest.index("\nTOP.mkdir(parents=True)\n"):rest.index('\ntry: {"steps": steps')]
argv = sys.argv
sys.argv = [argv[0], argv[1], argv[2], WHAT, SIZE]
exec(first)
exec(setup)
sys.argv = argv
with tarfile.open(LATER) as t: (TOP / "ask-new.exe").write_bytes(t.extractfile("mail.exe").read())
about = json.loads(subprocess.run([str(TOP / "ask-new.exe"), "version", "--json"], capture_output=True, check=True).stdout)
V1, V2, LATER_SUM = VERSION, about["version"], sum_of(LATER)
ok(f"from {V1} to {V2}, both with format {FORMAT}", V1 != V2 and about["store"] == FORMAT)
print(f"SUM {V1} {NEW_SUM}\nSUM {V2} {LATER_SUM}", flush=True)
JOINED = {n: subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "join.py"), *w], capture_output=True, check=True).stdout for n, w in (("same", ["same"]), ("copy", ["copy", V2]))}
for n, b in JOINED.items(): print("SUM", n, hashlib.sha256(b).hexdigest(), flush=True)
BEFORE, AFTER = b"    pass  # the trial ends it before this is noted\n", b"    pass  # the trial ends it after this is noted\n"
SOURCE = JOINED["same"].decode()
FORWARD = ["in: the new program is to be unpacked", "in: the old program is to be put aside", "in: the new program is to be put in its place", "in: the store is to be compared", "done"]
BACKWARD = ["back: the new program is to be put aside", "back: the old program is to be put in its place", "back: done"]
assert set(FORWARD + BACKWARD) == set(re.findall(r'mark\(j, "([^"]+)"\)', SOURCE))


def files_of(archive):
    with tarfile.open(archive) as t: return {m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}


FILES = {V1: files_of(OLD), V2: files_of(LATER)}
def tree(top): return {p.relative_to(top).as_posix(): sum_of(p) for p in sorted(top.rglob("*")) if p.is_file()} if top.exists() else None


class Computer(Home):
    """As after the change with swap.py: its note, the program from before, the copy, and the copy that the program made itself."""

    def __init__(self, name, size=0, bulk=0, break_it=None):
        super().__init__(name, size, bulk=bulk)
        self.break_it = break_it
        self.exe = self.program / "mail.exe"
        self.window()
        code, out = self.swap("close", change=[ALONE], show=False)
        ok("0.1.3 was open and closes", code == 0, out)
        self.copy()
        code, out = self.put(show=False)
        ok(f"swap.py puts {V1} in its place", code == 0 and "in place: " + V1 in out, out)
        self.same("open")
        code, out = self.same("close", change=[ALONE], show=False)
        ok(f"{V1} has been open and is closed", code == 0 and ours() == 0, out)
        self.work = self.top / "blood-mail-swap"
        self.fresh()
        self.lies = self.what_lies()
        ok("what swap.py left lies there", self.lies["note"] is not None and self.lies["0.1.3"] and self.lies["copy"] and self.lies["original"], {k: bool(v) for k, v in self.lies.items()})

    def what_lies(self):
        return {"note": tree(self.work).get("swap.json"), "0.1.3": tree(self.program.parent / f"Blood Mail 0.1.3 before {V1}"), "copy": sum_of(self.copies / self.name / "mail.db"),
                "original": {p.name: sum_of(p) for p in self.store.parent.glob("mail.db.original-*")}}

    def start(self, name, *words, change=None):
        if name not in JOINED: return super().start(name, *words, change=change)
        text = JOINED[name]
        for a, b in [*(change or []), *([self.break_it] if self.break_it and name == "same" else [])]:
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)
        p.stdin.write(text)
        p.stdin.close()
        return p

    def same(self, *words, change=None, show=False): return self.end(self.start("same", *words, change=change), show)

    def fresh(self):
        """A new copy, beside the one that belongs to swap.py."""
        had = {p.name for p in self.copies.iterdir()}
        code, out = self.end(self.start("copy", "40"), False)
        names = {p.name for p in self.copies.iterdir()} - had
        ok("the joined copy.py makes a copy of what a hand-made place has", code == 0 and "all of it: GREEN" in out and len(names) == 1, out)
        if code: sys.exit("RED   without a copy there is nothing more to try")
        self.last, self.now = names.pop(), sum_of(self.store)
        time.sleep(1)  # the name has only seconds in it

    def fresh_file(self):
        """Only the file in the last copy, when the installed program would change the store that it is of."""
        shutil.copy2(self.store, self.copies / self.last / "mail.db")

    def go(self, *, archive=None, want=None, version=V2, installed=V1, copy=None, **more): return self.same("in", str(archive or LATER), want or LATER_SUM, version, installed, copy or self.last, **more)

    def stands(self):
        """The version whose files all stand where the program belongs, and no others but its own folder for newer ones."""
        now = {n: s for n, s in (tree(self.program) or {}).items() if not n.startswith("versions/")}
        return next((v for v, f in FILES.items() if f == now), None)

    def is_well(self, what, version, store=True):
        ok(f"{what}: all of {version} stands there, and only that", self.stands() == version, self.stands())
        if store: ok(f"{what}: the store is byte for byte as it was, with format {FORMAT}", sum_of(self.store) == self.now and self.number("PRAGMA user_version") == FORMAT and not self.wal())
        lies = self.what_lies()
        ok(f"{what}: what swap.py left is as it was", lies == self.lies, [k for k in lies if lies[k] != self.lies[k]])
        ok(f"{what}: nothing is half unpacked", not list(self.program.parent.glob("* new")))

    def back(self, what, store=True):
        code, out = self.same("back")
        ok(f"{what}: `back`", code == 0 and f"in place: {V1}" in out, out)
        self.is_well(what, V1, store)


reds = []
plain_ok = ok


def ok(what, well, more=""):
    plain_ok(what, well, more)
    if not well: reds.append(what)


def cut(step, before): return [(BEFORE if before else AFTER, f"    if step == {step!r}: os._exit(9)\n".encode())]


HALF = [(b'            if f.read_bytes() != d: raise Stop("a file was not written well")\n', b"            if m is all[2]: os._exit(9)\n")]


def cuts():
    h = Computer("cuts", SIZE)
    points = [("in the middle of unpacking", HALF)] + [(f"{'before' if b else 'after'} it noted `{s}`", cut(s, b)) for s in FORWARD for b in (True, False)]
    for where, change in points:
        for how in "back", "go-on":
            code, out = h.go(change=change)
            ok(f"cut off {where}", code == 9, (code, out))
            if how == "back" and not where.endswith("`done`") and not where.startswith(f"before it noted `{FORWARD[0]}"):
                code, out = h.go()
                ok("it is not begun on top of that", code == 2 and "begun and not ended" in out, out)
                code, out = h.same("open")
                ok("and nothing is opened", code == 2 and ours() == 0, out)
            nothing = where == f"before it noted `{FORWARD[0]}`"
            code, out = h.same(how)
            if how == "back":
                ok("`back` ends it", code == 0 or nothing and code == 2, out)
                h.is_well(where, V1)
            else:
                done = h.stands()
                whole = "middle" not in where and FORWARD[0] not in where
                ok("`go-on` ends it", code == (0 if whole or nothing else 2) or nothing and code == 2, out)
                h.is_well(where, V2 if whole else V1)
            code, again = h.same(how)
            ok("and can be said once more", code == 0 or nothing and code == 2, again)
            ok("with the same end", h.stands() == (V1 if how == "back" or nothing or "middle" in where or FORWARD[0] in where else V2))
            if h.stands() == V2: h.back("back to the start")
    points = [(f"{'before' if b else 'after'} it noted `{s}`", cut(s, b)) for s in BACKWARD for b in (True, False)]
    for where, change in points:
        for how in "back", "go-on":
            code, out = h.go()
            ok("in place again", code == 0, out)
            h.is_well("in place again", V2)
            code, out = h.same("back", change=change)
            ok(f"cut off {where}", code == 9, (code, out))
            if how == "go-on" and where == f"before it noted `{BACKWARD[0]}`":
                code, out = h.same(how)
                ok("nothing had begun, so the new one stays", code == 0 and f"in place: {V2}" in out, out)
                h.is_well(where, V2)
                h.back("back to the start")
                continue
            for _ in range(2):
                code, out = h.same(how)
                ok(f"`{how}` ends it", code == 0 and f"in place: {V1}" in out, out)
                h.is_well(where, V1)
    title("the owner opens what stands there after a cut")
    for step, how, ends, code_is in ((FORWARD[1], "go-on", V1, 2), (FORWARD[1], "back", V1, 0), (FORWARD[3], "go-on", V2, 0), (FORWARD[3], "back", V1, 0)):
        code, out = h.go(change=cut(step, step == FORWARD[3]))
        ok("cut off", code == 9, (code, out))
        there = h.stands()
        ok("a whole program stands there", there == (V2 if step == FORWARD[3] else V1), there)
        had = h.number("SELECT count(*) FROM drafts WHERE gone = 0")
        h.window()
        h.mail("write", "--account", "1", "--subject", "Secretbetween", "--body", "x", exe=h.exe)
        code, out = h.same(how)
        ok(f"`{how}` waits while it runs", code == 2 and "the program runs" in out and h.stands() == there, out)
        h.quit()
        h.now = sum_of(h.store)
        code, out = h.same(how)
        ok(f"`{how}` ends it", code == code_is and h.stands() == ends, out)
        h.is_well(f"{there}, used, and `{how}`", ends)
        ok("the draft is there", h.number("SELECT count(*) FROM drafts WHERE gone = 0") == had + 1)
        if ends == V2: h.back("back to the start")
        h.fresh()
    title("ended by force at any time")
    random.seed(7)
    for n in range(12):
        p = h.start("same", "in", str(LATER), LATER_SUM, V2, V1, h.last)
        time.sleep(random.uniform(0.3, 4))
        p.kill()
        h.end(p, False)
        print(f"      it was at `{json.loads((h.work / 'same-format.json').read_text())['step']}`", flush=True)
        code, out = h.same("go-on" if n % 2 else "back")
        ok("it ends well, or nothing had begun", code == 0 or code == 2 and ("Begin again" in out or "nothing was put in place" in out), out)
        ok("one of the two stands there, whole", h.stands() in (V1, V2), h.stands())
        if h.stands() == V2: h.back("back to the start")
        else: h.is_well("back to the start", V1)


def used():
    h = Computer("used", SIZE)
    title("forward with the window open, and used")
    h.same("open")
    h.mail("write", "--account", "1", "--subject", "Secretnew", "--body", "x", exe=h.exe)
    code, out = h.same("see", show=True)
    ok("the window is seen", code == 0 and line(out, "the window runs") == "yes" and line(out, "version") == V1 and "drafts 2" in out, out)
    code, out = h.go()
    ok("nothing is put in place while it runs", code == 2 and "the program runs" in out and h.stands() == V1, out)
    code, out = h.same("close", change=[USED])
    ok("nothing is closed while somebody is there", code == 2 and ours() > 0, out)
    code, out = h.same("close", change=[ALONE], show=True)
    ok("it closes, and both drafts are there", code == 0 and "2 and 2, all are there: yes" in out and ours() == 0, out)
    code, out = h.go()
    ok("a copy from before the draft is not enough", code == 2 and "has changed since the copy" in out and h.stands() == V1, out)
    h.fresh()
    kept = tree(h.program / "versions")
    secrets = h.secrets()
    code, out = h.go(show=True)
    ok("it is put in place", code == 0 and f"in place: {V2}" in out and "byte for byte as it was: yes" in out, out)
    h.is_well("forward", V2)
    code, out = h.same("undo")
    ok("`undo` takes it back when nobody used it", code == 0 and f"in place: {V1}" in out, out)
    h.is_well("undo", V1)
    code, out = h.go()
    ok("it is put in place again", code == 0 and f"in place: {V2}" in out, out)
    ok("the new one has no newer version noted", not (h.program / "versions" / "state").exists())
    code, out = h.same("open", show=True)
    ok(f"the window of {V2} opens and stays, with both drafts", code == 0 and line(out, "version") == V2 and "20 s: yes" in out and "2 and 2, all are there: yes" in out, out)
    ok("it signs in with the password that is there", signs_in(90))
    ok("the passwords and their key are as they were", h.secrets() == secrets)
    code, out = h.same("back")
    ok("nothing is taken back while it runs", code == 2 and "the program runs" in out and h.stands() == V2, out)
    h.mail("write", "--account", "1", "--subject", "Secretlater", "--body", "x", exe=h.exe)
    code, out = h.same("close", change=[ALONE])
    ok("it closes, with a third draft", code == 0 and "3 and 3" in out, out)
    h.now = sum_of(h.store)
    title("back after the new one has been used")
    code, out = h.same("undo")
    ok("`undo` does nothing then", code == 2 and "has been used since the copy. Nothing was moved" in out, out)
    h.is_well("undo after use", V2)
    h.back("back after use")
    ok("the folder for newer versions is as it was", tree(h.program / "versions") == kept, (kept, tree(h.program / "versions")))
    code, out = h.same("open", show=True)
    ok(f"the window of {V1} opens, with what was written in {V2}", code == 0 and line(out, "version") == V1 and "3 and 3, all are there: yes" in out, out)
    ok("it signs in", signs_in(90))
    code, out = h.same("close", change=[ALONE])
    ok("it closes", code == 0, out)

    title("a daemon without a window")
    subprocess.Popen([str(h.exe), "daemon"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
    time.sleep(5)
    (h.work / "left.json").unlink()
    code, out = h.go()
    ok("nothing is put in place while it runs", code == 2 and "the program runs" in out, out)
    code, out = h.same("close", change=[ALONE])
    ok("it ends by itself when it is asked", code == 0 and ours() == 0, out)
    h.fresh()
    code, out = h.go()
    ok("forward once more", code == 0, out)
    h.is_well("forward once more", V2)
    code, out = h.same("open")
    ok("the daemon runs again, as the new one", code == 0 and ours() == 1 and line(out, "version") == V2, out)
    code, out = h.same("close", change=[ALONE])
    ok("and ends", code == 0 and ours() == 0, out)
    (h.work / "left.json").unlink()
    h.same("close")
    code, out = h.same("open")
    ok("one that was closed stays closed", code == 0 and "it was closed before" in out and ours() == 0, out)

    title("the new one did not end well")
    h.window()
    h.mail("write", "--account", "1", "--subject", "Secretlast", "--body", "x", exe=h.exe)
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    time.sleep(2)
    ok("there is a log beside the store", h.wal())
    was = {p.name: sum_of(p) for p in h.store.parent.glob("mail.db*") if p.name in ("mail.db", "mail.db-wal")}
    code, out = h.same("back")
    ok("it can still be taken back", code == 0 and h.stands() == V1, out)
    ok("neither the store nor its log was touched", was == {n: sum_of(h.store.parent / n) for n in was})
    ok("and nothing is lost", len(json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"]) == 4)
    h.mail("status", exe=h.exe)

    title("the way back to 0.1.3 is as before, also from the new one")
    h.fresh()
    code, out = h.go()
    ok("forward", code == 0, out)
    code, out = h.swap("back", h.name)
    ok("it says what is lost, as before", code == 2 and "Say `anyway`" in out and h.stands() == V2, out)
    code, out = h.swap("back", h.name, "anyway", show=True)
    ok("it goes back", code == 0, out)
    h.as_before("0.1.3")
    code, out = h.same("back")
    ok("after that nothing here moves it", code == 2 and "another program is in place" in out, out)
    h.as_before("after that")


def refused():
    h = Computer("refused", SIZE)
    for what, words, says in (
        ("a wrong sum", dict(want="0" * 64), "not the one that was meant"),
        ("the package of another version", dict(archive=TOP / "old.tar.gz", want=SUM), "another version in it"),
        ("a package that cannot say its format", dict(archive=TOP / "old.tar.gz", want=SUM, version="0.1.3"), "nothing was changed"),
        ("a package with another format", dict(change=[(b'if about["store"] != j["before"]["format"]: raise', b'if about["store"] + 1 != j["before"]["format"]: raise')]), "the new version uses another format"),
        ("another version is installed than was meant", dict(installed="0.1.6"), "another version is installed"),
        ("the version that is there", dict(archive=OLD, want=NEW_SUM, version=V1), "in place already"),
        ("no such copy", dict(copy="before-none"), "no such copy"),
        ("the copy that swap.py uses, from another format", dict(copy=h.name), "changed since the copy"),
        ("too little room", dict(change=[(b"LEAST = 5_000_000_000", b"LEAST = 10**15")]), "too little room"),
    ):
        code, out = h.go(**words)
        ok(f"{what}: no", code == 2 and says in out, out)
        h.is_well(what, V1)
    code, out = h.same("back")
    ok("`back` leaves it so", code == 0 and h.stands() == V1, out)

    title("another format in the store")
    code, out = h.go()
    ok("in place", code == 0, out)
    def write_format(n):
        with contextlib.closing(sqlite3.connect(h.store)) as db:
            db.execute(f"PRAGMA user_version = {n}")
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    h.back("back")
    write_format(FORMAT - 1)
    h.fresh_file()
    code, out = h.go()
    ok("a store with another format than the installed program uses: no", code == 2 and "installed program uses another format" in out and h.stands() == V1, out)
    write_format(FORMAT)
    h.fresh()
    code, out = h.go()
    ok("in place again", code == 0, out)
    write_format(FORMAT + 1)
    code, out = h.same("back")
    ok("the old one is not put on a store that is too new", code == 2 and "another format than the old program uses" in out and h.stands() == V2, out)
    write_format(FORMAT)
    # The newest is only in the log.
    subprocess.run([sys.executable, "-I", "-c", f"import sqlite3,os,sys\nd=sqlite3.connect(sys.argv[1])\nd.execute('PRAGMA journal_mode=WAL')\nd.execute('PRAGMA user_version={FORMAT + 1}')\nd.commit()\nos._exit(0)", str(h.store)])
    ok("the head of the store still has the old one", h.wal() and int.from_bytes(open(h.store, "rb").read(64)[60:], "big") == FORMAT)
    code, out = h.same("back")
    ok("that is seen in the log too", code == 2 and "in its log" in out and h.stands() == V2, out)
    write_format(FORMAT)
    h.now = sum_of(h.store)
    kept = h.program / "versions"
    kept.mkdir(exist_ok=True)
    (kept / "9.9.9").mkdir()
    shutil.copy(h.exe, kept / "9.9.9" / "mail.exe")
    (kept / "state").write_bytes(b"mail versions 1\nnow 9.9.9\nbefore 0 \nend\n")
    code, out = h.same("back")
    ok("a program that has taken a newer version by itself is left alone", code == 2 and "by itself" in out and h.stands() == V2, out)
    (kept / "state").write_bytes(f"mail versions 1\nnow 9.9.9\nbefore {FORMAT} \ntrial 1 app\nend\n".encode())
    code, out = h.same("back")
    ok("and one that is trying it", code == 2 and "not ended" in out and h.stands() == V2, out)
    shutil.rmtree(kept)
    title("a file of the one that was put aside is gone")
    aside = h.program.parent / f"Blood Mail {V1} before {V2}"
    (aside / "mail-app.exe").rename(h.top / "held")
    code, out = h.same("back")
    ok("then nothing is moved", code == 2 and "not whole. Nothing was moved" in out and h.stands() == V2, out)
    (h.top / "held").rename(aside / "mail-app.exe")
    title("a file of the new one is gone")
    h.exe.unlink()
    code, out = h.same("back")
    ok("that is when the way back is needed", code == 0, out)
    h.is_well("after that", V1)

    title("the old one had taken its version by itself")
    kept.mkdir(exist_ok=True)
    (kept / V1).mkdir()
    for n in FILES[V1]:
        (kept / V1 / n).parent.mkdir(exist_ok=True)
        shutil.copy(h.program / n, kept / V1 / n)
    (kept / "state").write_bytes(f"mail versions 1\nnow {V1}\nbefore 0 \nend\n".encode())
    was = tree(kept)
    h.fresh()
    code, out = h.go()
    ok("forward", code == 0 and h.stands() == V2 and not kept.exists(), out)
    code, out = h.same("back")
    ok("back, with all that it keeps", code == 0 and tree(kept) == was and "as it was: yes" in out, out)
    h.is_well("after that", V1)

    title("something waits to be sent")
    h.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretplan", "--body", "x", exe=h.exe)
    n = str(max(d["draft"] for d in json.loads(h.mail("drafts", "--json", exe=h.exe).stdout)["drafts"]))
    h.mail("send", n, "--at", time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400)), exe=h.exe)
    h.window()
    code, out = h.same("close", change=[ALONE])
    ok("nothing is closed", code == 2 and "at a chosen time 1" in out and ours() > 0, out)
    h.quit()
    h.fresh()
    code, out = h.go()
    ok("and nothing is put in place", code == 2 and "something waits to be sent" in out, out)
    h.is_well("after that", V1)

    title("swap.py is in the middle of something")
    note = h.work / "swap.json"
    was = note.read_bytes()
    note.write_text(json.dumps({**json.loads(was), "step": "in: unpacked"}))
    code, out = h.go()
    ok("then this does not begin", code == 2 and "swap.py has begun" in out, out)
    note.write_bytes(was)

    title("two at once")
    p = h.start("same", "see")
    codes = [h.same("see")[0] for _ in range(3)]
    h.end(p, False)
    ok("one of them says no", 2 in codes, codes)


def meanwhile(h):
    title("the owner opens the program while files are unpacked")
    go, there = h.top / "go", h.top / "there"
    for f in go, there: f.unlink(missing_ok=True)
    wait = f"    if step == {FORWARD[1]!r}:\n        open({str(there)!r}, 'w').close()\n        while not os.path.exists({str(go)!r}): time.sleep(0.1)\n".encode()
    p = h.start("same", "in", str(LATER), LATER_SUM, V2, V1, h.last, change=[(BEFORE, wait)])
    for _ in range(2400):
        if there.exists() or p.poll() is not None: break
        time.sleep(0.1)
    h.window()
    h.mail("write", "--account", "1", "--subject", "Secretmeanwhile", "--body", "x", exe=h.exe)
    h.quit()
    go.write_bytes(b"")
    code, out = h.end(p)
    ok("it is not put in place, because the store has changed", code == 2 and "has changed since the copy" in out and "nothing was changed" in out, out)
    h.now = sum_of(h.store)
    h.is_well("after that", V1)
    ok("the draft is there", h.number("SELECT count(*) FROM drafts WHERE gone = 0") == 2)


def large():
    h = Computer("large", SIZE, bulk=3000)
    ok("the store is large", h.store.stat().st_size >= 1_000_000_000, h.store.stat().st_size)
    for version, words in (V2, None), (V1, "back"), (V2, None):
        began = time.monotonic()
        code, out = h.same(words, show=True) if words else h.go(show=True)
        ok(f"to {version}", code == 0 and f"in place: {version}" in out, out)
        print(f"      that took {time.monotonic() - began:.1f} s for {h.store.stat().st_size / 1e9:.2f} GB", flush=True)
        h.is_well(f"to {version}", version)
        ok("all messages are there", h.number("SELECT count(*) FROM messages") == 3003)
        (h.work / "left.json").write_text('{"window": true, "daemon": false}')
        code, out = h.same("open")
        ok(f"the window of {version} opens and stays", code == 0 and line(out, "version") == version, out)
        code, out = h.same("close", change=[ALONE])
        ok("and closes", code == 0 and ours() == 0, out)
        h.fresh()
    h.back("back at last")
    meanwhile(h)


def breaks():
    """Each of these is a mistake in same.py. The tries above have to see it, or they say nothing."""
    global red, reds
    h = Computer("breaks", SIZE)
    def once():
        code, out = h.go(change=HALF)
        ok("cut off in the middle", code == 9, out)
        h.same("go-on")
        h.is_well("the middle", V1)
        if h.stands() != V1: return
        h.go(change=cut(FORWARD[2], False))
        h.same("back")
        h.is_well("between the two", V1)
        code, out = h.go()
        h.is_well("forward", V2)
        with contextlib.closing(sqlite3.connect(h.store)) as db: db.execute(f"PRAGMA user_version = {FORMAT + 1}")
        code, out = h.same("back")
        ok("another format: it stays", h.stands() == V2, out)
        with contextlib.closing(sqlite3.connect(h.store)) as db: db.execute(f"PRAGMA user_version = {FORMAT}")
        h.mail("status", exe=TOP / "ask-new.exe")
        h.now = sum_of(h.store)
        code, out = h.same("undo")
        ok("undo after use: it stays", h.stands() == V2, out)
        h.back("back")
    keep = h.top.with_name("as it was")
    shutil.copytree(h.top, keep)
    for what, sees, change in (
        ("none", None, None),
        ("half a program counts as a whole one", "the middle: all of", (b"    try: return bool(files) and all((folder / n).is_file() and sum_of(folder / n) == s for n, s in files.items())", b"    try: return folder.is_dir() and (folder.name != 'Blood Mail' or all((folder / n).is_file() and sum_of(folder / n) == s for n, s in files.items()))")),
        ("the format is not looked at before going back", "another format: it stays", (b'if told(path)["store"] != store_format(): raise', b"if False: raise")),
        ("it goes back by itself after use", "undo after use: it stays", (b"    if by_itself and here not in (", b"    if False and here not in (")),
        ("the old program is not put back after a cut between the two", "between the two: all of", (b"        must_be_closed(also_log=False)\n        move(old, PROGRAM)\n", b"        must_be_closed(also_log=False)\n")),
        ("something is written in the store", "forward: the store is byte for byte", (b"    if compares: compare(j)\n", b"    open(STORE, 'ab').write(bytes(4096))\n    if compares: pass\n")),
        ("the program from before that is cleaned up", "forward: what swap.py left", (b"    mark(j, \"done\")\n", b"    shutil.rmtree(next(PROGRAMS.glob('Blood Mail 0.1.3 before*')), ignore_errors=True)\n    mark(j, \"done\")\n")),
        ("the note of swap.py is used", "the middle: what swap.py left", (b'SAME = WORK / "same-format.json"', b"SAME = NOTE")),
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


try: {"cuts": cuts, "used": used, "refused": refused, "large": large, "breaks": breaks}[WHAT]()
finally:
    if ours(): print(f"      {ours()} of ours still run", flush=True)
left = subprocess.run(["schtasks", "/Query", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
ok("no hidden task is left", "blood-mail-swap" not in left)
hidden = [w for w in ("secret", "example.test", str(TOP).lower(), os.environ["USERNAME"].lower()) if w in "\n".join(said).lower()]
ok("no mail, address, name or path was written", not hidden, len(hidden))
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
