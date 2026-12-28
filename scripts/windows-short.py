#!/usr/bin/env python3
"""Lets a program that is out become the one that is tried, in Windows, with invented mail. .github/workflows/windows-short.yml starts it.

Usage: windows-short.py OLD NEW OUT works|is-busy|works-on-linux
OLD and NEW are the archives of scripts/build-release.sh --test, so that they take what is signed with the key for tests. OUT is the archive of the
same version as OLD that everybody has. It takes only what our own key signs, so there the new version is put in its place by hand.

is-busy is for the commit from before the fault was mended. Then the update has to fail for that reason and no other, and the mail has to be as it was.

works-on-linux is to try this script itself, with the real programs for Linux, before a run in Windows is used for it. It says nothing about Windows,
and its last line says so. scripts/windows-short-linux.sh builds what it needs.

All cases are run, also after one that went wrong. It ends with 1 when something is wrong with the program, and with 3 when nothing was, but something
could not be seen: mostly because the time was too short. MINUTES says how long all of it may take.

No store is ever opened here, only copies of it, but for the ones that are made before anything is tried. It leaves nothing behind.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import queue
import shutil
import signal
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import http.server

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("update_try", os.path.join(HERE, "update-try.py"))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

BUSY = "another program is using the mail store"
WINDOWS, END = base.WINDOWS, base.END
SYSTEM, ADMINS, USERS = "S-1-5-18", "S-1-5-32-544", "S-1-5-32-545"
OK = "ok   " if WINDOWS else "ok (only Linux)"
ENOUGH = 60 * float(os.environ.get("MINUTES", "40"))
began = time.monotonic()
checks = 0


class Wrong(Exception):
    """The program did not do what it has to."""


class Unseen(Exception):
    """Something could not be looked at, or not in time. That says nothing about the program."""


def check(ok, what, more=""):
    global checks
    if not ok:
        raise Wrong(f"{what}\n{more}")
    checks += 1
    print(f"{OK} {what}", flush=True)


def left(most):
    """How long something may take, that never needs more than this."""
    rest = ENOUGH - (time.monotonic() - began)
    if rest <= 0:
        raise Unseen(f"TOO LITTLE TIME: the {ENOUGH / 60:.0f} minutes for all of it are over")
    return min(most, rest)


def size(path):
    return os.path.getsize(path) if os.path.exists(path) else 0


# The columns that a later format has added to these tables, since which one, and what an older store says by not having them. The steps that change
# a store do nothing else to drafts and to what waits, so all other columns have to be as they were. A new one that is not named here is red.
ADDED = {"drafts": {"files": (15, ""), "remind": (16, 0), "sign": (18, 0)}, "posts": {"at": (16, 0), "remind": (16, 0)}}


def rows_of(db, table, where):
    """Whole rows, by their number. What is not text or a number is told by its sum."""
    version = db.execute("PRAGMA user_version").fetchone()[0]
    r = db.execute(f"SELECT * FROM {table} WHERE {where}")
    names = [c[0] for c in r.description]
    plain = {n: value for n, (since, value) in ADDED[table].items() if version < since}
    return {x["id"]: plain | {n: hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else v for n, v in x.items()} for x in (dict(zip(names, line)) for line in r.fetchall())}


def look(path):
    """What is in a store, from a copy of the file and its log. The store itself is not opened, because that alone can write in it."""
    with tempfile.TemporaryDirectory(prefix="mail-look-") as there:
        copy = os.path.join(there, "copy.db")
        shutil.copyfile(path, copy)
        if size(path + "-wal"):
            shutil.copyfile(path + "-wal", copy + "-wal")
        with contextlib.closing(sqlite3.connect(copy)) as db:
            drafts = rows_of(db, "drafts", "1")
            # The files of drafts came with format 15. There is no column for an address to answer to in any of them.
            has_files = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'draft_files'").fetchone()
            for n, d in drafts.items():
                d["attached"] = [[*x[:4], hashlib.sha256(x[4]).hexdigest()] for x in db.execute("SELECT id, name, kind, size, data FROM draft_files WHERE draft = ? ORDER BY id", (n,))] if has_files else []
            texts = {n: hashlib.sha256(data).hexdigest() for n, data in db.execute("SELECT id, data FROM raw")}
            return {
                "format": db.execute("PRAGMA user_version").fetchone()[0],
                "sound": db.execute("PRAGMA quick_check(3)").fetchall() == [("ok",)],
                "mail": sorted((s, texts.get(n, "no text")) for n, s in db.execute("SELECT id, subject FROM messages")),
                "drafts": {n: d for n, d in drafts.items() if d["gone"] == 0},
                # With the draft that each was made from, which comes back when it is not sent.
                "posts": {n: p | {"written": drafts.get(p["draft"])} for n, p in rows_of(db, "posts", "1").items()},
            }


def words(drafts):
    return sorted(f"{d['subject']}={d['body'].strip()}" for d in drafts)


def changed(had, now, later=()):
    """What is not as it was, in words. Nothing may be, but for mail that was added since, once each."""
    out = [] if now["sound"] else ["the file is damaged"]
    if [x for x in now["mail"] if x[0] not in later] != had["mail"] or sorted(s for s, _ in now["mail"] if s in later) != sorted(later):
        out.append(f"mail: {had['mail']} is {now['mail']}")
    for kind in "drafts", "posts":
        for n in sorted(had[kind].keys() | now[kind].keys()):
            a, b = had[kind].get(n), now[kind].get(n)
            if a is None or b is None:
                out.append(f"{kind} {n} is {'missing' if b is None else 'more than there was'}")
            else:
                out += [f"{kind} {n} {c}: {a.get(c, 'not there')!r} is {b.get(c, 'not there')!r}" for c in sorted(a.keys() | b.keys()) if c not in a or c not in b or a[c] != b[c]]
    return out


def gone_back(had):
    """What a store has to have when its owner has gone back to the copy. What waited can have been sent since, so it is a draft again, and nothing waits.
    That is done by store/kept.blood, which also gives the draft its next version. All else of it stays."""
    return had | {"drafts": had["drafts"] | {p["draft"]: p["written"] | {"gone": 0, "version": p["written"]["version"] + 1} for p in had["posts"].values()}, "posts": {}}


def kept(f, had, what, later=()):
    """The store has all that it had. The log gets a sum of each draft and of each message that waits, before and after."""
    now = look(f.store)
    total = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16] if x else "none"
    for kind in "drafts", "posts":
        for n in sorted(had[kind].keys() | now[kind].keys()):
            a, b = had[kind].get(n), now[kind].get(n)
            print(f"      {f.name}: {'draft' if kind == 'drafts' else 'waiting'} {n}, before {total(a)}, now {total(b)}", flush=True)
    wrong = changed(had, now, later)
    check(not wrong, f"{f.name}: {what}", "\n".join(wrong))


def row(db, table, **values):
    """Adds a row, with nothing in what is not said."""
    for _, name, kind, needed, default, _ in db.execute(f"PRAGMA table_info({table})").fetchall():
        if name not in values and name != "id" and needed and default is None:
            values[name] = 0 if kind == "INTEGER" else b"" if kind == "BLOB" else ""
    return db.execute(f"INSERT INTO {table}({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values())).lastrowid


def powershell(command, *args):
    # The names come as variables of the environment, so that nothing in them is taken for a command. The folders with modules can be those of
    # another PowerShell, that started us, and then this one finds commands of its own that it cannot load.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"} | {f"ARG{i}": a for i, a in enumerate(args)}
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "$ErrorActionPreference = 'Stop'; " + command], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=left(180))
    except subprocess.TimeoutExpired:
        raise Unseen("TOO LITTLE TIME: PowerShell did not answer in 3 minutes")
    if r.returncode != 0:
        raise Unseen(f"PowerShell: {r.stderr.decode('utf-8', 'replace')}")
    return r.stdout.decode("utf-8", "replace").split()


def who_may(path):
    """The identities that are let in, as Windows numbers them. On Linux it is only this user, or others too."""
    if not WINDOWS:
        return {me} | ({USERS} if os.stat(path).st_mode & 0o077 else set())
    return set(powershell("[IO.File]::GetAccessControl($env:ARG0).GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | "
                          "Where-Object { $_.AccessControlType -eq 'Allow' } | ForEach-Object { $_.IdentityReference.Value }", path))


def let_in(folder, others):
    """This user has the folder and what is made in it, and others can look or not. Nothing comes from the folder above, or from how Python made it."""
    if not WINDOWS:
        os.chmod(folder, 0o755 if others else 0o700)
        return
    grants = [f"*{x}:(OI)(CI)F" for x in (ADMINS, SYSTEM, me)] + ([f"*{USERS}:(OI)(CI)RX"] if others else [])
    for args in ["/reset"], ["/inheritance:r", *(y for x in grants for y in ("/grant", x))]:
        r = subprocess.run(["icacls", folder, *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=left(60))
        if r.returncode != 0:
            raise Unseen(f"icacls {folder}: {(r.stdout + r.stderr).decode('utf-8', 'replace')}")


def unpack(archive, to):
    with tarfile.open(archive) as t:
        t.extractall(to, filter="data")
    if not os.path.isfile(os.path.join(to, "mail" + END)):
        raise Unseen(f"{archive} has no program for this system")
    return to


def publish(archive, version, store):
    """Makes this the newest version on the page: the archive as it would be sent out, signed with the key for tests."""
    with open(archive, "rb") as f:
        base.Page.file = f.read()
    describe = lambda name, data, **more: {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), **more}
    with tarfile.open(fileobj=io.BytesIO(base.Page.file)) as t:
        holds = [describe(m.name, t.extractfile(m).read()) for m in t.getmembers() if m.isfile()]
    body = json.dumps({
        "format": 1, "version": version, "date": "2026-12-28", "from": "0.1.0", "store": store, "news": ["Invented for a test"], "share": 100, "urgent": False,
        "files": [{"system": base.SYSTEM, **describe("a.tar.gz", base.Page.file, holds=holds)}],
    }).encode()
    base.Page.text = base.cases.sign(base.SEED, base.PURPOSE + body)[1].hex().encode() + b"\n" + body


class Place:
    """A folder with a program that only this user can use, and a store in one where everybody can look, because --store can name any."""

    def __init__(self, name, program):
        self.name = name
        self.home = tempfile.mkdtemp(prefix="p-", dir=work)
        let_in(self.home, False)
        self.root = os.path.join(self.home, "program")
        os.mkdir(self.root)
        self.open = os.path.join(self.home, "open")
        os.mkdir(self.open)
        let_in(self.open, True)
        self.store = os.path.join(self.open, "mail.db")
        self.env = own_env(self.home) | {"MAIL_UPDATE_FROM": page}
        self.use(program)

    def use(self, program):
        """Puts these files in place of what is installed, as somebody does by hand."""
        for turn in range(50):
            try:
                shutil.copytree(program, self.root, dirs_exist_ok=True)
                return
            except (OSError, shutil.Error) as e:
                # A program that has just ended can still be held for a moment, by Windows or by what looks for viruses.
                why = e
                time.sleep(0.2)
        raise Unseen(f"the files could not be put in place: {why}")

    def start(self, *args):
        return subprocess.Popen([os.path.join(self.root, "mail" + END), "--store", self.store, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env, start_new_session=not WINDOWS)

    def run(self, *args):
        p = self.start(*args)
        try:
            limit = left(300)
            out, _ = p.communicate(timeout=limit)
        except (subprocess.TimeoutExpired, Unseen):
            stop(p)
            raise Unseen(f"TOO LITTLE TIME: {self.name}: mail {' '.join(args)} had not ended when its time was over, which is 5 minutes at most. It is slow, or it hangs")
        return p.returncode, out.decode("utf-8", "replace")

    def well(self, *args):
        code, out = self.run(*args)
        check(code == 0, f"{self.name}: mail " + " ".join(a if len(a) < 30 else "FILE" for a in args), out)
        return out

    def letter(self, name, more=b""):
        path = os.path.join(self.home, name + ".eml")
        with open(path, "wb") as f:
            f.write(base.MAIL % (name.encode(), name.encode()) + more)
        return path

    def bring(self, name):
        # To an account of its own: no version adds mail to one that has a server.
        self.well("import", "--account", "later", "--address", "later@example.test", self.letter(name))

    def shows(self, had, later):
        """What the program itself says that it has. A store that only SQLite can read is of no use."""
        said = json.loads(self.well("list", "--json"))
        there = sorted(t["from_message"]["subject"] for t in said["threads"])
        check(there == sorted([s for s, _ in had["mail"]] + later), f"{self.name}: the program lists all mail", str(there))
        said = json.loads(self.well("drafts", "--json"))
        there = sorted(f"{d['from_message']['subject']}={d['from_message']['body'].strip()}" for d in said["drafts"])
        check(there == words(had["drafts"].values()), f"{self.name}: and the drafts", str(there))

    def waits(self):
        said = json.loads(self.well("scheduled", "--json"))
        check([x["subject"] for x in said["scheduled"]] == ["queued"], f"{self.name}: and what waits for its time", str(said))

    def files(self):
        return {n: size(os.path.join(self.open, n)) for n in sorted(os.listdir(self.open))}

    def originals(self):
        return [os.path.join(self.open, n) for n in self.files() if n.startswith("mail.db.original-") and not n.endswith(".seen")]

    def closed(self, *more):
        """Every file with mail in it is for this user only, whatever the folder says."""
        with_mail = [n for n in self.files() if n in ("mail.db", "mail.db-wal", "mail.db.before", "mail.db.kept") or n.startswith(("mail.db.original-", "mail.db.replaced-")) and not n.endswith(".seen")]
        check(all(n in with_mail for n in more), f"{self.name}: {', '.join(more)} are there to look at", str(self.files()))
        for n in with_mail:
            may = who_may(os.path.join(self.open, n))
            check(may and may <= {me, SYSTEM, ADMINS}, f"{self.name}: nobody else can read {n}", str(may))

    def gone(self):
        for _ in range(20):
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                return
            time.sleep(0.2)


def stop(p):
    """Ends it and all it has started, at once."""
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, signal.SIGKILL)
    p.wait(60)


def own_env(home):
    """What a program is started with: folders of its own, and nothing from who started this."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MAIL_", "XDG_", "DBUS_"))}
    env |= {k: home for k in ("LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME")}
    return env if WINDOWS else env | {"XDG_CONFIG_HOME": os.path.join(home, "config"), "XDG_STATE_HOME": os.path.join(home, "state"), "XDG_RUNTIME_DIR": home}


