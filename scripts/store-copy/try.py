# Tries read.py and copy.py in Windows, with the released 0.1.3 and invented mail. For a machine that is thrown away: it adds rules to the
# firewall. Every line that begins with RED is a mistake, and then it ends with 1.
import hashlib, os, pathlib, re, shutil, sqlite3, subprocess, sys, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
TOP = pathlib.Path(sys.argv[1])
SIZE = int(float(sys.argv[2]) * 1e9)
URL = "https://github.com/mahope/blood-mail/releases/download/v0.1.3/mail-0.1.3-windows-x64.tar.gz"
SUM = "ca9181696dd94538881b51b568382a14eb6ec02468b5c9a5f5802777db5ae533"
PROGRAM = TOP / "Programs" / "Blood Mail" / "mail.exe"
STATE = PROGRAM.parent / "versions" / "state"
USED = PROGRAM.parent / "versions" / "0.1.3" / "mail.exe"
STORE = TOP / "mail" / "mail.db"
COPIES = TOP / "blood-mail-backup"
ENV = {**os.environ, "LOCALAPPDATA": str(TOP)}
red = 0
said = []


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)}", flush=True)
    red += not well


def script(name, *words, change=None, show=True):
    """Runs a script as it is meant to be: from standard input, so nothing is put on the computer."""
    text = (HERE / name).read_bytes()
    if change:
        assert text.count(change[0]) == 1
        text = text.replace(*change)
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", "-", *words], input=text, capture_output=True, env=ENV, timeout=2700)
    out = r.stdout.decode("utf-8") + r.stderr.decode("utf-8")
    said.append(out)
    if show: print("\n".join("    " + l for l in out.splitlines()), flush=True)
    return r.returncode, out


def mail(*words, store=STORE):
    return subprocess.run([str(PROGRAM), "--store", str(store), *words], stdin=subprocess.DEVNULL, capture_output=True, env=ENV, timeout=300)


def sum_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while d := f.read(1 << 22): h.update(d)
    return h.hexdigest()


def picture(): return {str(p.relative_to(TOP)): (p.stat().st_size, p.stat().st_mtime_ns, sum_of(p)) for p in sorted(TOP.rglob("*")) if p.is_file()}
def copies(): return sorted(p.name for p in COPIES.iterdir()) if COPIES.exists() else []


