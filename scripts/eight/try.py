# Tries add.py and pc.py in Windows with the program as it is built, an open window, invented mail, a mail server on this machine and a stand-in for
# Bitwarden. For a machine that is thrown away: it starts the SSH server and lets a new key in. Every line that begins with RED is a mistake, and
# then it ends with 1.
#     python -I -X utf8 try.py ARCHIVE
import base64, json, os, pathlib, re, shutil, socketserver, subprocess, sys, tarfile, tempfile, threading, time

HERE = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
PROGRAM, STORE = HOME / "Programs" / "Blood Mail", HOME / "mail" / "mail.db"
MAIL = PROGRAM / "mail.exe"
TOP = pathlib.Path(tempfile.mkdtemp(prefix="eight-"))
SHOTS = pathlib.Path(os.environ.get("GITHUB_WORKSPACE", ".")) / "shots"
HIDDEN = 0x08000000
READS = {"CAPABILITY", "AUTHENTICATE", "LOGIN", "ENABLE", "LIST", "EXAMINE", "UNSELECT", "NOOP", "IDLE", "DONE", "LOGOUT", "UID FETCH", "UID SEARCH"}
red = 0


def ok(what, well, more=""):
    global red
    print(f"{'GREEN' if well else 'RED  '} {what}{'' if well else ': ' + str(more)[-1500:]}", flush=True)
    red += not well


def title(text): print(f"--- {text}", flush=True)


# ---- the mail server. It writes down every command, and knows none that changes anything

class Box:
    def __init__(self, password, count=3):
        self.password, self.said, self.cut, self.logins, self.active = password, [], 0, 0, 0
        self.mail = [f"From: Ann <ann@example.org>\r\nTo: me@example.com\r\nSubject: Letter {n}\r\nDate: Mon, 28 Dec 2026 10:{n % 60:02}:00 +0000\r\nMessage-ID: <{id(self)}.{n}@example.org>\r\n\r\nInvented {n}\r\n".encode() for n in range(1, count + 1)]



# The newest of all, with formatting, so the program places it with a process of its own.
PAINTED = b"""From: Bo <bo@example.org>\r\nTo: me@example.com\r\nSubject: Painted\r\nDate: Mon, 28 Dec 2026 15:00:00 +0000\r\nMessage-ID: <painted@example.org>\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<html><body><table><tr><td style="background:#eee;padding:20px"><h1>Invented</h1><p>Some <b>text</b> in <i>columns</i>.</p></td><td><p>More of it.</p></td></tr></table></body></html>\r\n"""
BOXES = {}


