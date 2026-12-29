"""Sees that the version before can still send after an update was given up, and one by hand was refused because of too little room. On Linux with the real
programs, for rehearse-tight.sh: the machines with Windows have no network, and an account there has a server that does not exist.

send.py WORK COUNT DISK   WORK has what stores.sh made, and the programs in run/v013 and run/v016. COUNT is count.py. DISK is an empty folder on a
                          small disk of its own, which this fills
send.py servers           only tries the two servers of this file, with the clients of Python. It needs no program of ours

The servers are here, on 127.0.0.1, and all of their mail is invented. What is sent goes to nobody: it is kept in the memory of this script.
"""
import base64
import email
import imaplib
import json
import os
import re
import shutil
import smtplib
import socketserver
import subprocess
import sys
import threading
import time

NEW, WORD = "0.1.6", "only for this rehearsal"
wrong = 0


def check(ok, what, more=""):
    global wrong
    if ok:
        print(f"ok    {what}", flush=True)
    else:
        wrong += 1
        print(f"WRONG {what}\n      {str(more)[:900]}", flush=True)
    return ok


def need(ok, what, more=""):
    """What comes after this says nothing when it does not hold."""
    if not check(ok, what, more):
        done()


def done():
    print(f"{wrong} things were wrong" if wrong else "sending: all of it held", flush=True)
    sys.exit(1 if wrong else 0)


# ---- a server for reading, and one for sending

class Box:
    def __init__(self):
        self.lock = threading.Lock()
        self.folders = {n: [] for n in ("INBOX", "Drafts", "Sent", "Archive", "Trash")}
        self.next = 1
        self.sent, self.odd = [], []

    def add(self, folder, raw, flags=()):
        with self.lock:
            self.folders[folder].append({"uid": self.next, "raw": raw, "flags": set(flags)})
            self.next += 1
            return self.next - 1