def daemon():
    p = subprocess.Popen([str(PROGRAM), "--store", str(STORE), "daemon"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
    for _ in range(100):
        if pathlib.Path(str(STORE) + "-wal").exists() or p.poll() is not None: break
        time.sleep(0.1)
    ok("the daemon runs", p.poll() is None, p.returncode)
    return p


def end(p):
    p.kill()
    p.wait()


def settle():
    """A daemon that was killed leaves a log. The next one to use the store takes it in."""
    ok("the store works after the daemon", mail("status").returncode == 0)
    ok("and nothing is left beside it", not pathlib.Path(str(STORE) + "-wal").exists())


def main():
    PROGRAM.parent.mkdir(parents=True)
    STORE.parent.mkdir()
    pack = TOP / "pack.tar.gz"
    urllib.request.urlretrieve(URL, pack)
    if sum_of(pack) != SUM: sys.exit("RED   that is not the released 0.1.3")
    subprocess.run(["tar", "-xf", str(pack), "-C", str(PROGRAM.parent)], check=True)
    pack.unlink()
    if not PROGRAM.exists():
        inside = next(PROGRAM.parent.rglob("mail.exe")).parent
        for f in list(inside.iterdir()): shutil.move(str(f), str(PROGRAM.parent / f.name))
    # As it is when 0.1.3 has come after 0.1.2 and has proved itself.
    shutil.copytree(PROGRAM.parent, TOP / "used")
    STATE.parent.mkdir()
    shutil.move(str(TOP / "used"), str(USED.parent))
    calm = "mail versions 1\nnow 0.1.3\nbefore 0 \nnote now 0.1.3\nend\n"
    STATE.write_bytes(calm.encode())
    mails = TOP / "eml"
    mails.mkdir()
    for n in range(1, 4):
        (mails / f"{n}.eml").write_bytes(f"From: Ann <secretann{n}@example.test>\r\nTo: Bo <bo@example.test>\r\nSubject: Secretsubject {n}\r\nDate: Mon, 28 Dec 2026 10:0{n}:00 +0000\r\nMessage-ID: <n{n}@example.test>\r\n\r\nSecrettext {n}\r\n".encode())
    ok("invented mail", mail("import", "--account", "Secretname", "--address", "secret@example.test", str(mails)).returncode == 0)
    ok("an invented draft", mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretdraft", "--body", "Secretbody").returncode == 0)
    shutil.rmtree(mails)

    print("--- the network is closed for the program", flush=True)
    def asks(p): return subprocess.run([str(p), "--store", str(STORE), "update", "--check"], stdin=subprocess.DEVNULL, capture_output=True, env=ENV, timeout=300).returncode
    ok("both can reach the network before, so the next line says something", (asks(PROGRAM), asks(USED)) == (0, 0))
    subprocess.run(["netsh", "advfirewall", "set", "allprofiles", "state", "on"], check=True, capture_output=True)
    for n, p in enumerate((PROGRAM, USED)):
        for way in ("out", "in"): subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name=try-{n}-{way}", f"dir={way}", "action=block", f"program={p}"], check=True, capture_output=True)
    ok("and not after", 0 not in (asks(PROGRAM), asks(USED)))

    print("--- read.py, closed", flush=True)
    was = picture()
    code, out = script("read.py", "before")
    ok("it counts", code == 0 and re.search(r"^the store now: format 17, accounts 1, folders \d+, messages 3, drafts 1, posts 0, read-only accounts 0\r?$", out, re.M), out)
    ok("it only reads", picture() == was)
    print("--- read.py and copy.py while the program runs", flush=True)
    p = daemon()
    code, out = script("read.py", "before")
    ok("nothing is counted", code == 0 and "the store now: not counted" in out and re.search(r"^mail.exe running: [1-9]", out, re.M))
    code, out = script("copy.py", "5")
    ok("no copy is made", code == 2 and "STOP:" in out and copies() == [], (code, copies()))
    end(p)
    settle()

    print("--- too little room", flush=True)
    code, out = script("copy.py", "5", change=(b"SPARE = 17_000_000_000", b"SPARE = 10**15"))
    ok("it stops first", code == 2 and "too little room" in out and copies() == [], (code, copies()))
    print("--- an update that has not ended, and one that cannot be seen", flush=True)
    kept = TOP / "mail" / "mail.db.before"
    shutil.copyfile(STORE, kept)
    for text in (calm.replace("note", f"restore 17 {STORE}\nnote"), calm.replace("note", "trial 1 app\nnote"), "something else\n", None):
        STATE.unlink() if text is None else STATE.write_bytes(text.encode())
        was = picture()
        code, out = script("copy.py", "5", show=False)
        ok("no copy is made", code == 2 and "STOP:" in out and copies() == [], (code, copies()))
        code, out = script("read.py", "after", show=False)
        ok("nothing is counted, and it does not say that all is well", code == 0 and "the store now: not counted" in out and not re.search(r"not ended: no\r?$", out, re.M), out)
        ok("nothing has changed", picture() == was)
        STATE.write_bytes(calm.encode())
    kept.unlink()
    print("--- a program that cannot use the copy", flush=True)
    aside = USED.with_name("aside.exe")
    USED.rename(aside)
    shutil.copy(r"C:\Windows\System32\where.exe", USED)
    code, out = script("copy.py", "5")
    ok("it is seen, and nothing is left", code == 2 and "cannot use" in out and copies() == [], (code, copies()))
    USED.unlink()
    aside.rename(USED)

    print(f"--- a store of {SIZE / 1e9:.1f} GB", flush=True)
    c = sqlite3.connect(STORE)
    top = c.execute("SELECT max(id) FROM raw").fetchone()[0]
    part = 32 << 20
    for n in range(SIZE // part):
        c.execute("INSERT INTO raw(id, data) VALUES(?, ?)", (top + 1000 + n, os.urandom(part)))
        if n % 8 == 7: c.commit()
    c.commit()
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()
    settle()
    print("--- it takes too long", flush=True)
    code, out = script("copy.py", "1", change=(b"LIMIT = int(sys.argv[1]) * 60", b"LIMIT = int(sys.argv[1]) * 1"))
    ok("it stops, and nothing is left", code == 2 and "takes too long" in out and copies() == [], (code, copies()))
    print("--- the program starts while it is copied", flush=True)
    r = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", "10"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV)
    r.stdin.write((HERE / "copy.py").read_bytes())
    r.stdin.close()
    for _ in range(600):
        if list(COPIES.glob("*/trying/copy.db")) or r.poll() is not None: break
        time.sleep(0.05)
    p = daemon()
    out = r.stdout.read().decode()
    code = r.wait(timeout=600)
    print("\n".join("    " + l for l in out.splitlines()), flush=True)
    said.append(out)
    ok("it stops, and nothing is left", code == 2 and re.search("STOP: (the store is in use|the program runs|the store has changed)", out) and copies() == [], (code, copies()))
    ok("the daemon goes on", p.poll() is None)
    end(p)
    settle()
    print("--- the copy", flush=True)
    whole = sum_of(STORE)
    was = {k: v for k, v in picture().items() if not k.startswith("blood-mail-backup")}
    code, out = script("copy.py", "40")
    ok("it is made", code == 0 and "all of it: GREEN" in out and len(copies()) == 1, (code, copies()))
    ok("everything else is as it was", {k: v for k, v in picture().items() if not k.startswith("blood-mail-backup")} == was)
    made = COPIES / copies()[0]
    ok("only the copy is there", sorted(p.name for p in made.iterdir()) == ["mail.db"], sorted(p.name for p in made.iterdir()))
    ok("it is the store", sum_of(made / "mail.db") == whole)
    acl = subprocess.run(["powershell", "-NoProfile", "-Command", "$a = Get-Acl -LiteralPath $env:WHAT; $a.Access.Count; $a.Access[0].IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq [Security.Principal.WindowsIdentity]::GetCurrent().User.Value"], env={**{k: v for k, v in ENV.items() if k.upper() != "PSMODULEPATH"}, "WHAT": str(made / "mail.db")}, capture_output=True, text=True).stdout.split()
    ok("only this user is let in", acl == ["1", "True"], acl)
    back = TOP / "back"
    back.mkdir()
    shutil.copyfile(made / "mail.db", back / "mail.db")
    a, b = mail("list", "--json"), mail("list", "--json", store=back / "mail.db")
    ok("going back by hand gives the same mail", a.returncode == b.returncode == 0 and a.stdout == b.stdout and b"Secretsubject 3" in a.stdout)
    shutil.rmtree(back)
    code, out = script("read.py", "before")
    ok("read.py sees the copy", code == 0 and "copies in a folder of their own: 1" in out)

    print("--- after, with a copy from before", flush=True)
    shutil.copyfile(STORE, STORE.parent / "mail.db.kept")
    code, out = script("read.py", "after", show=False)
    ok("all is the same", code == 0 and out.count(": the same number") == 6, out)
    c = sqlite3.connect(STORE)
    c.execute("DELETE FROM drafts")
    c.commit()
    c.close()
    code, out = script("read.py", "after", show=False)
    ok("a difference is seen", code == 0 and "drafts: 1 before, 0 now" in out, out)
    hidden = [w for w in ("secret", "example.test", str(TOP).lower(), os.environ["USERNAME"].lower()) if w in "\n".join(said).lower()]
    ok("no mail, address, name or path was written", not hidden, len(hidden))


main()
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