class Mail(socketserver.StreamRequestHandler):
    def say(self, text): self.wfile.write(text.encode() if isinstance(text, str) else text)

    def handle(self):
        box = None
        try:
            self.say("* OK [CAPABILITY IMAP4rev1 IDLE UIDPLUS SPECIAL-USE UNSELECT SASL-IR AUTH=PLAIN] ready\r\n")
            while line := self.rfile.readline():
                text = line.decode("utf-8", "replace").rstrip("\r\n")
                tag, _, rest = text.partition(" ")
                word = rest.split(" ")[0].upper()
                if word == "UID": word = " ".join(rest.split(" ")[:2]).upper()
                if box: box.said.append((word, re.sub(r"^\S+ ", "", text)))
                if word == "CAPABILITY": self.say("* CAPABILITY IMAP4rev1 IDLE UIDPLUS SPECIAL-USE UNSELECT SASL-IR AUTH=PLAIN\r\n")
                elif word == "AUTHENTICATE":
                    _, user, password = base64.b64decode(rest.split(" ")[2]).decode().split("\0")
                    b = BOXES.get(user)
                    if b: b.logins += 1
                    if b and b.cut < 0: return
                    if not b or b.password != password:
                        self.say(f"{tag} NO [AUTHENTICATIONFAILED] no\r\n")
                        continue
                    box = b
                elif word == "LIST":
                    self.say('* LIST (\\HasNoChildren) "/" INBOX\r\n* LIST (\\HasNoChildren \\Sent) "/" Sent\r\n* LIST (\\HasNoChildren \\Trash) "/" Trash\r\n* LIST (\\HasNoChildren \\Archive) "/" Archive\r\n')
                elif word in ("EXAMINE", "SELECT"):
                    self.open = box.mail if "INBOX" in rest.upper() else []
                    self.say(f"* {len(self.open)} EXISTS\r\n* 0 RECENT\r\n* FLAGS (\\Seen \\Flagged)\r\n* OK [UIDVALIDITY 7] ok\r\n* OK [UIDNEXT {len(self.open) + 1}] ok\r\n{tag} OK [READ-{'ONLY' if word == 'EXAMINE' else 'WRITE'}] ok\r\n")
                    continue
                elif word == "UID SEARCH":
                    self.say(f"* SEARCH{''.join(f' {n + 1}' for n in range(len(self.open)))}\r\n")
                elif word == "UID FETCH":
                    if "BODY" in rest and box.cut > 0:
                        box.cut -= 1
                        self.say("* 1 FETCH (UID 1 BODY[] {900}\r\nhalf of it")
                        return
                    for part in rest.split(" ")[2].split(","):
                        a, _, b = part.partition(":")
                        for n in range(int(a), min(int(b or a), len(self.open)) + 1):
                            raw = self.open[n - 1]
                            self.say(f"* {n} FETCH (UID {n}")
                            if "FLAGS" in rest: self.say(" FLAGS ()")
                            if "RFC822.SIZE" in rest: self.say(f" RFC822.SIZE {len(raw)}")
                            if "INTERNALDATE" in rest: self.say(f' INTERNALDATE "28-Dec-2026 {'15:00' if raw == PAINTED else f'10:{n % 60:02}'}:00 +0000"')
                            if "ENVELOPE" in rest: self.say(f' ENVELOPE (NIL NIL NIL NIL NIL NIL NIL NIL NIL "<{id(box)}.{n}@example.org>")')
                            if "BODY.PEEK[]" in rest: self.say(b" BODY[] {%d}\r\n" % len(raw) + raw)
                            self.say(")\r\n")
                elif word == "IDLE":
                    self.say("+ idling\r\n")
                    if not self.rfile.readline(): return
                elif word == "LOGOUT":
                    self.say(f"* BYE\r\n{tag} OK bye\r\n")
                    return
                elif word not in ("NOOP", "UNSELECT", "ENABLE"):
                    self.say(f"{tag} BAD no\r\n")
                    continue
                self.say(f"{tag} OK done\r\n")
        except OSError: pass


class Server(socketserver.ThreadingTCPServer): daemon_threads = True


server = Server(("127.0.0.1", 0), Mail)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"imap://127.0.0.1:{server.server_address[1]}"


# ---- the program

def mail(*words, give=None, most=90):
    r = subprocess.run([str(MAIL), "--store", str(STORE), *words], input=give, stdin=subprocess.DEVNULL if give is None else None, capture_output=True, timeout=most, creationflags=HIDDEN)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def status(): return json.loads(mail("status", "--json")[1])["status"]
def names(): return {h["user"] for h in status()}


def power(text, most=120):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", text], capture_output=True, stdin=subprocess.DEVNULL, timeout=most, creationflags=HIDDEN)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


LOOK = r"""
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing, System.Windows.Forms
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$c = New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ProcessIdProperty, PID)
$all = [Windows.Automation.AutomationElement]::RootElement.FindFirst('Children', $c)
if ($all) { $all.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | ForEach-Object { $r = $_.Current.BoundingRectangle; "$($r.X)|$($r.Y)|$($r.Width)|$($r.Height)|$($_.Current.Name)" } }
$b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
$i = New-Object Drawing.Bitmap $b.Width, $b.Height
[Drawing.Graphics]::FromImage($i).CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size)
$i.Save('SHOT')
"""


def seen(pid, name):
    """The parts of the window as a screen reader gets them, and a picture of the screen."""
    SHOTS.mkdir(exist_ok=True)
    code, out, err = power(LOOK.replace("PID)", f"{pid})").replace("SHOT", str(SHOTS / f"{name}.png")))
    if code: print("  could not look:", err[-300:])
    return [l.split("|", 4) for l in out.splitlines() if l.count("|") >= 4]


def click(part):
    x, y = int(float(part[0]) + float(part[2]) / 2), int(float(part[1]) + float(part[3]) / 2)
    import ctypes
    U = ctypes.WinDLL("user32")
    U.SetProcessDPIAware()
    U.SetCursorPos(x, y)
    time.sleep(0.2)
    U.mouse_event(2, 0, 0, 0, 0)
    U.mouse_event(4, 0, 0, 0, 0)


def placing():
    """How many processes of the program place messages, and how many it has in all."""
    out = power("Get-CimInstance Win32_Process -Filter \"Name='mail-app.exe'\" | ForEach-Object { $_.CommandLine -match '--place-messages' }")[1].split()
    return out.count("True"), len(out)


