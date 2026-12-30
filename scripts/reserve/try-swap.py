# Tries swap.py in Windows, with the released 0.1.3, a new version that was built for this and invented mail. For a machine that is thrown away: it
# adds rules to the firewall. Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-swap.py FOLDER ARCHIVE steps|waiting|large GIGABYTES
import base64, contextlib, hashlib, http.server, json, os, pathlib, re, shutil, sqlite3, struct, subprocess, sys, tarfile, threading, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
TOP, NEW, WHAT, SIZE = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).resolve(), sys.argv[3], int(float(sys.argv[4]) * 1e9)
URL = "https://github.com/mahope/blood-mail/releases/download/v0.1.3/mail-0.1.3-windows-x64.tar.gz"
SUM = "ca9181696dd94538881b51b568382a14eb6ec02468b5c9a5f5802777db5ae533"
PASSWORD = "secretword"
USED = (b"IDLE = 15 * 60", b"IDLE = 10**9")  # as if somebody is there
ALONE = (b"IDLE = 15 * 60", b"IDLE = 0")
ENDS = b"    pass  # the trial ends it here\n"
HIDDEN = 0x08000000
red, said = 0, []


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)[-1500:]}", flush=True)
    red += not well


def title(text): print(f"--- {text}", flush=True)


def sum_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while d := f.read(1 << 22): h.update(d)
    return h.hexdigest()


# ---- a server that only listens

class Page(http.server.BaseHTTPRequestHandler):
    seen, passwords = 0, set()

    def do_GET(self):
        self.passwords.add(self.headers.get("Authorization", ""))
        self.send_response(503)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_GET
    def log_message(self, *a): pass


class Server(http.server.ThreadingHTTPServer):
    def get_request(self):
        Page.seen += 1
        return super().get_request()


server = Server(("127.0.0.1", 0), Page)
threading.Thread(target=server.serve_forever, daemon=True).start()
PLACE = f"http://127.0.0.1:{server.server_port}"


def signs_in(most=60):
    """Whether somebody comes with the right password."""
    want = "Basic " + base64.b64encode(f"me@example.test:{PASSWORD}".encode()).decode()
    Page.passwords.clear()
    for _ in range(most * 4):
        if want in Page.passwords: return True
        time.sleep(0.25)
    return False


# ---- a password as the program keeps it: RFC 8439

def block(key, n, nonce):
    s = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574, *struct.unpack("<8L", key), n, *struct.unpack("<3L", nonce)]
    x = s[:]
    def turn(a, b, c, d):
        for p, q, r, by in ((a, b, d, 16), (c, d, b, 12), (a, b, d, 8), (c, d, b, 7)):
            x[p] = (x[p] + x[q]) & 0xFFFFFFFF
            v = x[r] ^ x[p]
            x[r] = (v << by | v >> 32 - by) & 0xFFFFFFFF
    for _ in range(10):
        for q in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)): turn(*q)
    return struct.pack("<16L", *((a + b) & 0xFFFFFFFF for a, b in zip(x, s)))