def first_line(p, most):
    """What a program that goes on says first. The rest is read too, or it would wait for us."""
    lines = queue.Queue()

    def read():
        for line in p.stdout:
            lines.put(line)
        lines.put(b"")

    threading.Thread(target=read, daemon=True).start()
    try:
        return lines.get(timeout=left(most)).strip()
    except queue.Empty:
        raise Unseen(f"TOO LITTLE TIME: it had not said that it is ready in {most} s")


def who_queued(version):
    """Where the message that waits comes from. It is said in the log and in the result, because only one of the two is the queue of the program itself."""
    if version == "0.1.3":
        return "the message that waits was put in line by 0.1.3 itself, with `mail send --at`, for a server that does not exist"
    return f"the message that waits was WRITTEN IN THE STORE BY THIS TRIAL, and not by the queue of {version}, which cannot wait for a chosen time"


def fill(f, version, logged=False, large=0):
    """Invented mail, made with the old program itself. Gives what is in it, and the sum of the file when nothing is in its log."""
    letters = [f.letter("first"), f.letter("second")]
    for n in range(large):
        text = os.urandom(3_000_000).hex()
        letters.append(f.letter(f"large{n}", "".join(text[i:i + 76] + "\r\n" for i in range(0, len(text), 76)).encode()))
    f.well("import", "--account", "work", "--address", "me@example.test", *letters)
    for subject, text in ("olddraft", "Before"), ("queued", "Waits"):
        f.well("write", "--account", "1", "--to", "bo@example.test", "--cc", "cy@example.test", "--bcc", "di@example.test", "--subject", subject, "--body", text)
    if version != "0.1.0":
        # 0.1.0 has no files in drafts.
        f.well("attach", "1", f.letter("attached"))
    with contextlib.closing(sqlite3.connect(f.store)) as db:
        if version == "0.1.3":
            # A server that does not exist, so that it can wait for its time there. Nothing can be sent: no password is known.
            row(db, "servers", account=1, url="imaps://mail.example.test", user="me@example.test", state="ready")
            row(db, "outlets", account=1, url="smtps://mail.example.test", user="me@example.test")
        else:
            # An hour ago, so that no version moves it when the clock of the computer is set back a little.
            now = int(time.time())
            undo = row(db, "undos", at=now, actor="owner", action="send-draft", done=0)
            row(db, "posts", account=1, draft=2, undo=undo, stage="waiting", due=now - 3600, message_id="waits@example.test", sender="me@example.test", recipients="bo@example.test\ncy@example.test\ndi@example.test", raw=b"Subject: queued\r\n\r\nWaits\r\n")
            db.execute("UPDATE drafts SET gone = 1, version = version + 1 WHERE id = 2")
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    if version == "0.1.3":
        f.well("send", "2", "--at", time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400)))
    if logged:
        # A log that is not in the file yet, as after a loss of power. What is copied while it is open is put back when it is closed.
        with contextlib.closing(sqlite3.connect(f.store)) as db:
            db.execute("PRAGMA wal_autocheckpoint = 0")
            db.execute("UPDATE drafts SET body = 'In the log' WHERE subject = 'olddraft'")
            db.commit()
            for end in "", "-wal":
                shutil.copyfile(f.store + end, os.path.join(f.home, "kept" + end))
        for end in "-wal", "-shm":
            if os.path.exists(f.store + end):
                os.remove(f.store + end)
        for end in "", "-wal":
            shutil.copyfile(os.path.join(f.home, "kept" + end), f.store + end)
    print(f"      {f.name}: {who_queued(version)}", flush=True)
    had = look(f.store)
    names = sorted(["first", "second"] + [f"large{n}" for n in range(large)])
    check(had["sound"] and [s for s, _ in had["mail"]] == names and all(len(t) == 64 for _, t in had["mail"]) and words(had["drafts"].values()) == ["olddraft=" + ("In the log" if logged else "Before")] and words(p["written"] for p in had["posts"].values()) == ["queued=Waits"],
          f"{f.name}: the store of {version} has what was put in it", str(had))
    people = [(d["recipients"], d["copies"], d["hidden"]) for d in (had["drafts"][1], had["posts"][1]["written"])]
    check(all("bo@" in a and "cy@" in b and "di@" in c for a, b, c in people) and all(x in had["posts"][1]["recipients"] for x in ("bo@", "cy@", "di@")) and had["posts"][1]["due"] > 0
          and len(had["drafts"][1]["attached"]) == (version != "0.1.0"), f"{f.name}: with who each is for, when it leaves, and a file if {version} can have one", str(had))
    check((size(f.store + "-wal") > 0) == logged, f"{f.name}: its log is {'not ' if logged else ''}empty", str(f.files()))
    return had, None if logged else base.digest(f.store)