def paint(name):
    """Opens the message in HTML, as its owner does."""
    for _ in range(5):
        part = next((p for p in seen(window.pid, name) if "Painted" in p[4] and float(p[2]) > 0), None)
        if part: click(part)
        for _ in range(10):
            if placing()[0]: return True
            time.sleep(1)
    return False


def escape():
    import ctypes
    U = ctypes.WinDLL("user32")
    U.keybd_event(0x1B, 0, 0, 0)
    U.keybd_event(0x1B, 0, 2, 0)
    time.sleep(2)


title("the program is put in place and opened, with one account from before")
PROGRAM.mkdir(parents=True)
with tarfile.open(sys.argv[1]) as t: t.extractall(PROGRAM, filter="data")
BOXES["old@example.com"] = Box("old password 1", 5)
BOXES["old@example.com"].mail.append(PAINTED)
window = subprocess.Popen([str(PROGRAM / "mail-app.exe")], cwd=PROGRAM, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(15)
ok("the window runs", window.poll() is None)
# The three ways that a line can end.
for user, end in ("old@example.com", b"\r\n"), ("bare@example.com", b""), ("line@example.com", b"\n"):
    BOXES.setdefault(user, Box("old password 1"))
    code, out, err = mail("account", "add", user, URL, user, "--read-only", "--json", give=b"old password 1" + end)
    ok(f"an account is added while the window is open, and the line with the password ends with {end!r}", code == 0 and json.loads(out).get("account"), out + err)
code, out, err = mail("account", "add", "two@example.com", URL, "two@example.com", "--read-only", give=b"old password 1\nsomething\n")
ok("two lines are refused", code != 0 and "two@example.com" not in names(), out + err)
code, out, err = mail("account", "add", "send@example.com", URL, "send@example.com", "--read-only", "--send-url", "smtp://127.0.0.1:9", give=b"a\nb\n")
ok("an account that only reads can get no server for sending", code != 0 and "read-only" in err, err)
print("  the key for the passwords:", mail("key", "--json")[1].strip())

title("somebody signs in over SSH with a key")
subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(TOP / "key")], check=True)
admins = pathlib.Path(r"C:\ProgramData\ssh\administrators_authorized_keys")
code, out, err = power("if (-not (Get-Service sshd -ErrorAction SilentlyContinue)) { Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0 | Out-Null }; Start-Service sshd; (Get-Service sshd).Status", 900)
admins.write_text((TOP / "key.pub").read_text())
subprocess.run(["icacls", str(admins), "/inheritance:r", "/grant", "*S-1-5-32-544:F", "/grant", "*S-1-5-18:F"], check=True, capture_output=True)
SSH = ["ssh", "-i", str(TOP / "key"), "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-o", f"UserKnownHostsFile={TOP / 'hosts'}", f"{os.environ['USERNAME']}@127.0.0.1"]


def ssh(line, give=b""): return subprocess.run([*SSH, line], input=give, capture_output=True, timeout=120)