class Lines(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(text if isinstance(text, bytes) else text.encode() + b"\r\n")
        self.wfile.flush()

    def odd(self, line):
        self.server.box.odd.append(f"{type(self).__name__}: {line[:80]!r}")


def quoted(text):
    """The first word of what is left of a command, with or without quotes."""
    m = re.match(r'\s*"((?:[^"\\]|\\.)*)"|\s*(\S+)', text)
    return re.sub(r"\\(.)", r"\1", m[1]) if m and m[1] is not None else (m[2] if m else "")


def chosen(rows, spec):
    last, out = max([r["uid"] for r in rows] or [0]), []
    for piece in spec.split(","):
        a, _, z = piece.partition(":")
        a, z = (last if x == "*" else int(x) for x in (a, z or a))
        out += [r for r in rows if min(a, z) <= r["uid"] <= max(a, z) and r not in out]
    return out


class Imap(Lines):
    ABLE = "CAPABILITY IMAP4rev1 AUTH=PLAIN SASL-IR UIDPLUS MOVE UNSELECT SPECIAL-USE"
    USE = {"Drafts": "\\Drafts", "Sent": "\\Sent", "Archive": "\\Archive", "Trash": "\\Trash"}

    def handle(self):
        box, known, self.folder = self.server.box, False, None
        self.say(f"* OK [{self.ABLE}] ready")
        while line := self.rfile.readline(1 << 20):
            line = line.decode("utf-8", "replace").rstrip("\r\n")
            tag, _, rest = line.partition(" ")
            name, _, rest = rest.partition(" ")
            name = name.upper()
            if name == "UID":
                more, _, rest = rest.partition(" ")
                name = f"UID {more.upper()}"
            if name == "CAPABILITY":
                self.say(f"* {self.ABLE}")
                self.say(f"{tag} OK done")
            elif name == "LOGOUT":
                self.say("* BYE bye")
                self.say(f"{tag} OK done")
                return
            elif name == "LOGIN" or name == "AUTHENTICATE":
                known = WORD in rest if name == "LOGIN" else WORD.encode() in base64.b64decode(rest.split(" ")[-1])
                self.say(f"{tag} OK [{self.ABLE}] welcome" if known else f"{tag} NO [AUTHENTICATIONFAILED] no")
            elif not known:
                self.say(f"{tag} BAD who are you")
            elif name == "NOOP":
                self.say(f"{tag} OK done")
            elif name == "LIST":
                for f in box.folders:
                    self.say(f'* LIST ({self.USE.get(f, "")}) "/" "{f}"')
                self.say(f"{tag} OK done")
            elif name in ("SELECT", "EXAMINE"):
                self.open(tag, quoted(rest), name == "SELECT")
            elif name == "UNSELECT":
                self.folder = None
                self.say(f"{tag} OK done")
            elif name == "APPEND":
                size = int(re.search(r"\{(\d+)\+?\}$", rest)[1])
                self.say("+ go on")
                raw = self.rfile.read(size)
                self.rfile.readline()
                uid = box.add(quoted(rest), raw, re.findall(r"\\\w+", rest.split("(")[1].split(")")[0]) if "(" in rest else ())
                self.say(f"{tag} OK [APPENDUID {700 + list(box.folders).index(quoted(rest))} {uid}] done")
            elif self.folder is None:
                self.odd(line)
                self.say(f"{tag} BAD no folder is open")
            elif name == "UID SEARCH":
                rows = box.folders[self.folder]
                if m := re.search(r"HEADER Message-ID (.*)$", rest, re.I):
                    rows = [r for r in rows if quoted(m[1]).strip("<>") in r["raw"].decode("utf-8", "replace")]
                elif m := re.search(r"UID (\S+)", rest):
                    rows = chosen(rows, m[1])
                self.say("* SEARCH" + "".join(f" {r['uid']}" for r in rows))
                self.say(f"{tag} OK done")
            elif name == "UID FETCH":
                self.fetch(rest)
                self.say(f"{tag} OK done")
            else:
                # Nothing in this trial changes a message, so nothing else has to come.
                self.odd(line)
                self.say(f"{tag} BAD what")

    def open(self, tag, name, write):
        name = "INBOX" if name.upper() == "INBOX" else name
        if name not in self.server.box.folders:
            self.say(f"{tag} NO [NONEXISTENT] no such folder")
            return
        self.folder = name
        rows = self.server.box.folders[name]
        for line in (f"{len(rows)} EXISTS", "0 RECENT", "FLAGS (\\Seen \\Flagged \\Deleted)", "OK [PERMANENTFLAGS (\\Seen \\Flagged \\Deleted \\*)] kept",
                     f"OK [UIDVALIDITY {700 + list(self.server.box.folders).index(name)}] ok", f"OK [UIDNEXT {self.server.box.next}] ok"):
            self.say(f"* {line}")
        self.say(f"{tag} OK [{'READ-WRITE' if write else 'READ-ONLY'}] open")

    def fetch(self, rest):
        rows = self.server.box.folders[self.folder]
        for r in chosen(rows, rest.split(" ")[0]):
            raw, out = r["raw"], [f"UID {r['uid']}".encode()]
            if "FLAGS" in rest:
                out.append(f"FLAGS ({' '.join(sorted(r['flags']))})".encode())
            if "RFC822.SIZE" in rest:
                out.append(f"RFC822.SIZE {len(raw)}".encode())
            if "INTERNALDATE" in rest:
                out.append(b'INTERNALDATE "01-Dec-2026 10:00:00 +0100"')
            if "ENVELOPE" in rest:
                own = str(email.message_from_bytes(raw).get("Message-ID", "")).strip()
                out.append(f"ENVELOPE (NIL NIL NIL NIL NIL NIL NIL NIL NIL {json.dumps(own) if own else 'NIL'})".encode())
            if "BODY.PEEK[HEADER]" in rest:
                head = raw[:raw.index(b"\r\n\r\n") + 4]
                out.append(b"BODY[HEADER] {%d}\r\n" % len(head) + head)
            if m := re.search(r"BODY\.PEEK\[\](?:<(\d+)\.(\d+)>)?", rest):
                a = int(m[1] or 0)
                part = raw[a:a + int(m[2])] if m[2] else raw
                out.append((f"BODY[]<{a}>" if m[2] else "BODY[]").encode() + b" {%d}\r\n" % len(part) + part)
            self.say(b"* %d FETCH (" % (rows.index(r) + 1) + b" ".join(out) + b")\r\n")


class Smtp(Lines):
    def handle(self):
        box, known, sender, to = self.server.box, False, None, []
        self.say("220 mail.example.test ready")
        while line := self.rfile.readline(1 << 16):
            line = line.decode("utf-8", "replace").rstrip("\r\n")
            name = line.upper()
            if name.startswith("EHLO"):
                self.say("250-mail.example.test\r\n250-SIZE 20000000\r\n250-8BITMIME\r\n250 AUTH PLAIN")
            elif name.startswith("AUTH PLAIN"):
                known = WORD.encode() in base64.b64decode(line.split(" ")[-1])
                self.say("235 welcome" if known else "535 5.7.8 no")
            elif name == "QUIT":
                self.say("221 bye")
                return
            elif name in ("RSET", "NOOP"):
                sender, to = None, []
                self.say("250 done")
            elif known and name.startswith("MAIL FROM:"):
                sender, to = re.search(r"<(.*?)>", line)[1], []
                self.say("250 done")
            elif known and sender is not None and name.startswith("RCPT TO:"):
                to.append(re.search(r"<(.*?)>", line)[1])
                self.say("250 done")
            elif known and to and name == "DATA":
                self.say("354 go on")
                data = b""
                while (x := self.rfile.readline()) not in (b".\r\n", b""):
                    data += x[1:] if x.startswith(b".") else x
                if not x:
                    return
                with box.lock:
                    box.sent.append((sender, to, data))
                self.say("250 2.0.0 taken")
                sender, to = None, []
            else:
                self.odd(line)
                self.say("503 not now")


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, how, box):
        super().__init__(("127.0.0.1", 0), how)
        self.box, self.port = box, self.server_address[1]
        threading.Thread(target=self.serve_forever, daemon=True).start()