def failed(f, had, before, out):
    """The update did not go through, for this reason only. Nothing has opened the store since, but a copy."""
    check(BUSY in out, f"{f.name}: it fails for the reason that is known", out)
    check(os.path.exists(f.store) and look(f.store)["format"] == had["format"], f"{f.name}: the store has the format it had", str(f.files()))
    kept(f, had, "and all that was in it")
    copies = f.originals()
    check(len(copies) >= 1 and not any(".next" in n or n.endswith(".new") for n in f.files()), f"{f.name}: a copy was made, and nothing half done is left", str(f.files()))
    now = base.digest(f.store)
    check(size(f.store + "-wal") == 0, f"{f.name}: nothing is in the log", str(f.files()))
    check([base.digest(x) for x in copies] == [now] and os.path.basename(copies[0]).endswith(now[:16]), f"{f.name}: the store is byte for byte what the new version copied before it began", f"{now} {copies}")
    if before:
        check(now == before, f"{f.name}: and byte for byte what it was before that version was started", f"{before} {now}")


def goes_on(f, had, version, later="third"):
    """The old version has the store again, and its owner goes on."""
    check(version in f.well("version"), f"{f.name}: {version} is used")
    f.shows(had, [])
    if version == "0.1.3":
        f.waits()
    f.bring(later)
    kept(f, had, "new mail is there beside the old", [later])