r = ssh("whoami")
ok("SSH with a key works", r.returncode == 0, out + err + r.stderr.decode("utf-8", "replace"))
r = ssh(f'"{MAIL}" status --json')
ok("the program that is open answers over SSH", r.returncode == 0 and b"old@example.com" in r.stdout, r.stderr)
r = ssh(f'"{MAIL}" key --json')
print("  the key as SSH sees it:", r.stdout.decode().strip(), r.stderr.decode().strip()[:200])
BOXES["direct@example.com"] = Box("direct password")
before = len(status())
r = ssh(f'"{MAIL}" account add direct@example.com {URL} direct@example.com --read-only --json', b"direct password\n")
print(f"  added directly over SSH with a closed key: code {r.returncode}, {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
ok("directly over SSH it is added whole or not at all", (len(status()) == before + 1) == (r.returncode == 0))
time.sleep(5)
ok("and the accounts from before still sign in", not any(h["problem"] for h in status()), [h["problem"] for h in status()])

title("add.py adds eight, as from another computer")
WORDS = ["plain-Password1", "with space 2", "q\"uo'te3", "per%PATH%cent4", "dol$lar`5", "amp&pipe|6", "back\\slash7", "caret^bang!8"]
EIGHT = [f"box{n}@example.com" for n in range(1, 9)]
for a, p in zip(EIGHT, WORDS): BOXES[a] = Box(p, 120 if a == EIGHT[1] else 3)
# The connection goes three times in the middle of a message.
BOXES[EIGHT[2]].cut = 3
items = [{"name": f"Mail: {a} (test)", "login": {"password": p}, "notes": "never seen"} for a, p in zip(EIGHT, WORDS)]
items += [dict(items[3]), {"name": f"Mail: {EIGHT[4]} (test) old", "login": {"password": "another"}}]
(TOP / "items.json").write_text(json.dumps(items), "utf-8")
(TOP / "bw.py").write_text(f"import json, sys\nif sys.argv[1] == 'status':\n    print(json.dumps(dict(status='unlocked')))\n    sys.exit()\nopen({str(TOP / 'asked')!r}, 'a').write('x')\ns = sys.argv[sys.argv.index('--search') + 1].lower()\nsys.stdout.write(json.dumps([i for i in json.load(open({str(TOP / 'items.json')!r})) if s in i['name'].lower()]))\nsys.stderr.write('a secret mistake')\n")
asked = lambda: len((TOP / "asked").read_text()) if (TOP / "asked").exists() else 0
BASE = {"ssh": SSH, "python": f'"{sys.executable}"', "bw": [sys.executable, str(TOP / "bw.py")], "pause": 2, "wait": 240, "windows": [["2026-01-01T00:00", "2027-12-31T00:00", "2028-01-01T00:00"]]}


def run(accounts, *words, **more):
    f = TOP / "list.json"
    f.write_text(json.dumps({**BASE, **more, "accounts": [{"address": a, "url": URL, "item": f"Mail: {a} (test)", "first": a == accounts[0]} for a in accounts]}), "utf-8")
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "add.py"), str(f), *words], capture_output=True, stdin=subprocess.DEVNULL, timeout=1500, creationflags=HIDDEN)
    out = r.stdout.decode("utf-8", "replace")
    print("  | " + out.strip().replace("\n", "\n  | "))
    ok("it writes no address, password or word from another program", not r.stderr and "@" not in out and not any(p in out for p in WORDS) and "secret" not in out, r.stderr[-300:])
    return r.returncode, out


before = len(status())
print("  the log of tasks is on:", subprocess.run(["wevtutil", "sl", "Microsoft-Windows-TaskScheduler/Operational", "/e:true"], capture_output=True).returncode == 0)
code, out = run(EIGHT)
ok("it only looks, and asks Bitwarden for nothing", code == 0 and asked() == 0 and len(status()) == before)

# Every line that a program is started with, while it goes on.
lines, stop = set(), threading.Event()
WATCH = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; while ($true) { Get-CimInstance Win32_Process | ForEach-Object { $_.CommandLine } }"
watcher = subprocess.Popen(["powershell", "-NoProfile", "-Command", WATCH], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=HIDDEN)
threading.Thread(target=lambda: [lines.add(l.decode("utf-8", "replace").strip()) for l in watcher.stdout], daemon=True).start()
# Which window has the focus, and which can be seen, 50 times a second.
import ctypes
from ctypes import wintypes as w
U = ctypes.WinDLL("user32")
U.GetForegroundWindow.restype = ctypes.c_void_p
U.IsWindowVisible.argtypes = U.SetForegroundWindow.argtypes = (ctypes.c_void_p,)
U.GetWindowThreadProcessId.argtypes = (ctypes.c_void_p, ctypes.POINTER(w.DWORD))
ONE = ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, w.LPARAM)


def visible():
    out = []
    U.EnumWindows(ONE(lambda h, x: out.append(h) or True if U.IsWindowVisible(h) else True), 0)
    return set(out)


def owner(h):
    pid = w.DWORD()
    U.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


for h in visible():
    if owner(h) == window.pid: U.SetForegroundWindow(h)
time.sleep(2)
focus, new, tests, first_focus, first_seen = set(), {}, 0, U.GetForegroundWindow(), visible()


def eyes():
    global tests
    while not stop.is_set():
        focus.add(U.GetForegroundWindow())
        for h in visible() - first_seen: new.setdefault(h, owner(h))
        tests += 1
        time.sleep(0.02)


print("  the window in front is that of the program:", owner(first_focus or 0) == window.pid)
looker = threading.Thread(target=eyes, daemon=True)
looker.start()
code, out = run(EIGHT, "add")
ok("without the first one it does not begin", code == 1 and asked() == 0 and len(status()) == before, out)
code, out = run(EIGHT, "first")
ok("only the first one is added, and it stops there", code == 0 and len(status()) == before + 1 and EIGHT[0] in names() and asked() == 1, out)
ok("no message in HTML has been open yet", placing() == (0, 1), placing())
opened = []