def letter(subject, attached=""):
    head = f"From: Ann <ann@example.org>\r\nTo: me@example.test\r\nSubject: {subject}\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <{subject}@example.org>\r\nMIME-Version: 1.0\r\n"
    if not attached:
        return f"{head}\r\nHello from {subject}.\r\n".encode()
    return (f'{head}Content-Type: multipart/mixed; boundary="cut"\r\n\r\n--cut\r\nContent-Type: text/plain\r\n\r\nHello from {subject}.\r\n--cut\r\nContent-Type: application/octet-stream\r\n'
            f'Content-Disposition: attachment; filename="{attached}"\r\nContent-Transfer-Encoding: base64\r\n\r\n{base64.b64encode(b"attached " * 5).decode()}\r\n--cut--\r\n').encode()


def full_box():
    box = Box()
    box.add("INBOX", letter("fromserver"), ["\\Seen"])
    box.add("INBOX", letter("withfile", "paper.bin"))
    box.add("INBOX", letter("marked"), ["\\Flagged"])
    return box, Server(Imap, box), Server(Smtp, box)


def servers():
    """The servers do what they say, seen with clients that are not ours. Also that a wrong word is not let in."""
    box, reads, sends = full_box()
    c = imaplib.IMAP4("127.0.0.1", reads.port)
    try:
        c.login("me", "another")
        check(False, "the server for reading refuses a wrong password")
    except imaplib.IMAP4.error:
        check(True, "the server for reading refuses a wrong password")
    c.login("me", WORD)
    check(len(c.list()[1]) == 5, "five folders")
    check(c.select("INBOX")[1] == [b"3"], "three messages")
    check(c.uid("SEARCH", "ALL")[1] == [b"1 2 3"], "their numbers")
    got = c.uid("FETCH", "1:3", "(UID FLAGS RFC822.SIZE BODY.PEEK[])")[1]
    said = [x for x in got if isinstance(x, tuple)]
    check([x[1] for x in said] == [letter("fromserver"), letter("withfile", "paper.bin"), letter("marked")] and b"\\Flagged" in said[-1][0], "each byte of them, and the flag", got)
    check(c.uid("FETCH", "1", "(UID BODY.PEEK[]<5.7>)")[1][0][1] == letter("fromserver")[5:12], "a piece of one")
    check(c.uid("SEARCH", "HEADER", "Message-ID", '"<marked@example.org>"')[1] == [b"3"], "one is found by its Message-ID")
    check(c.append("Sent", "\\Seen", None, letter("copy"))[0] == "OK" and box.folders["Sent"][0]["raw"] == letter("copy"), "a copy is put into Sent")
    c.logout()
    s = smtplib.SMTP("127.0.0.1", sends.port)
    s.ehlo()
    try:
        s.login("me", "another")
        check(False, "the server for sending refuses a wrong password")
    except smtplib.SMTPAuthenticationError:
        check(True, "the server for sending refuses a wrong password")
    s.login("me", WORD)
    s.sendmail("me@example.test", ["bo@example.test"], "Subject: x\r\n\r\n.one\r\ntwo\r\n")
    s.quit()
    check(box.sent == [("me@example.test", ["bo@example.test"], b"Subject: x\r\n\r\n.one\r\ntwo\r\n")], "and takes one message as it is", box.sent)
    check(not box.odd, "nothing odd was said", box.odd)
    done()


if sys.argv[1:] == ["servers"]:
    servers()

# ---- the trial

work, counter, disk = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
sys.path.insert(0, os.path.dirname(counter))
sys.dont_write_bytecode = True
import content  # noqa: E402

root, data, hand = os.path.join(work, "sends", "program"), os.path.join(disk, "data"), os.path.join(work, "sends", "hand")
db, state, fill = os.path.join(data, "mail.db"), os.path.join(root, "versions", "state"), os.path.join(disk, "fill")
# How often each command was given to the store that is compared. Each of them ends well, and these lines are new in its log and no others.
calls = {}