def updated(f, had, before, out, signed):
    """The new version has the store. By hand and with nothing in the log this is the proof that a store is copied byte for byte. An old version that
    updates itself writes in its store first, so there the copies are only the same as each other."""
    now = look(f.store)
    check(now["format"] == new["store"] and new["store"] > had["format"], f"{f.name}: the store has the new format", f"{out}\n{f.files()}")
    kept(f, had, "and all that was in it")
    copies = f.originals() + ([f.store + ".kept"] if signed else [])
    check(len(f.originals()) == 1 and all(os.path.exists(x) for x in copies) and not any(".next" in n or n.endswith(".new") for n in f.files()), f"{f.name}: the copies are there, and nothing half done", str(f.files()))
    for x in copies:
        there = look(x)
        check(there["format"] == had["format"] and not changed(had, there), f"{f.name}: {os.path.basename(x)} is the store from before", "\n".join(changed(had, there)))
    if before and not signed:
        check([base.digest(x) for x in copies] == [before], f"{f.name}: and byte for byte what it was before the new version was started", f"{before} {copies}")
    elif signed:
        check(len({base.digest(x) for x in copies}) == 1, f"{f.name}: and both copies are the same, byte for byte")
    check(new["version"] in f.well("version"), f"{f.name}: the new version is used")
    f.closed("mail.db", *(["mail.db.kept"] if signed else []))
    f.shows(had, [])
    if old["version"] == "0.1.3":
        f.waits()
    f.bring("third")