def midway():
    # When two of the seven are there.
    while len(names() & set(EIGHT)) < 3: time.sleep(0.5)
    at = len(names() & set(EIGHT))
    opened.extend((at, paint("painted-midway"), len(names() & set(EIGHT))))


other_one = threading.Thread(target=midway, daemon=True)
other_one.start()
code, out = run(EIGHT, "add")
other_one.join(120)
ok("a message in HTML was opened while they were added", len(opened) == 3 and opened[1] and opened[0] < 8, opened)
ok("the seven were added all the same", code == 0 and "oprettet nu: 7" in out, out)
ok("there is one window and one that places messages", placing() == (1, 2), placing())
escape()
code, out = run(EIGHT, "add")
ok("add.py saw all eight in the window", code == 0 and out.count("uden genstart ja") == 8, out)
stop.set()
looker.join()
watcher.kill()
ok(f"the same window had the focus all the time ({tests} looks)", focus == {first_focus} and tests > 500, (first_focus, focus, [owner(h or 0) for h in focus]))
ok("no other window was seen", not new, new)
now = {h["user"]: h for h in status()}
ok("eight more accounts", code == 0 and len(now) == before + 8 and set(EIGHT) <= set(now), sorted(now))
ok("each only reads, has no server for sending, and has its mail", all(h["read_only"] and not h["sends_at"] and not h["problem"] and h["messages"] == len(BOXES[a].mail) for a, h in now.items() if a in EIGHT), now)
ok("the same window is open", window.poll() is None)
ok("lines of programs were seen, also of ours", any("account add" in l for l in lines), len(lines))
ok("no password in any of them", not any(p in l for p in WORDS for l in lines))
found = []
for top in (HOME, pathlib.Path(os.environ["APPDATA"]), pathlib.Path(tempfile.gettempdir())):
    for f in top.rglob("*"):
        # That one is the stand-in for Bitwarden itself.
        if f.name == "items.json" or not f.is_file(): continue
        try: b = f.read_bytes()
        except OSError: continue
        if any(p.encode() in b or p.encode("utf-16-le") in b for p in WORDS[1:]): found.append(f.name)
ok("no password in a file", not found, found)
ok("nothing is left of the hidden task", not (HOME / "blood-mail-accounts").exists() and "blood-mail-accounts" not in power("Get-ScheduledTask | ForEach-Object TaskName")[1])

logs = power("Get-WinEvent -ListLog * -ErrorAction SilentlyContinue | Where-Object { $_.RecordCount -gt 0 -and $_.LastWriteTime -gt (Get-Date).AddMinutes(-60) } | ForEach-Object { Get-WinEvent -LogName $_.LogName -MaxEvents 3000 -ErrorAction SilentlyContinue | ForEach-Object { $_.ToXml() } }", 900)[1]
import html
logs = html.unescape(logs)
print(f"  {len(logs)} letters in the logs of Windows, {logs.count('blood-mail-accounts')} times our task")
ok("no password in the logs of Windows", len(logs) > 100000 and "blood-mail-accounts" in logs and not any(p in logs for p in WORDS))

title("the pipe, and what is left when it is cut off")
PC = (HERE / "pc.py").read_text("utf-8")
MARK = '        if not made or tool("schtasks.exe", "/Run", "/TN", name) is None:'
assert PC.count(MARK) == 1


def other(change, ask, secret=b"nobody gets this\n"):
    """pc.py with one change, in this session."""
    code = change(PC).encode()
    p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-c", "import sys;f=sys.stdin.buffer;exec(compile(f.read(int(f.readline())),'pc','exec'))"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdin.write(b"%d\n" % len(code) + code + json.dumps(ask).encode() + b"\n" + secret)
    p.stdin.close()
    return p


def pipes(): return [n for n in os.listdir("\\\\.\\pipe\\") if n.startswith("blood-mail-")]
def tasks(): return power("Get-ScheduledTask | ForEach-Object TaskName")[1].count("blood-mail-accounts")


