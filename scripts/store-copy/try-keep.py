# Tries keep.py in Windows with invented files. Every line that begins with RED is a mistake.
#     python -I -X utf8 try-keep.py FOLDER
import contextlib, hashlib, msvcrt, os, pathlib, re, shutil, subprocess, sys, time

HERE, TOP = pathlib.Path(__file__).resolve().parent, pathlib.Path(sys.argv[1])
TEXT = (HERE / "keep.py").read_bytes().replace(b"\r\n", b"\n")
red, said, n = 0, [], 0
print("SUM", hashlib.sha256(TEXT).hexdigest(), flush=True)


def ok(what, well, more=""):
    global red
    red += not well
    print(f"{'GREEN' if well else 'RED  '} {what}" + ("" if well else f": {more}"), flush=True)


def sum_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while d := f.read(1 << 20): h.update(d)
    return h.hexdigest()


# As in the folder where Windows keeps what belongs to one user. That of the disk itself gives more to whoever makes something.
TOP.mkdir(parents=True)
me = re.search(r"S-1-[0-9-]+", subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout).group()
subprocess.run(["icacls", str(TOP), "/inheritance:r", "/grant:r", *(f"*{w}:(OI)(CI)F" for w in ("S-1-5-18", "S-1-5-32-544", me))], check=True, capture_output=True)


class Computer:
    def __init__(self, size=40_000_000, seen=3.0):
        global n
        n += 1
        self.top = TOP / f"c{n}"
        self.mail, self.copies = self.top / "mail", self.top / "blood-mail-backup"
        self.mail.mkdir(parents=True)
        (self.top / "blood-mail-swap").mkdir()
        (self.top / "blood-mail-swap" / "lock").write_bytes(b"")
        (self.copies / "before-1").mkdir(parents=True)
        (self.copies / "before-1" / "mail.db").write_bytes(b"an older copy")
        half = self.mail / "half"
        with open(half, "wb") as f:
            for _ in range(size // (1 << 22) + 1): f.write(os.urandom(1 << 22))
            f.write(b"Secretletter")
        self.sum = sum_of(half)
        self.id = self.sum[:16]
        self.source = self.mail / f"mail.db.original-{self.id}"
        half.rename(self.source)
        os.utime(self.source, (1_700_000_000, 1_700_000_000))
        (self.mail / "mail.db").write_bytes(b"the store")
        (self.mail / "mail.db.original-0123456789abcdef").write_bytes(b"another one")
        if seen is not None:
            s = self.mail / (self.source.name + ".seen")
            s.write_bytes(b"")
            os.utime(s, (time.time() - seen * 86400,) * 2)
        self.was = self.all()

    def all(self): return {str(p.relative_to(self.top)): (sum_of(p), p.stat().st_mtime_ns) for p in sorted(self.top.rglob("*")) if p.is_file()}
    def folders(self): return sorted(p.name for p in self.copies.iterdir())

    def start(self, *words, change=()):
        text = TEXT
        for a, b in change:
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "LOCALAPPDATA": str(self.top)})
        p.stdin.write(text)
        p.stdin.close()
        return p

    def run(self, *words, change=()):
        p = self.start(*words, change=change)
        out = p.stdout.read().decode("utf-8", "replace").replace("\r\n", "\n")
        said.append(out)
        return p.wait(600), out

    def copy(self, change=()): return self.run("copy", self.id, "20", change=change)

    def nothing(self, what, says, change=(), words=None, extra=()):
        """It stops, and everything is as it was: no file or folder more or less."""
        was, folders = self.all(), self.folders()
        code, out = self.run(*(words or ("copy", self.id, "20")), change=change)
        ok(f"{what}: it stops", code == 2 and says in out, (code, out))
        ok(f"{what}: everything is as it was", self.all() == was and self.folders() == folders, (sorted(set(self.all()) ^ set(was)), self.folders()))