def signed_case(logged):
    f = Place("signed" + (", with a log" if logged else ""), old_folder)
    try:
        had, before = fill(f, old["version"], logged)
        code, out = f.run("update")
        if expect == "is-busy":
            with open(os.path.join(f.root, "versions", "state"), encoding="utf-8") as s:
                state = s.read()
            check(f"bad {new['version']}" in state, f"{f.name}: the version is not tried again", state)
            # The old program wrote in its store before it began, so what counts is what the new one copied.
            failed(f, had, None, out)
            goes_on(f, had, old["version"])
            return
        check(code == 0 and f"Updated to {new['version']}" in out, f"{f.name}: it is updated", out)
        updated(f, had, before, out, True)
        if logged:
            return
        # Only a copy from 0.1.3 can be gone back to. The older ones are kept, and going back to them is not offered.
        usable = old["version"] == "0.1.3"
        code, out = f.run("update", "back")
        check(code != 0 and "the version before cannot use the store any more" in out and new["version"] in f.well("version"), f"{f.name}: the version before cannot use the store, and it says so", out)
        check(("update back copy" in out) == usable, f"{f.name}: and that there is a copy to go back to{'' if usable else ' is not said'}", out)
        code, out = f.run("update", "back", "copy")
        if not usable:
            check(code != 0 and "it is from before 0.1.3" in out and look(f.store)["format"] == new["store"], f"{f.name}: a copy from before 0.1.3 is not put back", out)
            f.shows(had, ["third"])
            return
        check(code == 0 and "This is lost" in out and new["version"] in f.well("version"), f"{f.name}: what is lost is said first", out)
        day = json.loads(f.well("update", "back", "copy", "--json"))["copy"]
        f.well("update", "back", "copy", day)
        check(old["version"] in f.well("version"), f"{f.name}: the old version is back")
        # What waited can have been sent since, so it is a draft, and the owner decides.
        was = gone_back(had)
        check(look(f.store)["format"] == had["format"], f"{f.name}: with the format from before", str(f.files()))
        kept(f, was, "and with what was in the copy, where what waited is a draft")
        f.closed("mail.db", "mail.db.replaced-1")
        f.shows(was, [])
        f.bring("fourth")
    finally:
        f.gone()