ASK = {"what": "add", "address": "nobody@example.com", "url": URL, "room": 1}
had = len(status())
WORD = "Xy7-invented"
r = subprocess.run(["net", "user", "stranger", WORD, "/add"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=HIDDEN)
ok("there is another user", r.returncode == 0, r.stderr)


def stranger(path):
    """Opens it as the other user. Gives who that was, and what Windows says about it and about a file that everybody can read."""
    A, C = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    C.CreateFileW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE)
    C.CreateFileW.restype = w.HANDLE
    C.CloseHandle.argtypes = A.ImpersonateLoggedOnUser.argtypes = (w.HANDLE,)
    token, said = w.HANDLE(), []
    if not A.LogonUserW("stranger", ".", WORD, 3, 0, ctypes.byref(token)) or not A.ImpersonateLoggedOnUser(token): return ("no", ctypes.get_last_error(), 0)
    try:
        n, room = w.DWORD(256), ctypes.create_unicode_buffer(256)
        A.GetUserNameW(room, ctypes.byref(n))
        for f, rights in (path, 0xC0000000), (r"C:\Windows\win.ini", 0x80000000):
            ctypes.set_last_error(0)
            h = C.CreateFileW(f, rights, 3, None, 3, 0, None)
            if h == w.HANDLE(-1).value: said.append(ctypes.get_last_error())
            else:
                said.append(0)
                C.CloseHandle(h)
        return (room.value, *said)
    finally: A.RevertToSelf()


# The task is not started, so the pipe waits for somebody.
p = other(lambda t: t.replace(MARK, "        if not made:"), ASK)
end = time.monotonic() + 30
while not pipes() and time.monotonic() < end: time.sleep(0.2)
name = pipes()[0]
ok("its name is random", re.fullmatch(r"blood-mail-[0-9a-f]{32}", name), name)
as_stranger = stranger("\\\\.\\pipe\\" + name)
ok("another user cannot open it, and can open what is for all", as_stranger == ("stranger", 5, 0), as_stranger)
# The same user with another program: it is let in by Windows, gets nothing, and the pipe is used up.
got = None
try:
    with open("\\\\.\\pipe\\" + name, "r+b", buffering=0) as f:
        try: got = f.read(100)
        except OSError: got = b""
except OSError as e: got = b""
ok("a program that is not the helper gets nothing", not got, got)
out = p.communicate(timeout=120)[0]
ok("then it stops, and nothing is left", b'"stop"' in out and not pipes() and not tasks() and not (HOME / "blood-mail-accounts").exists() and len(status()) == had, out)
t0 = time.monotonic()
p = other(lambda t: t.replace(MARK, "        if not made:"), ASK)
out = p.communicate(timeout=120)[0]
ok(f"when nobody comes the pipe closes ({time.monotonic() - t0:.0f} s)", b"session does not answer" in out and 25 < time.monotonic() - t0 < 50 and not pipes() and not tasks(), out)
# Ended by force between making the task and starting it: nothing of ours can remove it any more, but Windows does.
p = other(lambda t: t.replace(MARK, "        os._exit(9)\n" + MARK).replace("LIFE = 360", "LIFE = 40"), ASK)
p.wait(60)
there_now = (p.returncode, tasks(), pipes())
ok("after it is ended by force the task is there", there_now == (9, 1, []), (there_now, p.stdout.read()))
end = time.monotonic() + 400
while tasks() and time.monotonic() < end: time.sleep(5)
ok(f"and Windows removes it by itself ({time.monotonic() - end + 400:.0f} s)", not tasks())
# Ended by force just after it was started: the helper removes the task and its files, and no account comes without a password.
p = other(lambda t: t.replace("        # Nobody can come to the pipe later", "        os._exit(9)\n        # Nobody can come to the pipe later"), ASK)
p.wait(60)
time.sleep(10)
print("  accounts before and after:", had, len(status()))
ok("ended by force after the start: no task, no pipe and no half account", not tasks() and not pipes() and len(status()) == had)
shutil.rmtree(HOME / "blood-mail-accounts", ignore_errors=True)

title("the window shows them without a restart")
parts = seen(window.pid, "accounts")
print(f"  {len(parts)} parts, such as:", [p[4][:70] for p in parts[:40]])
ok("each of the eight is in the window", all(any(a in p[4] for p in parts) for a in EIGHT))

title("a message is opened, and nothing is said to the server about it")
marks = {a: len(b.said) for a, b in BOXES.items()}
line = next((p for p in parts if p[4].startswith("Unread") and float(p[2]) > 0), None)
ok("there is an unread line to press", line is not None)
if line:
    click(line)
    time.sleep(8)
    after = seen(window.pid, "opened")
    ok("the window says that it stays unread", any("It stays unread" in p[4] for p in after), [p[4][:80] for p in after if "nread" in p[4]][:10])
