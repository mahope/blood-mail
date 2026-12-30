#!/usr/bin/env python3
"""Uses the real programs as an owner with two devices does: two daemons, and the server that makes them alike.

Usage: scripts/alike-test.py PATH-TO-MAIL PATH-TO-HUB. It takes under a minute, uses an invented account, and leaves nothing behind.
All of it is on 127.0.0.1. The shared account has no password on either device, so no mail server is asked about it. The phone has one more, with a
small mail server in this file.
"""
import base64
import json
import os
import re
import secrets
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

MAIL = os.path.abspath(sys.argv[1])
HUB = os.path.abspath(sys.argv[2])
OWNER = "ida@example.test"
PHRASE = "correct horse battery staple"
INVITED = secrets.token_hex(16)
OPENS_HOME = "the garden gate is green 58"

# What the owner shares. Each is odd enough that it can only come from here, because the server's files are searched for all of it at the end.
DESK, PHONE = "Quince-desk-41", "Fennel-phone-73"
WORK, ADDRESS, SENDER = "heron-work-17", "otter.ida@example.com", "lynx.sales@example.com"
READS, READER = "imaps://badger.example.test", "marten-reader-29"
SENDS, WRITER = "smtps://plover.example.test", "stoat-writer-31"

# Every field that is in a piece, and how the end of the test looks for it. There is no other: a new one stops the test until it is written here.
# "words" is what the owner wrote. "sign" is a signature, with a text, HTML and a name in it. "fixed" is one of a few words that the program has, so its name in
# JSON is looked for in place of it. "piece" is the random name of another piece, which the server gives out itself, with an address after it for some.
# "marks" says who has written.
FIELDS = {
    "kind": "fixed", "removed": "fixed", "left": "fixed", "provider": "fixed", "used": "fixed", "answers": "fixed",
    "name": "words", "address": "words", "url": "words", "user": "words", "senders": "words", "send_url": "words", "send_user": "words",
    "long": "sign", "short": "sign", "sign": "sign",
    "account": "piece", "lent": "piece", "brief": "piece",
    "by": "marks",
}
# These need not be in a piece here: this account has no provider, and the others are only in one that is taken away.
MAY_LACK = {"provider", "removed", "left"}


def check(ok, what):
    if not ok:
        raise SystemExit(f"FAIL: {what}")
    print(f"ok    {what}", flush=True)


def until(what, look, seconds=60):
    """Asks until it is so. Gives how long that took."""
    begun = time.time()
    while time.time() < begun + seconds:
        if look():
            print(f"ok    {what} ({time.time() - begun:.1f} s)", flush=True)
            return
        time.sleep(0.2)
    raise SystemExit(f"FAIL: {what}: not within {seconds} seconds")


class Program:
    """One that runs until it is told to stop."""

    def __init__(self, words, env, ready, log):
        self.words, self.env, self.ready, self.log, self.p = words, env, ready, log, None

    def start(self):
        """All that it says goes in a file, which is searched too."""
        with open(self.log, "ab") as f:
            begun = f.tell()
            self.p = subprocess.Popen(self.words, stdout=f, stderr=subprocess.STDOUT, env=self.env)
        until = time.time() + 60
        while True:
            with open(self.log, "rb") as f:
                f.seek(begun)
                said = f.read().decode()
            if self.ready in said:
                return
            if self.p.poll() is not None or time.time() > until:
                raise SystemExit(f"FAIL: {self.words[0]} said: {said}")
            time.sleep(0.02)

    def stop(self, how=signal.SIGTERM):
        if self.p is None:
            return
        self.p.send_signal(how)
        self.p.wait(30)
        self.p = None