def by_hand(logged):
    f = Place("by hand" + (", with a log" if logged else ""), out_folder)
    try:
        had, before = fill(f, old["version"], logged)
        f.use(new_folder)
        code, out = f.run("list")
        if expect == "is-busy":
            check(code != 0, f"{f.name}: it says that it failed", out)
            failed(f, had, before, out)
            f.use(out_folder)
            goes_on(f, had, old["version"])
            return
        check(code == 0, f"{f.name}: it opens the store", out)
        updated(f, had, before, out, False)
    finally:
        f.gone()


def daemon_case():
    """The program that changes the store goes on with it, and its log has mail in it while others can look in the folder."""
    f = Place("daemon", out_folder)
    p = None
    try:
        had, _ = fill(f, old["version"])
        with open(os.path.join(f.open, "probe"), "wb"):
            pass
        check(USERS in who_may(os.path.join(f.open, "probe")), f"{f.name}: others can read what is made there without a word")
        f.use(new_folder)
        p = f.start("daemon")
        first = first_line(p, 300)
        check(first == b"ready", f"{f.name}: it is ready", str(first))
        f.bring("third")
        check(size(f.store + "-wal") > 0, f"{f.name}: the new mail is in the log", str(f.files()))
        f.closed("mail.db", "mail.db-wal")
        stop(p)
        now = look(f.store)
        check(now["format"] == new["store"], f"{f.name}: the store has the new format when it is ended", str(f.files()))
        kept(f, had, "and nothing is lost", ["third"])
        f.shows(had, ["third"])
    finally:
        if p and p.poll() is None:
            stop(p)
        f.gone()


def cut_case():
    """All of it is ended while the copy that is changed is there. The next start does the rest."""
    for turn in range(1, 6):
        f = Place(f"cut off, try {turn}", old_folder)
        p = None
        try:
            had, _ = fill(f, old["version"], large=12)
            p = f.start("update")
            # It says a few lines, which stay in the pipe.
            while p.poll() is None and not size(f.store + ".next"):
                try:
                    left(1)
                except Unseen:
                    stop(p)
                    raise
                time.sleep(0.001)
            late = p.poll() is not None
            stop(p)
            if late or not os.path.exists(f.store + ".next"):
                print(f"      {f.name}: it was done before it could be ended", flush=True)
                continue
            now = look(f.store)
            check(now["format"] == had["format"], f"{f.name}: the store has the format from before", f"{now['format']} {f.files()}")
            kept(f, had, "and all that was in it")
            out = ""
            for _ in range(3):
                code, out = f.run("list")
                if look(f.store)["format"] == new["store"]:
                    break
            check(code == 0 and look(f.store)["format"] == new["store"] and new["version"] in f.well("version"), f"{f.name}: the next start does the rest", f"{out}\n{f.files()}")
            kept(f, had, "with all mail, drafts and what waits")
            f.closed("mail.db", "mail.db.kept")
            return
        finally:
            if p and p.poll() is None:
                stop(p)
            f.gone()
    raise Unseen("in five tries it was never ended in the middle, so nothing was shown")