def seal(key, nonce, about, text):
    out = b"".join(bytes(a ^ b for a, b in zip(text[i:i + 64], block(key, 1 + i // 64, nonce))) for i in range(0, len(text), 64))
    one = block(key, 0, nonce)
    r, s, a = int.from_bytes(one[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF, int.from_bytes(one[16:32], "little"), 0
    pad = lambda d: d + bytes(-len(d) % 16)
    all = pad(about) + pad(out) + struct.pack("<QQ", len(about), len(out))
    for i in range(0, len(all), 16): a = (a + int.from_bytes(all[i:i + 16] + b"\1", "little")) * r % ((1 << 130) - 5)
    return out + ((a + s) & ((1 << 128) - 1)).to_bytes(16, "little")


ok("the seal is that of RFC 8439", seal(bytes(range(0x80, 0xA0)), bytes.fromhex("070000004041424344454647"), bytes.fromhex("50515253c0c1c2c3c4c5c6c7"),
   b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it.")[-16:].hex() == "1ae10b594f09e26a7e902ecbd0600691")


def who(): return re.search(r"S-1-[0-9-]+", subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout).group()


def for_me(folder):
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["icacls", str(folder), "/inheritance:r", "/grant:r", f"*{who()}:(OI)(CI)F"], check=True, capture_output=True)


def row(db, table, **values):
    for _, name, kind, needed, default, _ in db.execute(f"PRAGMA table_info({table})").fetchall():
        if name not in values and name != "id" and needed and default is None: values[name] = 0 if kind == "INTEGER" else b"" if kind == "BLOB" else ""
    db.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values()))


# ---- one computer, with everything where the owner has it

class Home:
    def __init__(self, name, size=0, waits=False, bulk=0):
        self.top = TOP / name
        self.program = self.top / "Programs" / "Blood Mail"
        self.store = self.top / "mail" / "mail.db"
        self.copies = self.top / "blood-mail-backup"
        self.env = {**os.environ, "LOCALAPPDATA": str(self.top), "APPDATA": str(self.top / "roam")}
        self.program.mkdir(parents=True)
        self.store.parent.mkdir()
        (self.top / "roam").mkdir()
        with tarfile.open(TOP / "old.tar.gz") as t: t.extractall(self.program, filter="data")
        # As it is when 0.1.3 has come after 0.1.2 and has proved itself.
        shutil.copytree(self.program, self.top / "used")
        (self.program / "versions").mkdir()
        shutil.move(self.top / "used", self.program / "versions" / "0.1.3")
        (self.program / "versions" / "state").write_bytes(b"mail versions 1\nnow 0.1.3\nbefore 0 \nnote now 0.1.3\nend\n")
        self.old = self.program / "versions" / "0.1.3" / "mail.exe"
        for n, p in enumerate(p for f in (self.program, self.old.parent) for p in (f / "mail.exe", f / "mail-app.exe")):
            subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name=swap-{name}-{n}", "dir=out", "action=block", f"program={p}"], check=True, capture_output=True)
        eml = self.top / "eml"
        for part, letters in ("new", (1, 2)), ("read", (3,)):
            (eml / part).mkdir(parents=True)
            for n in letters: (eml / part / f"{n}.eml").write_bytes(f"From: Ann <secretann{n}@example.test>\r\nTo: Me <me@example.test>\r\nSubject: Secretsubject {n}\r\nDate: Mon, 28 Dec 2026 10:0{n}:00 +0000\r\nMessage-ID: <n{n}@example.test>\r\n\r\nSecrettext {n}\r\n".encode())
        self.mail("import", "--account", "Secretname", "--address", "me@example.test", "--unread", str(eml / "new"))
        self.mail("import", "--account", "Secretname", "--address", "me@example.test", str(eml / "read"))
        self.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretdraft", "--body", "Secretbody")
        if waits: self.mail("write", "--account", "1", "--to", "bo@example.test", "--subject", "Secretplan", "--body", "Secretbody")
        shutil.rmtree(eml)
        if bulk: self.many(bulk)
        with contextlib.closing(sqlite3.connect(self.store)) as db:
            row(db, "servers", account=1, url=PLACE, user="me@example.test", state="ready", sends=1)
            row(db, "identities", account=1, remote="i", name="Me", address="me@example.test")
            top = db.execute("SELECT max(id) FROM raw").fetchone()[0]
            for n in range(max(0, size - self.store.stat().st_size) >> 25):
                db.execute("INSERT INTO raw(id, data) VALUES(?, ?)", (top + 1000 + n, os.urandom(1 << 25)))
                if n % 8 == 7: db.commit()
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        key, nonce = os.urandom(32), os.urandom(12)
        for_me(self.top / "roam" / "mail")
        (self.top / "roam" / "mail" / "key").write_bytes(key)
        for_me(self.vault)
        about = "mail password 1\n" + "".join(f"{len(x)}:{x}" for x in ("Secretname", PLACE, "me@example.test"))
        (self.vault / hashlib.sha256(b"Secretname").hexdigest()[:32]).write_bytes(b"\1" + nonce + seal(key, nonce, about.encode(), PASSWORD.encode().ljust(128, b"\0")))
        if waits: self.mail("send", "2", "--at", time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400)))
        self.mail("status")
        ok(f"{name}: an installed 0.1.3 with an invented store of {self.store.stat().st_size / 1e9:.2f} GB, and nothing beside it", not self.wal())

    def many(self, letters):
        """Real messages with words and a file each, brought in by the program itself, because a change of format can have to go through all of them."""
        began, noise = time.monotonic(), base64.encodebytes(os.urandom(4_000_000))
        words = [base64.b32encode(os.urandom(4)).decode().lower().rstrip("=") for _ in range(20_000)]
        for part in range(0, letters, 5000):
            eml = self.top / "eml"
            eml.mkdir()
            for n in range(part, min(part + 5000, letters)):
                at, text = n * 7919 % 3_000_000 // 77 * 77, " ".join(words[(n * 31 + i * i) % 20_000] for i in range(300))
                day = time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime(1_600_000_000 + n * 4000))
                (eml / f"{n}.eml").write_bytes(f"From: P{n % 997} <p{n % 997}@example.test>\r\nTo: Me <me@example.test>\r\nSubject: Secretbulk {n}\r\nDate: {day}\r\nMessage-ID: <b{n}@example.test>\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n--x\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<p>{text}</p>\r\n--x\r\nContent-Type: application/pdf; name=a{n}.pdf\r\nContent-Disposition: attachment; filename=a{n}.pdf\r\nContent-Transfer-Encoding: base64\r\n\r\n".encode() + noise[at:at + 77 * 1300] + b"\r\n--x--\r\n")
            self.mail("import", "--account", "Secretname", "--address", "me@example.test", str(eml))
            shutil.rmtree(eml)
        print(f"      {letters} more messages were brought in, in {time.monotonic() - began:.0f} s", flush=True)

    @property
    def vault(self): return self.store.with_name("mail.db.passwords")
    def wal(self): return pathlib.Path(str(self.store) + "-wal").exists()
    def secrets(self): return {p.name: sum_of(p) for f in (self.vault, self.top / "roam" / "mail") for p in f.iterdir() if p.is_file() and not p.name.endswith(".lock")}

    def mail(self, *words, exe=None, may_fail=False):
        r = subprocess.run([str(exe or self.old), "--store", str(self.store), *words], stdin=subprocess.DEVNULL, capture_output=True, env=self.env, timeout=1800)
        if r.returncode and not may_fail: ok(f"mail {words[0]}", False, r.stdout + r.stderr)
        return r

    def start(self, name, *words, change=None):
        text = (HERE / name).read_bytes()
        for a, b in change or []:
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)
        p.stdin.write(text)
        p.stdin.close()
        return p

    def end(self, p, show=True):
        out = p.stdout.read().decode("utf-8", "replace").replace("\r", "")
        code = p.wait(3600)
        said.append(out)
        if show: print("\n".join("    " + l for l in out.splitlines()), flush=True)
        return code, out

    def swap(self, *words, change=None, show=True): return self.end(self.start("swap.py", *words, change=change), show)

    def copy(self):
        for old in self.copies.iterdir() if self.copies.exists() else []: shutil.rmtree(old)
        code, out = self.end(self.start("copy.py", "40"), False)
        ok("copy.py makes a copy", code == 0 and "all of it: GREEN" in out, out)
        if code:
            sys.exit("RED   without a copy there is nothing more to try")
        self.name = next(self.copies.iterdir()).name
        self.sum = sum_of(self.copies / self.name / "mail.db")
        return self.name

    def put(self, **more): return self.swap("in", str(NEW), NEW_SUM, VERSION, self.name, **more)

    def window(self):
        subprocess.Popen([str(self.program / "mail-app.exe")], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(15)

    def quit(self):
        """Closes the window as its owner does."""
        subprocess.run(["taskkill", "/IM", "mail-app.exe"], capture_output=True)
        for _ in range(120):
            if ours() == 0 and not self.wal(): break
            time.sleep(0.25)
        ok("the window closes", ours() == 0 and not self.wal())

    def as_before(self, what):
        """The old program, the store byte for byte as the copy, and the passwords as they were."""
        names = sorted(p.name for p in self.program.iterdir())
        ok(f"{what}: the old program is in its place", "versions" in names and sum_of(self.old) == OLD_SUM and sum_of(self.program / "mail.exe") == OLD_SUM, names)
        ok(f"{what}: the store is byte for byte the copy, with nothing beside it", self.store.exists() and sum_of(self.store) == self.sum and not self.wal())
        ok(f"{what}: nothing is left half done", not (self.top / "blood-mail-swap" / "swap.json").exists() and not [p.name for p in self.store.parent.iterdir() if ".next" in p.name or p.name.endswith((".new", "-back"))] and not list(self.program.parent.glob("*new")))

    def number(self, sql, path=None):
        with contextlib.closing(sqlite3.connect((path or self.store).absolute().as_uri() + "?mode=ro&immutable=1", uri=True)) as db: return db.execute(sql).fetchone()[0]


def ours(): return sum(subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {n}"], capture_output=True, text=True).stdout.count(f'"{n}"') for n in ("mail.exe", "mail-app.exe"))
def line(out, name): return (re.search(rf"^{re.escape(name)}: (.*)$", out, re.M) or [None, ""])[1]


def steps():
    h = Home("steps", SIZE)
    secrets = h.secrets()
    title("closed")
    code, out = h.swap("see")
    ok("it counts", code == 0 and "accounts 1, folders" in out and "messages 3, unread 2, drafts 1, to send 0" in out and "ready to close" in out, out)
    code, out = h.swap("close")
    code, out = h.swap("open")
    ok("one that was closed stays closed", code == 0 and "it was closed before" in out and ours() == 0, out)

    title("the window of 0.1.3 is open")
    h.window()
    ok("the password is right, so what comes later says something", signs_in())
    code, out = h.swap("see")
    ok("it is seen", code == 0 and line(out, "the window runs") == "yes" and line(out, "windows of ours") == "1" and "accounts 1, messages 3, drafts 1" in out, out)
    code, out = h.swap("close", change=[USED])
    ok("nothing is closed while somebody is there", code == 2 and "Nothing was closed" in out and ours() > 0, out)
    h.name = "none"
    code, out = h.put()
    ok("nothing is put in place", code == 2 and "the program runs" in out, out)
    code, out = h.swap("close", change=[ALONE])
    ok("it closes, and the draft is there", code == 0 and "1 and 1, all are there: yes" in out and ours() == 0, out)
    ok("no mail was marked as read by opening the window", h.number("SELECT count(*) FROM messages WHERE seen = 0") == 2)

    title("what stops it first")
    h.copy()
    code, out = h.swap("in", str(NEW), "0" * 64, VERSION, h.name)
    ok("a wrong sum", code == 2 and "not the one that was meant" in out, out)
    code, out = h.put(change=[(b"SPARE = 15_000_000_000", b"SPARE = 10**15")])
    ok("too little room", code == 2 and "too little room" in out, out)
    code, out = h.swap("back", h.name)
    ok("nothing to take back", code == 2 and "nothing was put in place" in out, out)
    h.as_before("after these")
    title("the new version cannot change the store")
    code, out = h.put(change=[(b"MEMORY = 1_500_000_000", b"MEMORY = 6_000_000")])
    ok("it goes back by itself", code == 2 and "nothing was changed" in out, out)
    h.as_before("after that")

    title("cut off after each step of `in`")
    text = (HERE / "swap.py").read_text("utf-8")
    for step in re.findall(r'note\(j, "(in: [^"]+)"\)', text):
        code, out = h.put(change=[(ENDS, f"    if step == {step!r}: os._exit(9)\n".encode())], show=False)
        ok(f"{step}", code == 9, (code, out))
        code, out = h.put(show=False)
        ok("it is not begun again on top of that", code == 2, out)
        code, out = h.swap("back", h.name, show=False)
        ok("`back` ends it", code == 0, out)
        h.as_before(step)

    title("it is put in place")
    code, out = h.put()
    ok("all is there", code == 0 and "in place: " + VERSION in out and "it is whole: yes" in out, out)
    ok("the store has the new format", h.number("PRAGMA user_version") == FORMAT)
    ok("the program made its own copy too, and it is the same", [sum_of(p) for p in h.store.parent.iterdir() if re.fullmatch(r"mail\.db\.original-[0-9a-f]{16}", p.name)] == [h.sum], sorted(p.name for p in h.store.parent.iterdir()))
    ok("the passwords and their key are as they were", h.secrets() == secrets)
    code, out = h.put(show=False)
    ok("it is not done twice", code == 2 and "already" in out, out)
    code, out = h.swap("open")
    ok(f"the window of {VERSION} opens and stays", code == 0 and line(out, "version") == VERSION and "20 s: yes" in out, out)
    ok("it signs in with the password that is there", signs_in(90))
    code, out = h.swap("back", h.name)
    ok("nothing is taken back while it runs", code == 2 and "the program runs" in out, out)
    code, out = h.swap("close", change=[ALONE])
    ok("it closes", code == 0 and ours() == 0, out)
    ok("no mail was marked as read by opening the window", h.number("SELECT count(*) FROM messages WHERE seen = 0") == 2)
    ok("the passwords and their key are as they were after it has run", h.secrets() == secrets, set(h.secrets()) ^ set(secrets))

    title("cut off after each step of `back`")
    for n, step in enumerate(re.findall(r'note\(j, "(back: [^"]+)"\)', text)):
        if n:
            code, out = h.put(show=False)
            ok("in place again", code == 0, out)
        code, out = h.swap("back", h.name, change=[(ENDS, f"    if step == {step!r}: os._exit(9)\n".encode())], show=False)
        ok(f"{step}", code == 9, (code, out))
        code, out = h.swap("open", show=False)
        ok("nothing is opened then", code == 2 and ours() == 0, out)
        code, out = h.swap("back", h.name, show=n == 0)
        ok("`back` goes on from there", code == 0, out)
        h.as_before(step)

    title("the owner has written a draft since")
    code, out = h.put(show=False)
    ok("in place again", code == 0, out)
    h.mail("write", "--account", "1", "--subject", "Secretlater", "--body", "x", exe=h.program / "mail.exe")
    code, out = h.swap("back", h.name)
    ok("it is not thrown away", code == 2 and "Nothing was changed" in out and h.number("PRAGMA user_version") == FORMAT, out)
    code, out = h.swap("back", h.name, "anyway")
    ok("unless that is said", code == 0, out)
    h.as_before("anyway")
    ok("and the new store is kept", any(h.number("SELECT count(*) FROM drafts WHERE gone = 0", p) == 2 for p in h.store.parent.glob("mail.db.of-*") if "-wal" not in p.name))

    title("0.1.3 goes on")
    ok("it lists the mail", (r := h.mail("list", "--json")).returncode == 0 and b"Secretsubject 3" in r.stdout and b"Secretsubject 1" in r.stdout)
    code, out = h.swap("open")
    ok("its window opens again, because it was open at first", code == 0 and line(out, "version") == "0.1.3" and "messages 3, drafts 1" in out, out)
    ok("it can still read its password", signs_in(90))
    code, out = h.swap("close", change=[ALONE])
    ok("and closes", code == 0 and ours() == 0, out)
    ok("the passwords and their key were never changed", h.secrets() == secrets)

    title("a daemon without a window")
    subprocess.Popen([str(h.program / "mail.exe"), "daemon"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
    time.sleep(5)
    (h.top / "blood-mail-swap" / "left.json").unlink()
    code, out = h.swap("close", change=[ALONE])
    ok("it ends by itself when it is asked", code == 0 and ours() == 0, out)
    code, out = h.swap("open")
    ok("and runs again after", code == 0 and ours() > 0, out)
    code, out = h.swap("close", change=[ALONE], show=False)
    ok("and ends again", code == 0 and ours() == 0, out)
    p = subprocess.Popen(["cmd.exe", "/c", str(h.program / "mail.exe"), "daemon"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
    time.sleep(5)
    code, out = h.swap("close", change=[ALONE])
    ok("one that shares its console with another program is left alone", code == 2 and "same console" in out and ours() > 0, out)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)


def waiting():
    """What only counts cannot make anything leave, also when its time has come."""
    h = Home("waiting", SIZE, waits=True)
    h.window()
    code, out = h.swap("close", change=[ALONE])
    ok("nothing is closed while something waits to be sent", code == 2 and "at a chosen time 1" in out and "Nothing was closed" in out and ours() > 0, out)
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    time.sleep(2)
    h.mail("status")
    h.copy()
    code, out = h.put()
    ok("nothing is put in place either", code == 2 and "something waits to be sent" in out, out)
    h.as_before("after that")

    title("its time was ten minutes ago, and somebody listens where it would go")
    with contextlib.closing(sqlite3.connect(h.store)) as db:
        db.execute("UPDATE posts SET at = ?, due = ?", (int(time.time()) - 600, int(time.time()) - 600))
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    h.mail("status")
    time.sleep(2)
    Page.seen = 0
    for what in "status", "drafts", "scheduled": h.mail(what, "--json")
    h.swap("see")
    h.swap("count")
    time.sleep(5)
    ok("0.1.3 and swap.py: nobody came", Page.seen == 0, Page.seen)
    new = TOP / "new"
    with tarfile.open(NEW) as t: t.extractall(new, filter="data")
    for what in "status", "drafts", "scheduled": h.mail(what, "--json", exe=new / "mail.exe")
    ok("the store was changed by that", h.number("PRAGMA user_version") == FORMAT)
    h.swap("count")
    time.sleep(5)
    ok(f"{VERSION}, also while it changed the store: nobody came", Page.seen == 0, Page.seen)
    ok("and it still waits", h.number("SELECT count(*) FROM posts WHERE stage = 'waiting' AND tries = 0") == 1)
    p = subprocess.Popen([str(new / "mail.exe"), "--store", str(h.store), "daemon"], env=h.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDDEN)
    ok("the daemon does come there, so the listener would have seen it", signs_in(90) and Page.seen > 0)
    p.kill()
    p.wait()


def meanwhile():
    title("the owner opens 0.1.3 while the files are read")
    h = Home("meanwhile", SIZE)
    # The trial waits after the step, until the window has been opened. It stays open, or is closed again.
    for step, closes in ("in: unpacked", False), ("in: unpacked", True), ("in: begun", True):
        h.copy()
        had = h.number("SELECT count(*) FROM drafts WHERE gone = 0")
        go, there = h.top / "go", h.top / "there"
        for p in go, there: p.unlink(missing_ok=True)
        p = h.start("swap.py", "in", str(NEW), NEW_SUM, VERSION, h.name, change=[(ENDS, f"    if step == {step!r}:\n        open({str(there)!r}, 'w').close()\n        while not os.path.exists({str(go)!r}): time.sleep(0.2)\n".encode())])
        for _ in range(1200):
            if there.exists() or p.poll() is not None: break
            time.sleep(0.25)
        ok(f"{step}: it waits there", there.exists() and p.poll() is None)
        h.window()
        h.mail("write", "--account", "1", "--subject", "Secretmeanwhile", "--body", "x")
        if closes: h.quit()
        go.write_bytes(b"")
        code, out = h.end(p)
        ok("it is not put in place", code == 2 and "nothing was changed" in out and ("the store has changed since" if closes else "the program runs") in out, out)
        ok("a window that was open still runs", (ours() > 0) != closes)
        if not closes: h.quit()
        ok("the draft of that time is in the store", h.number("SELECT count(*) FROM drafts WHERE gone = 0") == had + 1)
        ok("the store was never moved, and nothing is left half done", not list(h.store.parent.glob("mail.db.of-*")) and not (h.top / "blood-mail-swap" / "swap.json").exists() and not list(h.program.parent.glob("*new")))
        ok("the old program is in its place", sum_of(h.old) == OLD_SUM and sum_of(h.program / "mail.exe") == OLD_SUM)

    title("the owner uses 0.1.3 after a `back` that was cut off")
    h.copy()
    code, out = h.put(show=False)
    ok("in place", code == 0, out)
    code, out = h.swap("back", h.name, change=[(ENDS, b"    if step == 'back: the copy is in its place': os._exit(9)\n")], show=False)
    ok("cut off", code == 9, (code, out))
    h.mail("write", "--account", "1", "--subject", "Secretlater", "--body", "x")
    had = h.number("SELECT count(*) FROM drafts WHERE gone = 0")
    code, out = h.swap("back", h.name)
    ok("that is not thrown away", code == 2 and "Nothing was changed" in out and h.number("SELECT count(*) FROM drafts WHERE gone = 0") == had, out)


def large():
    h = Home("large", SIZE, bulk=40_000)
    title("a window opens on it")
    h.window()
    code, out = h.swap("close", change=[ALONE])
    ok("it was open and closes", code == 0 and ours() == 0, out)
    ok("all messages are in it", h.number("SELECT count(*) FROM messages") == 40_003)
    h.copy()
    free = shutil.disk_usage(TOP).free
    for who in "the command that changes the store", "all of it":
        title(f"{who} is ended in the middle of the change")
        p = h.start("swap.py", "in", str(NEW), NEW_SUM, VERSION, h.name)
        half = pathlib.Path(str(h.store) + ".next")
        while p.poll() is None and not (half.exists() and half.stat().st_size > SIZE // 2): time.sleep(0.05)
        ok("it is in the middle", p.poll() is None)
        if who == "all of it":
            p.kill()
            h.end(p)
            for _ in range(40):
                if ours() == 0: break
                time.sleep(0.25)
            ok("nothing of it goes on alone", ours() == 0)
            ok("the store can still be read, in the old format", h.number("PRAGMA user_version") == 17 and h.number("PRAGMA quick_check(1)") == "ok")
            code, out = h.swap("back", h.name)
            ok("`back` ends it", code == 0, out)
        else:
            subprocess.run(["taskkill", "/F", "/IM", "mail.exe"], capture_output=True)
            code, out = h.end(p)
            ok("it goes back by itself", code == 2 and "nothing was changed" in out, out)
        h.as_before(who)
    title("to the end")
    # The tries before have left the program's own copy. Without it the most that the disk has to have is seen, as it is the first time.
    for p in h.store.parent.iterdir():
        if p.name.startswith("mail.db.original"): p.unlink()
    began = time.monotonic()
    code, out = h.put()
    ok("all is there", code == 0 and "it is whole: yes" in out, out)
    print(f"      all of `in` took {time.monotonic() - began:.0f} s, and the disk has {(free - shutil.disk_usage(TOP).free) / 1e9:.2f} GB less than before the first try", flush=True)
    code, out = h.swap("open")
    ok(f"the window of {VERSION} opens and stays", code == 0 and line(out, "version") == VERSION, out)
    code, out = h.swap("close", change=[ALONE])
    ok("and closes", code == 0 and ours() == 0, out)
    began = time.monotonic()
    code, out = h.swap("back", h.name)
    ok("it is taken back", code == 0, out)
    print(f"      that took {time.monotonic() - began:.0f} s", flush=True)
    h.as_before("back")
    ok("0.1.3 opens the store", b"Secretsubject 3" in h.mail("list", "--json").stdout)


TOP.mkdir(parents=True)
# As in the folder where Windows keeps what belongs to one user. That of the disk itself gives more to whoever makes something.
subprocess.run(["icacls", str(TOP), "/inheritance:r", "/grant:r", *(x for w in ("S-1-5-18", "S-1-5-32-544", who()) for x in (f"*{w}:(OI)(CI)F",))], check=True, capture_output=True)
urllib.request.urlretrieve(URL, TOP / "old.tar.gz")
if sum_of(TOP / "old.tar.gz") != SUM: sys.exit("RED   that is not the released 0.1.3")
with tarfile.open(TOP / "old.tar.gz") as t: OLD_SUM = hashlib.sha256(t.extractfile("mail.exe").read()).hexdigest()
NEW_SUM = sum_of(NEW)
subprocess.run(["netsh", "advfirewall", "set", "allprofiles", "state", "on"], check=True, capture_output=True)
with tarfile.open(NEW) as t: (TOP / "ask.exe").write_bytes(t.extractfile("mail.exe").read())
about = json.loads(subprocess.run([str(TOP / "ask.exe"), "version", "--json"], capture_output=True, check=True).stdout)
VERSION, FORMAT = about["version"], about["store"]
print(f"from 0.1.3 with format 17 to {VERSION} with format {FORMAT}", flush=True)
try: {"steps": steps, "waiting": lambda: (waiting(), meanwhile()), "large": large}[WHAT]()
finally:
    if ours(): print(f"      {ours()} of ours still run", flush=True)
left = subprocess.run(["schtasks", "/Query", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
ok("no hidden task is left", "blood-mail-swap" not in left)
hidden = [w for w in ("secret", "example.test", str(TOP).lower(), os.environ["USERNAME"].lower()) if w in "\n".join(said).lower()]
ok("no mail, address, name or path was written", not hidden, len(hidden))
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