class MailServer:
    """As much of IMAP as a program needs that only reads. One folder, and whoever has the password can come in."""

    def __init__(self):
        self.letters, self.asked = [], []
        self.door = socket.create_server(("127.0.0.1", 0))
        self.url = f"imap://127.0.0.1:{self.door.getsockname()[1]}"
        threading.Thread(target=self.wait, daemon=True).start()

    def add(self, subject):
        n = len(self.letters) + 1
        self.letters.append(f"From: Bo <bo@example.test>\r\nTo: home@example.org\r\nMessage-ID: <home{n}@example.test>\r\nSubject: {subject}\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\n\r\nHello\r\n".encode())

    def wait(self):
        while True:
            try:
                line, _ = self.door.accept()
            except OSError:
                return
            threading.Thread(target=self.talk, args=(line,), daemon=True).start()

    def talk(self, line):
        with line, line.makefile("rb") as f:
            try:
                line.sendall(b"* OK [CAPABILITY IMAP4rev1] ready\r\n")
                known = False
                while raw := f.readline():
                    tag, _, said = raw.decode().rstrip("\r\n").partition(" ")
                    word = " ".join(said.split(" ")[:2 if said.upper().startswith("UID ") else 1]).upper()
                    self.asked.append(word)
                    good = f"{tag} OK done\r\n".encode()
                    if word == "LOGIN":
                        known = said.endswith(f'"{OPENS_HOME}"')
                        line.sendall(good if known else f"{tag} NO [AUTHENTICATIONFAILED] no\r\n".encode())
                    elif word == "CAPABILITY":
                        line.sendall(b"* CAPABILITY IMAP4rev1\r\n" + good)
                    elif word == "LOGOUT":
                        line.sendall(b"* BYE\r\n" + good)
                        return
                    elif not known:
                        line.sendall(f"{tag} NO not now\r\n".encode())
                    elif word == "LIST":
                        line.sendall(b'* LIST () "/" "INBOX"\r\n' + good)
                    elif word == "EXAMINE":
                        n = len(self.letters)
                        line.sendall(f"* {n} EXISTS\r\n* 0 RECENT\r\n* FLAGS (\\Seen \\Flagged \\Deleted)\r\n* OK [UIDVALIDITY 7] ok\r\n* OK [UIDNEXT {n + 1}] ok\r\n{tag} OK [READ-ONLY] open\r\n".encode())
                    elif word == "UID SEARCH":
                        line.sendall(("* SEARCH" + "".join(f" {n}" for n in self.chosen(said)) + "\r\n").encode() + good)
                    elif word == "UID FETCH":
                        line.sendall(b"".join(self.fetched(n, said) for n in self.chosen(said)) + good)
                    elif word == "NOOP":
                        line.sendall(good)
                    else:
                        line.sendall(f"{tag} BAD what\r\n".encode())
            except OSError:
                pass

    def chosen(self, said):
        """The numbers that are asked about. In a search that is all, or a range after UID."""
        found = re.search(r"\bUID (?:FETCH )?([0-9*][0-9:,*]*)", said)
        if not found:
            return range(1, len(self.letters) + 1)
        out = set()
        for part in found[1].split(","):
            a, _, b = part.partition(":")
            a, b = (len(self.letters) if x == "*" else int(x) for x in (a, b or a))
            out |= {n for n in range(1, len(self.letters) + 1) if min(a, b) <= n <= max(a, b)}
        return sorted(out)

    def fetched(self, n, said):
        raw, out = self.letters[n - 1], f"* {n} FETCH (UID {n} FLAGS ()"
        if "RFC822.SIZE" in said:
            out += f" RFC822.SIZE {len(raw)}"
        if "INTERNALDATE" in said:
            out += ' INTERNALDATE " 1-Dec-2026 10:00:00 +0100"'
        if "ENVELOPE" in said:
            out += f' ENVELOPE (NIL NIL NIL NIL NIL NIL NIL NIL NIL "<home{n}@example.test>")'
        cut = re.search(r"BODY\.PEEK\[(HEADER)?\](?:<(\d+)\.(\d+)>)?", said)
        if not cut:
            return f"{out})\r\n".encode()
        part = raw[:raw.index(b"\r\n\r\n") + 4] if cut[1] else raw
        at = f"<{cut[2]}>" if cut[2] else ""
        if cut[2]:
            part = part[int(cut[2]):int(cut[2]) + int(cut[3])]
        return f"{out} BODY[{cut[1] or ''}]{at} {{{len(part)}}}\r\n".encode() + part + b")\r\n"