READ_BACK = b'            with open(half, "rb") as b: second = read_all(b, going)\n'
ONCE_MORE = b"            third = read_all(f, going)\n"
IN_COPY = b"        if to: to.write(d)\n"

print("--- the whole way")
c = Computer()
code, out = c.copy()
print("      " + out.replace("\n", "\n      "))
ok("it is copied", code == 0 and "all three sums are the same: yes" in out and "all of it: GREEN" in out and "NO" not in out, out)
new = [f for f in c.folders() if f != "before-1"]
ok("in one new folder, that no other script takes for its own", len(new) == 1 and re.fullmatch(rf"kept-{c.id}-\d{{8}}-\d{{6}}", new[0]), new)
ok("the copy is the same as the file", [p.name for p in (c.copies / new[0]).iterdir()] == ["mail.db"] and sum_of(c.copies / new[0] / "mail.db") == c.sum)
ok("nothing else is touched", {k: v for k, v in c.all().items() if new[0] not in k} == c.was)
def who(p): return subprocess.run(["icacls", str(p)], capture_output=True, text=True).stdout
ok("only this user is on the list", all(who(p).count(":(") == 1 and os.environ["USERNAME"].lower() in who(p).lower() for p in (c.copies / new[0], c.copies / new[0] / "mail.db")), "")
c.nothing("once more", "there is a copy already")
code, out = c.run("kept", c.id)
ok("the copy is counted", code == 0 and "copies: 1" in out and "unfinished: 0" in out, out)

print("--- only looked at")
code, out = c.run("look", c.id)
ok("the file and the age", code == 0 and "the file is there: yes" in out and "days since its week began: 3.0" in out and out.count("\n") == 3, out)
d = Computer(seen=None)
code, out = d.run("look", d.id)
ok("a week that has not begun", code == 0 and "it has not begun" in out and d.all() == d.was, out)
d.source.unlink()
code, out = d.run("look", d.id)
ok("the file is gone", code == 0 and "the file is there: NO" in out, out)
d.nothing("nothing to copy", "there is nothing to copy")

print("--- what it needs")
c = Computer()
c.nothing("too little disk", "too little room", [(b"SPARE = 20 << 30", b"SPARE = 1 << 60")])
c.nothing("too little memory", "too little free memory", [(b"MEMORY = 4 << 30", b"MEMORY = 1 << 60")])
c.nothing("the disk fills up meanwhile", "too little room now", [(b"        if self.n % 16 == 0 and free_disk() < SPARE", b"        if self.n == 15")])
c.nothing("it takes too long", "too long", [(b"self.limit, self.n = minutes * 60, 0", b"self.limit, self.n = 0, 0")])
c.nothing("the folder cannot be closed to others", "cannot be closed", [(b'ask("whoami.exe"', b'ask("whoami-not.exe"')])
c.nothing("others can read the copy", "others can read", [(b"        if not only_mine(half)", b"        if True")])
for words in (), ("copy", c.id), ("copy", "../../mail", "20"), ("copy", c.id.upper(), "20"), ("copy", c.id, "0"), ("remove", c.id): c.nothing(f"the words {len(words)}", "", words=words or ("",))
with open(c.top / "blood-mail-swap" / "lock", "a+b") as f:
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    code, out = c.copy()
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
ok("not while the program is changed", code == 2 and "being changed" in out and c.all() == c.was, out)

print("--- something is wrong with the file or the copy")
flip = lambda path: f"            with open({path}, 'r+b') as x: x.seek(9_000_000); y = x.read(1); x.seek(9_000_000); x.write(bytes([y[0] ^ 1]))\n".encode()
c.nothing("the copy was not written well", "the sums are not the same", [(READ_BACK, flip("half") + READ_BACK)])
e = Computer()
code, out = e.copy([(ONCE_MORE, flip("source") + ONCE_MORE)])
ok("the file was changed meanwhile: no copy is kept", code == 2 and "the sums are not the same" in out and "removed: yes" in out and e.folders() == ["before-1"], out)
code, out = e.copy()
ok("a file that is not what its name says: no copy is kept", code == 2 and "not the one that its name says" in out and e.folders() == ["before-1"], out)