def sum_of(path):
    return subprocess.run(["sha256sum", path], capture_output=True, text=True, check=True).stdout[:64]


def size(path):
    return os.path.getsize(path) if os.path.exists(path) else 0


def free():
    s = os.statvfs(disk)
    return s.f_bavail * s.f_frsize


def mail(*args, given=None, by=root):
    if args[0] in content.COMMANDS:
        calls[args[0]] = calls.get(args[0], 0) + 1
    r = subprocess.run([os.path.join(by, "mail"), "--store", db, *args], input=given, capture_output=True, text=True, errors="replace", timeout=600)
    return r.returncode, r.stdout, r.stderr


def answer(*args):
    code, out, error = mail(*args, "--json")
    line = [x for x in out.splitlines() if x.startswith("{")]
    need(code == 0 and len(line) == 1, f"0.1.3 answers: {args[0]}", f"{code} {out} {error}")
    return json.loads(line[0])


def tale():
    return f"{open(state).read() if os.path.exists(state) else 'no state'!r} {[(n, size(os.path.join(data, n))) for n in sorted(os.listdir(data))]}"


def snapshot(name):
    """What is in a copy of the store with its log, so that nothing here ever opens the one that is on trial."""
    to = os.path.join(work, "sends", name)
    os.mkdir(to)
    for e in "", "-wal":
        if os.path.exists(db + e):
            shutil.copyfile(db + e, os.path.join(to, "mail.db" + e))
    subprocess.run([sys.executable, "-I", counter, "know", os.path.join(to, "mail.db"), os.path.join(to, "all.json")], check=True)
    with open(os.path.join(to, "all.json")) as f:
        return json.load(f)


def subjects_of(kind, *args):
    return sorted(x["from_message"]["subject"] for x in answer(*args)[kind])


box, reads, sends = full_box()
for folder in data, os.path.dirname(root):
    os.makedirs(folder)
shutil.copytree(os.path.join(work, "run", "v013"), root)
shutil.copytree(os.path.join(work, "run", "v016"), hand)
shutil.copyfile(os.path.join(work, "files", "v013-kill.db"), db)

# An account that can send, beside the mail that is there already, and a draft with something attached.
code, out, error = mail("account", "add", "here", f"imap://127.0.0.1:{reads.port}", "me", "--address", "me@example.test", "--send-url", f"smtp://127.0.0.1:{sends.port}", given=f"{WORD}\n{WORD}\n")
need(code == 0, "an account with a server on this computer is added", f"{out} {error} {box.odd}")
own_drafts = answer("write", "--account", "2", "--to", "bo@example.test", "--subject", "stays", "--body", "Not sent")
paper = os.path.join(work, "sends", "paper.txt")
with open(paper, "w") as f:
    f.write("attached to a draft\n")
code, out, error = mail("attach", str(own_drafts["draft"]), paper)
need(code == 0, "a draft with something attached is there", f"{out} {error}")
code, out, error = mail("sync", "--account", "2")
need(code == 0, "the mail of the account is fetched", f"{out} {error} {box.odd}")
subjects = subjects_of("threads", "list")
need(all(subjects.count(s) == 1 for s in ("first", "second", "killed4", "fromserver", "withfile", "marked")), "the mail of both accounts is there", subjects)
subprocess.run([sys.executable, os.path.join(os.path.dirname(counter), "queued.py"), "close", db], check=True)
need(size(db + "-wal") == 0, "the store is closed")
before, was = snapshot("before"), sum_of(db)
calls.clear()

# Both starts of the new version fail after the swap, and what it leaves is not touched.
to = os.path.join(root, "versions", NEW)
os.makedirs(os.path.dirname(to), 0o700, exist_ok=True)
shutil.copytree(hand, to)
for folder in os.path.dirname(to), to:
    os.chmod(folder, 0o700)
with open(state, "w") as f:
    f.write(f"mail versions 1\nnow {NEW}\nbefore 17 \ntrial 0 mail\nend\n")
os.makedirs(db + ".kept.from/x")
told = []
for _ in range(4):
    told.append(mail("update", "try"))
    if not re.search(r"(?m)^(trial|restore) ", open(state).read()):
        break
own = f"{db}.original-{was[:16]}"
need(f"bad {NEW}" in open(state).read() and sum_of(db) == was and size(db + "-wal") == 0, "both starts of the update failed, and the store is what it was, byte for byte", f"{told} {tale()}")
need(os.path.exists(own) and sum_of(own) == was and not os.path.exists(db + ".original.sum"), "the program left a whole copy, and has not noted it", tale())
shutil.rmtree(db + ".kept.from")