class Device:
    def __init__(self, folder, name):
        self.name = name
        self.home = f"{folder}/{name}"
        self.log = f"{self.home}/said.txt"
        self.lacks, self.shown = [], ""
        os.mkdir(self.home, 0o700)
        self.store = f"{self.home}/mail.db"
        self.env = {"HOME": self.home, "PATH": "/usr/bin:/bin", "XDG_CONFIG_HOME": f"{self.home}/config"}
        self.daemon = Program([MAIL, "--store", self.store, "daemon"], self.env, "ready", self.log)

    def mail(self, *words, typed="", ok=True):
        r = subprocess.run([MAIL, "--store", self.store, *words], input=typed, capture_output=True, text=True, env=self.env, timeout=120)
        if ok and r.returncode != 0:
            raise SystemExit(f"FAIL: {self.name}: {' '.join(words)}: {r.stdout}{r.stderr}")
        return r.stdout + r.stderr

    def sync(self):
        """Asks for news. The shared account has no password, so this says that and ends with 1, and nothing else may be wrong. Gives a line for each account."""
        r = subprocess.run([MAIL, "--store", self.store, "sync"], capture_output=True, text=True, env=self.env, timeout=120)
        out = r.stdout + r.stderr
        lines = {n: next((x for x in out.splitlines() if f"  {n}  " in x), "") for n in self.accounts()}
        wrong = [n for n, x in lines.items() if "problem: " in x and not (n == WORK and f"problem: there is no password for the account {WORK}" in x)]
        if wrong or r.returncode != (1 if any("problem: " in x for x in lines.values()) else 0) or "" in lines.values():
            raise SystemExit(f"FAIL: {self.name}: sync: {r.returncode} {out}")
        return lines

    def about(self):
        return json.loads(self.mail("--json", "devices"))

    def accounts(self):
        return [a["name"] for a in json.loads(self.mail("--json", "accounts"))["accounts"]]

    def says(self):
        return self.mail("signature", "show", "1") if self.accounts() else ""

    def has(self, words):
        """Whether these are in its signature, after it has asked the server for news."""
        self.sync()
        return words in self.says()

    def answers(self, words, yes=True):
        """Waits for the question with these words, and answers it."""
        found = []

        def look():
            self.sync()
            found[:] = [q for q in self.about()["asked"] if words in q["text"]]
            return found

        until(f"the {self.name} asks: {words}", look)
        self.mail("devices", "answer", str(found[0]["question"]), "yes" if yes else "no")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_account(d):
    """An account with a server that does not exist, and with something in each field that is shared. The program tries a server before it adds one, and a signature that
    answers have from somewhere else is chosen in the window, so this is written while nothing runs."""
    path = f"{d.home}/one.eml"
    with open(path, "w", newline="") as f:
        f.write(f"From: Bo <bo@example.test>\r\nTo: {ADDRESS}\r\nMessage-ID: <1@example.test>\r\nSubject: Hello\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\n\r\nHello\r\n")
    d.mail("import", path, "--account", WORK, "--address", ADDRESS)
    db = sqlite3.connect(d.store)
    with db:
        db.execute("INSERT INTO servers(account, url, user, remote, read_only, state, listed, last, round, synced, problem, asked, provider) VALUES(1, ?, ?, '', 0, '', 0, '', 1, 0, '', 1, '')", (READS, READER))
        db.execute("INSERT INTO outlets(account, url, user) VALUES(1, ?, ?)", (SENDS, WRITER))
        db.execute("INSERT INTO senders(account, address) VALUES(1, ?)", (SENDER,))
        n = db.execute("SELECT last FROM sign_count WHERE id = 1").fetchone()[0]
        for i, (account, address, short, text, html, name) in enumerate([
            (0, f"#{n + 1}", 0, "Bittern text 61", "<p>Bittern <b>page</b> 61</p>", "Bittern name 61"),
            (0, f"#{n + 2}", 0, "Curlew text 62", "", "Curlew name 62"),
            (1, SENDER, 0, "Dunlin text 63", "", "Dunlin name 63"),
            (1, SENDER, 1, "Egret text 64", "", ""),
        ], 1):
            db.execute("INSERT INTO signs(id, account, address, short, text, html, name) VALUES(?, ?, ?, ?, ?, ?, ?)", (n + i, account, address, short, text, html, name))
        db.execute("UPDATE sign_count SET last = ? WHERE id = 1", (n + 4,))
        # This address has the first one, and its answers have the second one.
        db.execute("INSERT INTO sign_uses(account, address, used, answers, name, asked, sign) VALUES(1, ?, 'own', ?, 'Fulmar Sales 65', 0, ?)", (SENDER, f"short {n + 2}", n + 1))
    db.close()