print("--- ended in the middle")
code, out = c.copy([(IN_COPY, IN_COPY + b"        if to and to.tell() > 20_000_000: os._exit(9)\n")])
left = [f for f in c.folders() if f != "before-1"]
ok("a half copy is left, and it has no name that can be mistaken", code == 9 and len(left) == 1 and [p.name for p in (c.copies / left[0]).iterdir()] == ["unfinished"], (code, left))
was = c.all()
time.sleep(1.1)
c.nothing("the next one stops too: what is left is not touched", "too little room.", [(b"SPARE = 20 << 30", b"SPARE = 1 << 60")])
code, out = c.copy()
ok("the next one makes a whole one, and does not touch what is left", code == 0 and "left by an earlier run, and not touched: 1" in out and all(c.all().get(k) == v for k, v in was.items()) and len(c.folders()) == 3, out)
g = Computer()
p = g.start("copy", g.id, "20", change=[(IN_COPY, IN_COPY + b"        time.sleep(0.2)\n")])
p.stdout.readline()
p.stdout.close()
code = p.wait(300)
kept = [f for f in g.folders() if f != "before-1"]
ok("the other end is gone: it still ends well", code == 0 and len(kept) == 1 and [p.name for p in (g.copies / kept[0]).iterdir()] == ["mail.db"] and sum_of(g.copies / kept[0] / "mail.db") == g.sum, (code, kept))

print("--- the program goes on beside it")
h = Computer(120_000_000)
p = h.start("copy", h.id, "20", change=[(IN_COPY, IN_COPY + b"        time.sleep(0.1)\n")])
while not list(h.copies.glob("kept-*/unfinished")) and p.poll() is None: time.sleep(0.05)
try: h.source.unlink(); gone = True
except OSError: gone = False
ok("the program cannot remove the file while it is copied", not gone and h.source.exists() and p.poll() is None)
with open(h.source, "rb") as f: ok("but it can read it", len(f.read(100)) == 100)
out = p.stdout.read().decode()
ok("and the copy is whole", p.wait(300) == 0 and "GREEN" in out, out)

print("--- a name that is taken")
i = Computer()
fixed = (b'strftime(f"kept-{which}-%Y%m%d-%H%M%S")', b'strftime(f"kept-{which}-20270101-000000")')
taken = i.copies / f"kept-{i.id}-20270101-000000"
taken.mkdir()
(taken / "note").write_bytes(b"somebody's")
was = i.all()
code, out = i.copy([fixed])
ok("a folder that is there is not used", code == 1 and "FileExistsError" in out and i.all() == was, (code, out))

print("--- mistakes that have to be seen")
for what, change, see in (
    ("the copy is not read back", [(READ_BACK, flip("half") + b"            second = read\n")], lambda k: k.folders() == ["before-1"]),
    ("the file is not read once more", [(ONCE_MORE, flip("source") + b"            third = first\n"), (b" or (now.st_size, now.st_mtime_ns) != (was.st_size, was.st_mtime_ns)", b"")], lambda k: k.folders() == ["before-1"]),
    ("what was made is not removed", [(READ_BACK, flip("half") + READ_BACK), (b"        if not done:\n", b"        if False:\n")], lambda k: k.folders() == ["before-1"]),
):
    k = Computer()
    k.copy(change)
    ok(f"SEEN: {what}", not see(k))

print("--- a large one, for the time")
big = Computer(3_000_000_000)
began = time.monotonic()
code, out = big.copy()
ok("a large one", code == 0 and "GREEN" in out, out)
print(f"      3.0 GB took {time.monotonic() - began:.0f} s", flush=True)
print("      " + out.replace("\n", "\n      "))

text = "\n".join(said).lower()
ok("no path, no name and nothing of what is in the files is written", not [w for w in ("secret", str(TOP).lower(), os.environ["USERNAME"].lower(), "mail.db.original") if w in text])
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