m = json.loads(mail("search", "Letter", "--json")[1])
one = str(next(iter(re.findall(r'"message":(\d+)', json.dumps(m, separators=(",", ":"))))))
for words in ("read", one), ("mark", "read", one), ("archive", one), ("delete", one):
    code, out, err = mail(*words)
    ok(f"{words[0]}: {'works' if words[0] == 'read' else 'is refused'}", (code == 0) == (words[0] == "read") and (code == 0 or "read-only" in err), err)
time.sleep(5)
new = {w for a, b in BOXES.items() for w, _ in b.said[marks[a]:]}
print("  said to the servers since:", sorted(new))

title("again, with a wrong password, and with a connection that goes")
n = asked()
code, out = run(EIGHT, "add")
ok("those that are there are passed over, and no password is fetched", code == 0 and asked() == n and out.count("springes over") == 8 and "oprettet nu: 0" in out)
BOXES["wrong@example.com"], BOXES["next@example.com"], BOXES["gone@example.com"] = Box("right"), Box("right"), Box("right")
BOXES["gone@example.com"].cut = -1
(TOP / "items.json").write_text(json.dumps(items + [{"name": f"Mail: {a}@example.com (test)", "login": {"password": p}} for a, p in (("wrong", "not right"), ("next", "right"), ("gone", "right"), ("many", "a"), ("many", "b"))]), "utf-8")
BOXES["many@example.com"] = Box("a")
had = len(status())
for first, why in ("wrong", "tager ikke koden"), ("gone", "svarer ikke"), ("many", "entydigt"):
    code, out = run([f"{first}@example.com", "next@example.com"], "first")
    ok(f"{first}: it stops, no account is made, and the next one is not tried", code == 1 and why in out and len(status()) == had and BOXES["next@example.com"].logins == 0, out)
ok("a wrong password is tried once", BOXES["wrong@example.com"].logins == 1, BOXES["wrong@example.com"].logins)

title("an account is removed again")
said = len(BOXES[EIGHT[7]].said)
code, out, err = mail("account", "remove", str(now[EIGHT[7]]["account"]), "--json")
time.sleep(5)
ok("it is gone here, and the others are not", code == 0 and names() == set(now) - {EIGHT[7]} | (names() - set(now)) and EIGHT[7] not in names(), err)
print("  said to its server since:", [w for w, _ in BOXES[EIGHT[7]].said[said:]])

title("with a key that lies open, as after an old installation")
code, out, err = mail("key", "open")
ok("the key is opened", code == 0, err)
code, out = run([EIGHT[7]], "first")
ok("the same way works with that too", code == 0)

# ---- the watch
title("the watch adds the eight by itself, first with the program closed")
for a in EIGHT:
    for h in status():
        if h["user"] == a: mail("account", "remove", str(h["account"]))
ok("they are gone", not set(EIGHT) & names())
base = len(status())
HWND = next(h for h in visible() if owner(h) == window.pid)
U.PostMessageW.argtypes = (ctypes.c_void_p, w.UINT, w.WPARAM, w.LPARAM)
ok("the window was never closed until now", window.poll() is None)
r = json.loads(power(f"(Get-Process -Id {window.pid} | Select-Object WorkingSet64, PeakWorkingSet64 | ConvertTo-Json)")[1])
print(f"  memory of the window: {r['WorkingSet64'] / 1e6:.0f} MB, at most {r['PeakWorkingSet64'] / 1e6:.0f} MB")
U.PostMessageW(HWND, 0x10, 0, 0)
window.wait(60)
W = TOP / "watch"
(W / "log").mkdir(parents=True)
for a, b in ("add.py", "opret.py"), ("pc.py", "pc.py"), ("se.py", "se.py"), ("vagt.py", "vagt.py"): shutil.copy(HERE / a, W / b)
import datetime, zoneinfo
at = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Copenhagen")).replace(tzinfo=None, microsecond=0)
(W / "times.txt").write_text(f"{at.isoformat()} {(at + datetime.timedelta(minutes=28)).isoformat()} {(at + datetime.timedelta(minutes=29)).isoformat()}\n")
(W / "list.json").write_text(json.dumps({**BASE, "accounts": [{"address": a, "url": URL, "item": f"Mail: {a} (test)", "first": a == EIGHT[2]} for a in EIGHT]}), "utf-8")
(W / "watch.json").write_text(json.dumps({"liste": "list.json", "tider": "times.txt", "spaerret": [], "stop": "STOP", "laas": None, "enheder": [], "slut": (at + datetime.timedelta(minutes=28)).isoformat(), "pause": 3}), "utf-8")
(TOP / "items.json").write_text(json.dumps(items), "utf-8")
code = subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(W / "vagt.py"), str(W / "watch.json")], stdin=subprocess.DEVNULL, stdout=open(W / "out.txt", "wb"), stderr=subprocess.STDOUT, creationflags=HIDDEN)
told = lambda: (W / "out.txt").read_text("utf-8", "replace")