def in_pieces(devices):
    """Every field in the pieces that these devices have, with all that was in it: the owner's words, and the marks. Nothing runs now."""
    out = {}
    for d in devices:
        db = sqlite3.connect(d.store)
        for base, here in db.execute("SELECT base, here FROM device_pieces").fetchall():
            for text, sent in ((base, True), (here, False)):
                for name, value in (json.loads(text) if text else {}).items():
                    # What begins like this is only remembered on the device.
                    if name.startswith("@") and not sent:
                        continue
                    if name not in FIELDS:
                        raise SystemExit(f"FAIL: there is a field '{name}' in a piece, and nobody looks for it")
                    kept = out.setdefault(name, set())
                    if FIELDS[name] == "sign":
                        signature = json.loads(value)
                        if not set(signature) <= {"text", "html", "name"}:
                            raise SystemExit(f"FAIL: there is something new in a signature: {sorted(signature)}")
                        kept.update(signature.values())
                    elif FIELDS[name] == "words":
                        kept.update(value.split("\n"))
                    elif FIELDS[name] == "marks":
                        kept.update(value.split(" "))
                    else:
                        kept.update(value.split(" ")[1:])
        db.close()
    return out


def written(word):
    """The ways that a text can stand in a file for everybody: as it is, with two bytes for each letter, as hex, in JSON, or as a part of base64."""
    raw = word.encode()
    out = [raw, json.dumps(word)[1:-1].encode(), word.encode("utf-16-le"), raw.hex().encode(), raw.hex().upper().encode()]
    for n in range(3):
        # Only the letters that nothing before or after it changes.
        held = base64.b64encode(b"x" * n + raw)
        out.append(held[(8 * n + 5) // 6:(n + len(raw)) * 8 // 6])
    return out


def spilled(folder, words):
    """The files that have one of these in them."""
    ways = [x for w in words for x in written(w)]
    out = []
    for at, _, files in os.walk(folder):
        for name in files:
            path = os.path.join(at, name)
            if os.path.isfile(path):
                with open(path, "rb") as f:
                    all_of_it = f.read()
                if any(x in all_of_it for x in ways):
                    out.append(path)
    return out


def finds(folder, words):
    """Shows that nothing of this is missed: each is put in a file there, in each way, and has to be found in that file alone."""
    path = f"{folder}/planted"
    for w in words:
        for x in written(w):
            with open(path, "wb") as f:
                f.write(b"before " + x + b" after")
            found = spilled(folder, [w])
            os.remove(path)
            if found != [path]:
                raise SystemExit(f"FAIL: what was put in a file was looked for, and found in {found}")


def restart(devices, how=signal.SIGTERM):
    for d in devices:
        d.daemon.stop(how)
    for d in devices:
        d.daemon.start()


def all_is_on(d):
    """Whether everything that the owner wrote before it was shared is there. The first time it is not, that is said when the test stops."""
    d.sync()
    d.shown = d.mail("signature", "list")
    d.lacks = [x for x in ("Ida Gadwall 66", "Fulmar Sales 65", SENDER, "Bittern name 61", "Bittern text 61", "Curlew name 62", "Curlew text 62", "Dunlin name 63", "Dunlin text 63", "Egret text 64") if x not in d.shown]
    return not d.lacks


def whole_way(folder, desk, phone, hub):
    url = hub.url
    make_account(desk)
    for p in (hub, desk.daemon, phone.daemon):
        p.start()
    desk.mail("signature", "set", "1", "Words of the desk 1")
    desk.mail("signature", "set", "1", "Words of the short one", "--short")
    desk.mail("signature", "name", "1", "Ida Gadwall 66")

    made = desk.mail("devices", "create", url, OWNER, "--device", DESK, typed=f"{PHRASE}\n{PHRASE}\n{INVITED}\n")
    check("the account is made" in made, "the desk makes the account at the server")
    check(not os.path.exists(f"{hub.folder}/invitation"), "the server took the invitation away, so it makes no other account")
    code = made.split("\n\n")[1].strip()
    check(f"only on this device: {WORK}" in desk.mail("devices"), "nothing is shared before that is said")
    desk.mail("devices", "share", WORK)

    phone.mail("devices", "sign-in", url, OWNER, "--device", PHONE, typed=f"{PHRASE}\n{code}\n")
    check(phone.accounts() == [], "the phone has nothing before there is a yes")
    phone.answers(DESK)
    desk.answers(f"New: {PHONE}")
    until("the account and its signature are on the phone", lambda: phone.has("Words of the desk 1"))
    check(phone.accounts() == [WORK] and "read-only" in phone.mail("status"), "it is there once, and only to be read")
    until("so are all names, and the signatures of the other address", lambda: all_is_on(phone))

    phone.mail("signature", "set", "1", "Words of the phone 2")
    until("what the phone writes is on the desk", lambda: desk.has("Words of the phone 2"))

    restart([desk, phone])
    desk.mail("signature", "set", "1", "Words of the desk 3")
    until("after both programs were started again it goes on", lambda: phone.has("Words of the desk 3"))
    phone.mail("signature", "set", "1", "Words of the phone 4")
    restart([desk, phone], signal.SIGKILL)
    until("also when they were killed right after a change", lambda: desk.has("Words of the phone 4"))
    hub.stop()
    desk.mail("signature", "set", "1", "Words of the desk 5")
    hub.start()
    until("what is written while the server is away is sent when it is back", lambda: phone.has("Words of the desk 5"), 180)

    # The desk does not share the account any more, and then it does again.
    desk.mail("devices", "share", "none")
    phone.mail("signature", "set", "1", "Words of the phone 6")
    for _ in range(5):
        for d in (phone, desk):
            d.sync()
        time.sleep(1)
    check("Words of the desk 5" in desk.says() and "Words of the phone 6" in phone.says(), "after a no to sharing each keeps its own")
    check(desk.accounts() == [WORK] and phone.accounts() == [WORK], "and no account is gone")
    for d in (desk, phone):
        for q in d.about()["asked"]:
            check(q["kind"] == "unshared", f"the {d.name} only tells that it is not shared any more")
            d.mail("devices", "answer", str(q["question"]), "yes")
    for d in (desk, phone):
        d.mail("devices", "share", WORK)
    desk.mail("signature", "set", "1", "Words of the desk 7")
    until("after a yes to sharing again both are alike", lambda: phone.has("Words of the desk 7") and desk.has("Words of the desk 7"))
    phone.mail("signature", "set", "1", "Words of the phone 8")
    until("both ways", lambda: desk.has("Words of the phone 8"))
    check(desk.accounts() == [WORK] and phone.accounts() == [WORK], "the account is there once on both")

    # The phone has another account, with a password and a server that answers. What is wrong with the first one stops neither that nor the sharing.
    home = MailServer()
    home.add("One")
    phone.mail("account", "add", "home", home.url, "home@example.org", "--read-only", typed=f"{OPENS_HOME}\n")
    until("the phone has mail from an account of its own", lambda: "  1 message" in phone.sync()["home"])
    home.add("Two")
    desk.mail("signature", "set", "1", "Words of the desk 8")
    lines = phone.sync()
    check(f"problem: there is no password for the account {WORK}" in lines[WORK], "sync ends with 1 and says which account has no password")
    check("  2 messages" in lines["home"] and "last the same as the server" in lines["home"] and "problem" not in lines["home"], "the other account got its new mail in the same turn")
    until("and what the other device wrote came too", lambda: "Words of the desk 8" in phone.says(), 30)
    check(desk.accounts() == [WORK], "the account that only the phone has is not shared")

    turned = desk.mail("devices", "new-key", "--without", PHONE, typed=f"{PHRASE}\n")
    check("a new key and a new code" in turned and code not in turned, "the desk takes the phone out, with a new key")
    newer = turned.split("\n\n")[1].strip()

    def is_out():
        phone.sync()
        return phone.about()["state"] == "out"

    until("the phone hears that it is out", is_out)
    desk.mail("signature", "set", "1", "Words of the desk 9")
    for _ in range(3):
        desk.sync()
        phone.sync()
        time.sleep(1)
    check("Words of the desk 8" in phone.says() and phone.accounts() == [WORK, "home"], "it keeps what it has, and gets nothing more")
    check([d["name"] for d in desk.about()["devices"]] == [DESK], "only the desk is left in the list")
    check(phone.mail("devices", "sign-in", url, OWNER, typed=f"{PHRASE}\n{code}\n", ok=False).count("signed in\n") == 0, "the old code lets nobody in")
    for d in (desk, phone):
        d.daemon.stop()
    hub.stop()
    home.door.close()
    secret = [PHRASE, code, code.replace("-", ""), newer, newer.replace("-", ""), INVITED, OPENS_HOME]
    check(len(set(secret)) == 7 and all(len(x) > 20 for x in secret), "there are seven texts to look for")
    finds(folder, secret)
    check(spilled(folder, secret) == [], "no password, code or invitation is in any file")
    fields = in_pieces([desk, phone])
    print(f"      what is shared: {', '.join(sorted(fields))}")
    check(set(FIELDS) - set(fields) <= MAY_LACK, "each field that is shared was used here")
    words = {x for name, kind in FIELDS.items() if kind in ("words", "sign", "piece", "marks") for x in fields.get(name, ()) if x}
    check(words >= {WORK, ADDRESS, SENDER, READS, READER, SENDS, WRITER, "Ida Gadwall 66", "Fulmar Sales 65", "Words of the short one"}
          and words >= {f"{bird} {what}" for bird, what in (("Bittern", "text 61"), ("Bittern", "name 61"), ("Curlew", "text 62"), ("Curlew", "name 62"), ("Dunlin", "text 63"), ("Dunlin", "name 63"), ("Egret", "text 64"))}
          and any("page</b> 61" in x for x in words), "and all that the owner wrote is among what is looked for")
    words |= {DESK, PHONE, "Words of", "home@example.org", home.url, "badger.example", "plover.example", "example.com"}
    check(min(len(x) for x in words) >= 8, "none of it is so short that it could be there by chance")
    names = [f'"{x}":' for x in FIELDS]
    for d in (desk, phone):
        check(d.store in spilled(d.home, ["Words of"]) and d.store in spilled(d.home, ['"kind":']), f"the {d.name} has all of it in a file that can be read there")
    finds(hub.folder, sorted(words) + names)
    # What it is meant to know: ADR 20 has the list. The name that the owner signs in with is on it, so this shows that its files can be read here.
    knows = sorted(os.path.basename(x) for x in spilled(hub.folder, [OWNER]))
    check(knows != [], f"the server has the name to sign in with, in {chr(32).join(knows)}")
    check(spilled(hub.logs, ["ready on port"]) == [hub.log], "and what it says is in a file")
    for x in sorted(words) + names:
        if spilled(hub.folder, [x]) + spilled(hub.logs, [x]):
            raise SystemExit(f"FAIL: the server has {x}")
    check(spilled(hub.logs, [OWNER]) == [], "what it says has not even that name")
    check(True, f"and none of these {len(words)} texts or {len(names)} names of fields is in its files, or in what it says")


def main():
    with tempfile.TemporaryDirectory(prefix="alike-test-") as folder:
        at = f"{folder}/hub"
        os.mkdir(at, 0o700)
        with open(f"{at}/invitation", "w") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(INVITED)
        port = free_port()
        logs = f"{folder}/hub-says"
        os.mkdir(logs, 0o700)
        hub = Program([HUB, at, str(port)], {"PATH": "/usr/bin:/bin"}, "ready", f"{logs}/said.txt")
        hub.folder, hub.logs, hub.url = at, logs, f"http://127.0.0.1:{port}"
        desk, phone = Device(folder, "desk"), Device(folder, "phone")
        try:
            whole_way(folder, desk, phone, hub)
        except (SystemExit, Exception):
            for d in (desk, phone):
                print(f"--- {d.name}: not there: {d.lacks}\n{d.shown}", file=sys.stderr)
                if d.daemon.p is not None:
                    print(f"--- {d.name}\n{d.mail('devices', ok=False)}{d.mail('signature', 'show', '1', ok=False)}", file=sys.stderr)
            raise
        finally:
            for p in (desk.daemon, phone.daemon, hub):
                if p.p is not None:
                    p.stop(signal.SIGKILL)
    print("all is well")


main()