def finds_case():
    """Changes one thing at a time in copies of a store that the old program made. Each has to be found, or that all is as it was would say nothing."""
    f = Place("finds", old_folder)
    try:
        had, _ = fill(f, old["version"])
        copy = os.path.join(f.home, "changed.db")

        def after(*changes):
            shutil.copyfile(f.store, copy)
            with contextlib.closing(sqlite3.connect(copy)) as db:
                for sql in changes:
                    check(db.execute(sql).rowcount == 1, f"{f.name}: one row is changed by {sql if len(sql) < 90 else sql[:90] + '...'}")
                db.commit()
            return look(copy)

        def found(what, was, now, word):
            wrong = changed(was, now)
            check(any(word in x for x in wrong), f"{f.name}: it is seen that {what}", str(wrong))

        check(not changed(had, after()), f"{f.name}: nothing is said of what is the same")
        with contextlib.closing(sqlite3.connect(copy)) as db:
            columns = {t: [(c[1], c[2]) for c in db.execute(f"PRAGMA table_info({t})") if c[1] != "id"] for t in ("drafts", "posts", "draft_files")}
        other = {"INTEGER": "{0} + 1", "TEXT": "{0} || 'x'", "BLOB": "x'00'"}
        for table, n, part in ("drafts", 1, "drafts 1"), ("drafts", 2, "posts 1 written"), ("posts", 1, "posts 1"):
            for name, kind in columns[table]:
                now = after(f"UPDATE {table} SET {name} = {other[kind].format(name)} WHERE id = {n}")
                found(f"{name} of {part} is another", had, now, "drafts 1 is missing" if (part, name) == ("drafts 1", "gone") else part if part.endswith("written") else f"{part} {name}:")
        for name, kind in columns["draft_files"]:
            found(f"{name} of a file is another", had, after(f"UPDATE draft_files SET {name} = {other[kind].format(name)} WHERE id = 1"), "drafts 1 attached:")
        if columns["draft_files"]:
            found("a file is gone", had, after("DELETE FROM draft_files WHERE id = 1"), "drafts 1 attached:")
        found("nobody is to get a message that waits", had, after("UPDATE posts SET recipients = '' WHERE id = 1"), "posts 1 recipients:")
        found("nobody is to get a draft", had, after("UPDATE drafts SET recipients = '' WHERE id = 1"), "drafts 1 recipients:")
        found("a draft is gone", had, after("DELETE FROM drafts WHERE id = 1"), "drafts 1 is missing")
        found("what waits is gone", had, after("DELETE FROM posts WHERE id = 1"), "posts 1 is missing")
        found("the text of a mail is another", had, after("UPDATE raw SET data = x'00' WHERE id = (SELECT id FROM messages WHERE subject = 'first')"), "mail:")
        found("a mail has no text", had, after("DELETE FROM raw WHERE id = (SELECT id FROM messages WHERE subject = 'first')"), "mail:")
        found("mail is gone", had, after("DELETE FROM messages WHERE subject = 'first'"), "mail:")
        for table in "drafts", "posts":
            names = ", ".join(c[0] for c in columns[table])
            found(f"one of the {table} is there twice", had, after(f"INSERT INTO {table}({names}) SELECT {names} FROM {table} WHERE id = 1"), "more than there was")
        # What store/kept.blood does to a copy that the owner goes back to, and then the same with something wrong.
        back, was = ("UPDATE drafts SET gone = 0, version = version + 1 WHERE id = 2", "DELETE FROM posts WHERE id = 1"), gone_back(had)
        check(not changed(was, after(*back)), f"{f.name}: what waited may be a draft after going back")
        found("it is not in line any more, but also no draft", was, after(back[1]), "drafts 2 is missing")
        found("it is a draft and still waits", was, after(back[0]), "posts 1 is more than there was")
        for name in "recipients", "copies", "hidden", "body":
            found(f"it is a draft without its {name}", was, after(*back, f"UPDATE drafts SET {name} = '' WHERE id = 2"), f"drafts 2 {name}:")
    finally:
        f.gone()