def until(word, most):
    end = time.monotonic() + most
    while word not in told() and time.monotonic() < end and code.poll() is None: time.sleep(1)
    return word in told()


ok("it waits while the program is closed", until("programmet er ikke åbent", 60), told())
time.sleep(15)
ok("and starts nothing itself", "mail.exe" not in power("Get-Process | ForEach-Object { $_.Name + '.exe' }")[1] and "mail-app.exe" not in power("Get-Process | ForEach-Object { $_.Name + '.exe' }")[1])
window = subprocess.Popen([str(PROGRAM / "mail-app.exe")], cwd=PROGRAM, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ok("then it waits for two minutes", until("ikke været åbent i to minutter", 60), told())
time.sleep(10)
part = next((p for p in seen(window.pid, "before-writing") if p[4].split(",")[0] in ("Write", "Write C") and float(p[2]) > 0), None)
ok("there is a button for writing", part is not None)
if part: click(part)
time.sleep(3)
ok("a message is open to be written", any(p[4] == "Subject" for p in seen(window.pid, "writing")))
# As if somebody goes to another program with the message open.
note = subprocess.Popen(["notepad.exe"])
time.sleep(3)
ok("it waits while a message is open", until("der skrives måske", 200) and not set(EIGHT) & names(), told())
note.terminate()
time.sleep(20)
ok("and goes on waiting", not set(EIGHT) & names())
for h in visible():
    if owner(h) == window.pid: U.SetForegroundWindow(h)
part = next((p for p in seen(window.pid, "still-writing") if p[4].split(",")[0] in ("Close", "Close Esc") and float(p[2]) > 0), None)
ok("there is a button that closes it", part is not None)
if part: click(part)
time.sleep(2)
ok("a message in HTML is open before the first account", paint("painted-before") and placing() == (1, 2) and "oprettet ja" not in told(), placing())
focus, new, tests, stop = set(), {}, 0, threading.Event()
time.sleep(2)
first_focus, first_seen = U.GetForegroundWindow(), visible()
looker = threading.Thread(target=eyes, daemon=True)
looker.start()
try: code.wait(900)
except subprocess.TimeoutExpired: code.kill()
stop.set()
looker.join()
print("  | " + told().strip().replace("\n", "\n  | "))
ok("the process that places messages was there all the time", placing() == (1, 2), placing())
ok("the watch ends well, with all eight", code.returncode == 0 and set(EIGHT) <= names() and len(status()) == base + 8 and "af de otte 8" in told().splitlines()[-1], told()[-600:])
order = [int(n) for n in re.findall(r"(\d): oprettet ja, som konto", told())]
ok("the first one came first, and each was added once", order == [3, 1, 2, 4, 5, 6, 7, 8], order)
ok("each only reads and has no server for sending", all(h["read_only"] and not h["sends_at"] for h in status()))
ok("it writes no address or password", "@" not in told() and not any(p in told() for p in WORDS))
ok(f"it took no focus and showed no window ({tests} looks)", focus == {first_focus} and not new, (first_focus, focus, new))
ok("the window is still open, and nothing is left", window.poll() is None and not tasks() and not pipes())

title("everything that was said to any server")
every = {w for b in BOXES.values() for w, _ in b.said}
print("  ", sorted(every))
ok("nothing but what reads", every <= READS, sorted(every - READS))
ok("no part of a message was fetched in a way that marks it", not any("BODY[" in t.upper() for b in BOXES.values() for w, t in b.said if w == "UID FETCH"))
r = json.loads(power(f"(Get-Process -Id {window.pid} | Select-Object WorkingSet64, PeakWorkingSet64 | ConvertTo-Json)")[1])
print(f"  memory of the window: {r['WorkingSet64'] / 1e6:.0f} MB, at most {r['PeakWorkingSet64'] / 1e6:.0f} MB")
ok("the window was never closed", window.poll() is None)
print(f"{red} red")
sys.exit(1 if red else 0)
