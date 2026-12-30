# Starts a new version in Windows with invented mail, alone and in the place of the one before, and goes back. next.py FOLDER OLD NEW, two archives.
# Every line that begins with RED is a mistake.
import hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, time

top, red = pathlib.Path(sys.argv[1]), 0
archives = {re.search(r"mail-(\d+\.\d+\.\d+)-", a)[1]: pathlib.Path(a) for a in sys.argv[2:4]}
old, new = archives


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what} {more}", flush=True)
    red += not well


for v, a in archives.items(): print("SUM", v, hashlib.sha256(a.read_bytes()).hexdigest(), flush=True)


class Place:
    def __init__(self, name):
        self.top = top / name
        self.program, self.store = self.top / "Programs" / "Blood Mail", self.top / "mail" / "mail.db"
        for p in (self.program.parent, self.store.parent, self.top / "roam"): p.mkdir(parents=True)
        self.env = {**os.environ, "LOCALAPPDATA": str(self.top), "APPDATA": str(self.top / "roam")}

    def put(self, version):
        if self.program.exists(): shutil.move(self.program, self.top / f"put aside {time.time_ns()}")
        self.program.mkdir()
        with tarfile.open(archives[version]) as t: t.extractall(self.program, filter="data")

    def mail(self, *words, well=True):
        r = subprocess.run([str(self.program / "mail.exe"), "--store", str(self.store), *words], stdin=subprocess.DEVNULL, capture_output=True, env=self.env, timeout=120)
        if well and r.returncode: ok("mail " + words[0], False, (r.stdout + r.stderr).decode("utf-8", "replace")[-400:])
        return r.stdout.decode("utf-8", "replace")

    def looks(self): return {k: json.loads(self.mail(*k.split(), "--json")) for k in ("list", "drafts", "status", "search from:ann", "search hello OR rope", "signature list")}

    def runs(self, name, version):
        p = subprocess.Popen([str(self.program / "mail-app.exe")], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(20)
        ok(f"{name}: the window runs after 20 seconds", p.poll() is None, f"ended with {p.poll()}")
        about = json.loads(self.mail("version", "--json"))
        ok(f"{name}: it is {version}, with format 19", about["version"] == version and about["store"] == 19, about)
        inside = self.looks()
        subprocess.run(["taskkill", "/IM", "mail-app.exe"], capture_output=True)
        end = time.monotonic() + 20
        while p.poll() is None and time.monotonic() < end: time.sleep(0.25)
        ok(f"{name}: it closes when it is asked", p.poll() == 0, f"ended with {p.poll()}")
        ok(f"{name}: no log is left beside the store", not pathlib.Path(str(self.store) + "-wal").exists())
        return inside


def bare(x):
    """Without what is only about this moment."""
    if isinstance(x, dict): return {k: bare(v) for k, v in x.items() if k not in ("busy", "synced")}
    return [bare(v) for v in x] if isinstance(x, list) else x


alone = Place("alone")
alone.put(new)
alone.runs("a new store", new)
ok("a new store is there", alone.store.exists())

p = Place("after")
p.put(old)
eml = p.top / "eml"
eml.mkdir()
for n in range(1, 61):
    who = ("Ann", "Bo", "Clara")[n % 3]
    words = f"<table><tr><td>Hello number {n}</td><td>rope</td></tr></table>" if n % 2 else "<h1>Boats</h1><p style='color:red'>Only words here</p>"
    (eml / f"{n}.eml").write_bytes(f"From: {who} <{who.lower()}@example.test>\r\nTo: me@example.test\r\nSubject: Letter {n}\r\nDate: Mon, 28 Dec 2026 10:{n % 60:02}:00 +0000\r\nMessage-ID: <{n}@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n{words}\r\n".encode())
p.mail("import", "--account", "home", "--address", "me@example.test", "--unread", str(eml))
p.mail("write", "--account", "1", "--to", "ann@example.test", "--subject", "Not sent", "--body", "A draft that stays")
first = p.runs("before", old)
ok("60 messages and a draft are there", first["status"]["status"][0]["messages"] == 60 and len(first["drafts"]["drafts"]) == 1)
ok("the searches find some and not all", 0 < first["search from:ann"]["total"] < 60 and 0 < first["search hello OR rope"]["total"] < 60, f"{first['search from:ann']['total']} and {first['search hello OR rope']['total']}")
for name, version in ("after", new), ("once more", new), ("back again", old), ("and after that", new):
    if name != "once more": p.put(version)
    now = p.runs(name, version)
    for k in first: ok(f"{name}: the same answer to `{k}`", bare(now[k]) == bare(first[k]))
print("ALL GREEN" if not red else f"{red} RED")
sys.exit(1 if red else 0)