def said_of(folder):
    r = subprocess.run([os.path.join(folder, "mail" + END), "version", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=left(120), env=own_env(work))
    if r.returncode != 0:
        raise Wrong(f"{folder}: the program does not say its version, but {r.returncode} and {r.stdout + r.stderr}")
    return json.loads(r.stdout)


def all_of(plan):
    """Runs every case, whatever came of the one before. Gives those that held, those that were wrong and those that say nothing."""
    good, wrong, unseen = [], [], []
    for name, run in plan:
        start, had_checks = time.monotonic(), checks
        try:
            if left(120) < 120:
                raise Unseen("TOO LITTLE TIME: it was not begun")
            run()
            check(checks - had_checks > 5, f"{name} came to its end in {time.monotonic() - start:.0f} s")
            good.append(name)
        except Wrong as e:
            wrong.append(name)
            print(f"FAIL: {e}", flush=True)
        except (Unseen, subprocess.TimeoutExpired) as e:
            unseen.append(name)
            print(f"NOT SEEN: {name}: {e}", flush=True)
        except Exception:
            # An answer that cannot be read, or a file that is not there. Somebody has to look at it.
            wrong.append(name)
            print(f"FAIL: {name} broke off\n{traceback.format_exc()}", flush=True)
    return good, wrong, unseen


if len(sys.argv) != 5 or sys.argv[4] not in (("works", "is-busy") if WINDOWS else ("works-on-linux",)):
    raise SystemExit(__doc__)
expect = sys.argv[4]
# What is made without a word can be read by others, as on most systems.
os.umask(0o022)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), base.Page)
threading.Thread(target=server.serve_forever, daemon=True).start()
page = f"http://127.0.0.1:{server.server_port}/update.txt"
# With its long name: the variable can have the short one, with ~1 in it.
work = tempfile.mkdtemp(prefix="mail-", dir=os.path.realpath(tempfile.gettempdir()))
try:
    try:
        me = powershell("[Security.Principal.WindowsIdentity]::GetCurrent().User.Value")[0] if WINDOWS else "me"
        old_folder, new_folder, out_folder = (unpack(a, os.path.join(work, n)) for a, n in zip(sys.argv[1:4], ("old", "new", "out")))
        old, new = said_of(old_folder), said_of(new_folder)
        check(said_of(out_folder) == old, "what was built is the version that is out", f"{said_of(out_folder)} {old}")
        check(new["version"] != old["version"] and new["store"] > old["store"], "the new version changes the store", f"{old} {new}")
        publish(sys.argv[2], new["version"], new["store"])
    except Wrong as e:
        print(f"FAIL: {e}")
        raise SystemExit(1)
    except (Unseen, subprocess.TimeoutExpired) as e:
        print(f"NOT SEEN: nothing was begun: {e}")
        raise SystemExit(3)
    plan = [("signed", lambda: signed_case(False)), ("signed-log", lambda: signed_case(True)), ("by-hand", lambda: by_hand(False)), ("by-hand-log", lambda: by_hand(True))]
    if expect != "is-busy":
        plan += [("daemon", daemon_case), ("cut", cut_case)]
    if not WINDOWS:
        plan.insert(0, ("finds", finds_case))
    good, wrong, unseen = all_of(plan)
    print(f"\n{old['version']}: held: {' '.join(good) or 'none'}. Wrong: {' '.join(wrong) or 'none'}. Not seen: {' '.join(unseen) or 'none'}. It took {(time.monotonic() - began) / 60:.0f} minutes. In all of them {who_queued(old['version'])}")
    if wrong:
        print("WRONG")
        raise SystemExit(1)
    if unseen:
        print("NOTHING WRONG WAS SEEN, BUT NOT ALL WAS SEEN")
        raise SystemExit(3)
    # The workflow asks for this line, with all of the names. A run that was cut off does not have it, and one on Linux never does.
    print(f"WHOLE {expect} {old['version']} {' '.join(good)}" if WINDOWS else f"ONLY LINUX, says nothing about Windows: the script came to its end with {old['version']}: {' '.join(good)}")
finally:
    server.shutdown()
    for _ in range(20):
        shutil.rmtree(work, ignore_errors=True)
        if not os.path.exists(work):
            break
        time.sleep(0.2)