# Room for one copy, and not for two.
one, two = (n * size(db) + size(db) // 5 + 67108864 for n in (1, 2))
with open(fill, "wb") as f:
    os.posix_fallocate(f.fileno(), 0, free() - (one + size(db) // 2))
print(f"      {free()} bytes are free. With the copy that is there the new version needs {one}, and without it {two}", flush=True)
need(one <= free() < two, "the room is what this trial needs", free())
code, out, error = mail("list", by=hand)
calls.clear()
since = int(time.time())
mb = re.search(r"It needs (\d+) MB\. Nothing was changed", out + error)
need(code != 0 and mb and sum_of(db) == was and size(db + "-wal") == 0, "by hand it is refused with an answer that says so, and the store is what it was, byte for byte", f"{code} {out} {error} {tale()}")
check(int(mb[1]) == two // 1000000 + 1, f"KNOWN P3 it asked for {mb[1]} MB, and {one // 1000000 + 1} MB are enough with the copy that is there")
check(os.path.exists(own) and sum_of(own) == was, "the copy is still there", tale())

# The version before reads, searches, writes and sends in this state, and the disk is as full as before.
check(subjects_of("threads", "list") == subjects, "0.1.3 has the same mail")
found = subjects_of("messages", "search", "killed4")
check(found == ["killed4"], "and finds one by its words", found)
draft = str(answer("write", "--account", "2", "--to", "bo@example.test", "--subject", "afterwards", "--body", "Sent when the disk was full")["draft"])
wrote = snapshot("wrote")
faults = content.compare(before["content"], wrote["content"], f"same +draft:afterwards calls:{','.join(f'{k}={n}' for k, n in calls.items())} since:{since}-{int(time.time())}", account=2)
check(not faults, "nothing else in the store is another, field by field", faults)
code, out, error = mail("send", draft)
need(code == 0, "0.1.3 takes the draft for sending", f"{out} {error}")
check(not box.sent, "and does not send it at once", box.sent)
for _ in range(6):
    time.sleep(4)
    code, out, error = mail("sync", "--account", "2")
    if box.sent and box.folders["Sent"]:
        break
need(len(box.sent) == 1, "0.1.3 sends it, one time", f"{code} {out} {error} {box.sent} {box.odd}")
sender, receivers, raw = box.sent[0]
m = email.message_from_bytes(raw)
check(sender == "me@example.test" and receivers == ["bo@example.test"] and m["Subject"] == "afterwards" and "Sent when the disk was full" in raw.decode(), "to the invented receiver, with its subject and its text", box.sent)
copies = [x["raw"] for x in box.folders["Sent"]]
check(len(copies) == 1 and copies[0].split(b"\r\n\r\n", 1)[1].strip() == raw.split(b"\r\n\r\n", 1)[1].strip(), "and its copy is in Sent", copies)
mail("sync", "--account", "2")
check(len(box.sent) == 1, "and it is not sent once more", len(box.sent))
check(not box.odd, "the servers were asked for nothing that they do not know", box.odd)

# What was there is as it was. Only what a sync writes about its own work, and what belongs to the draft that was sent, may be another.
sent = snapshot("sent")
SYNC = {"servers", "folders", "tallies", "outlets", "looks", "wanted", "held", "people", "undos", "draft_count"}
for table, rows in wrote["content"]["rows"].items():
    if table in SYNC or content.SEARCH.fullmatch(table):
        continue
    named, after = content.named_rows(wrote["content"], table), sent["content"]["rows"].get(table, {})
    mine = {k for k in rows if (table == "drafts" and k == draft) or (table == "draft_undos" and named[k]["draft"] == draft)}
    other = [k for k, r in rows.items() if after.get(k) != r and k not in mine]
    if other:
        check(False, f"{table} is as it was before the draft was sent", f"{len(other)} rows of {len(rows)} are others or gone")
check(sent["drafts"] == before["drafts"] and sent["posts"] == before["posts"], "the other drafts and what waits are as they were", f"{sent['drafts']} {sent['posts']}")
had, have = [m for m, _ in before["mail"]], [m for m, _ in sent["mail"]]
more = [m for m in have if m not in had]
check(all(have.count(m) == had.count(m) for m in had) and len(more) == 1 and more[0].startswith("afterwards "), "all messages are there with each byte, and one more: the copy of what was sent", have)
check(os.path.exists(own) and sum_of(own) == was, "and the copy that the program left is still there", tale())
if not wrong:
    os.remove(fill)
done()
