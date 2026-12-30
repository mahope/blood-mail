#!/usr/bin/env python3
"""Uses the window and the command line on Windows at the same time, as two real programs, and drags a file out of the window with the mouse.

Usage: python scripts/windows-try.py FOLDER OUT [door|both|drag]. FOLDER has mail.exe and mail-app.exe, and OUT gets pictures and what was measured. It needs a desktop
that nobody uses, because it moves the mouse. All mail in it is invented, and the store and the keys are in a folder of their own.
"""
import ctypes
import hashlib
import hmac
import json
import os
import pathlib
import random
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes as w
from email.message import EmailMessage

FOLDER, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
PART = sys.argv[3] if len(sys.argv) > 3 else ""
APP, MAIL = FOLDER / "mail-app.exe", FOLDER / "mail.exe"
OUT.mkdir(parents=True, exist_ok=True)
POWERSHELL = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
U = ctypes.WinDLL("user32", use_last_error=True)
U.GetForegroundWindow.restype = U.WindowFromPoint.restype = U.GetAncestor.restype = w.HWND
U.WindowFromPoint.argtypes = (w.POINT,)
U.GetAncestor.argtypes = (w.HWND, w.UINT)
U.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
CALL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
wrong = []


def say(name, ok, more=""):
    print(f"{'ok   ' if ok else 'WRONG'} {name}{': ' + str(more) if more != '' else ''}", flush=True)
    if not ok:
        wrong.append(name)
    return ok


def until(ready, most=30.0, rest=0.1):
    end = time.monotonic() + most
    while time.monotonic() < end:
        got = ready()
        if got:
            return got
        time.sleep(rest)
    return ready()


def picture(name):
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(OUT / f"{name}.png")
    except Exception as e:
        print("no picture", name, type(e).__name__)


class Eyes:
    """What can be read in a window, through UI Automation, as a screen reader does it. One helper answers all questions, because starting it takes seconds."""

    def __init__(self):
        script = r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
[Console]::OutputEncoding=[Text.Encoding]::UTF8
[Console]::Out.WriteLine('ready')
while($null -ne ($line=[Console]::In.ReadLine())) {
  $all=@()
  try {
    $root=[Windows.Automation.AutomationElement]::FromHandle([IntPtr][int64]$line)
    foreach($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)) {
      $r=$e.Current.BoundingRectangle
      if(-not $r.IsEmpty) { $all+=[pscustomobject]@{ name=$e.Current.Name; x=$r.X; y=$r.Y; w=$r.Width; h=$r.Height } }
    }
  } catch { }
  [Console]::Out.WriteLine((ConvertTo-Json -Compress -InputObject @($all)))
}
"""
        path = pathlib.Path(tempfile.mkdtemp()) / "eyes.ps1"
        path.write_text(script, encoding="utf-8-sig")
        self.p = subprocess.Popen([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        assert self.p.stdout.readline().strip().endswith("ready")

    def look(self, window):
        self.p.stdin.write(f"{window}\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def end(self):
        self.p.stdin.close()
        self.p.wait(20)


class Home:
    def __init__(self):
        self.folder = pathlib.Path(tempfile.mkdtemp(prefix="windows-try-"))
        self.store = self.folder / "mail.db"
        self.env = dict(os.environ, MAIL_LOOK="light")
        # The key for the passwords is not in the folder of the store.
        for name in ("APPDATA", "LOCALAPPDATA"):
            (self.folder / name).mkdir()
            self.env[name] = str(self.folder / name)
        for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "MAIL_PLAY"):
            self.env.pop(name, None)
        self.env["XDG_CONFIG_HOME"] = str(self.folder / "config")
        self.n = 0
        self.lock = threading.Lock()

    def mail(self, *args):
        r = subprocess.run([str(MAIL), "--store", str(self.store), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, stdin=subprocess.DEVNULL, env=self.env)
        return r.returncode, r.stdout, r.stderr

    def must(self, *args):
        code, out, err = self.mail(*args)
        if code != 0:
            raise RuntimeError(f"{args}: {code} {out} {err}")
        return out

    def letter(self, subject, file=None):
        with self.lock:
            self.n += 1
            n = self.n
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = "Bo Lindahl <bo@example.org>", "Me <me@example.com>", subject
        m["Date"] = time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime(time.time() - 7200 + n))
        m["Message-ID"] = f"<try-{n}@example.org>"
        m.set_content(f"This is about {subject}.\n")
        if file:
            m.add_attachment(file[1], maintype="application", subtype="octet-stream", filename=file[0])
        path = self.folder / f"{n}.eml"
        path.write_bytes(bytes(m))
        return path

    def bring(self, subject, file=None):
        return self.mail("import", self.letter(subject, file), "--account", "Home", "--address", "me@example.com", "--unread")

    def inbox(self):
        """The subjects in the inbox, with the number of the newest message of each."""
        out = json.loads(self.must("list", "--json", "--limit", "200"))
        rows = next(v for v in out.values() if isinstance(v, list))
        found = {}
        def walk(x):
            if isinstance(x, dict):
                s = x.get("subject") or (x.get("from_message") or {}).get("subject") if isinstance(x.get("from_message", {}), dict) else None
                n = x.get("message") or x.get("id") or x.get("newest")
                if s and isinstance(n, int):
                    found.setdefault(s, n)
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(rows)
        return found

    def port(self):
        port, key = (self.folder / "mail.db.run" / "port").read_text().split()
        return int(port), bytes.fromhex(key)

    def start(self):
        p = subprocess.Popen([str(APP), str(self.store)], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(OUT / "app-said.txt", "ab"))
        window = until(lambda: windows(p.pid), 60)
        if not window:
            picture("no-window")
            raise RuntimeError(f"no window came, {p.poll()}")
        return p, window[0]

    def whole(self):
        c = sqlite3.connect(f"file:{self.store.as_posix()}?mode=ro", uri=True)
        try:
            return c.execute("PRAGMA integrity_check").fetchone()[0], c.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            c.close()

    def end(self):
        subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
        subprocess.run(["taskkill", "/F", "/IM", "mail.exe"], capture_output=True)
        time.sleep(1)
        shutil.rmtree(self.folder, ignore_errors=True)


def windows(pid):
    seen = []
    def one(h, _):
        owner = w.DWORD()
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(owner))
        if owner.value == pid and U.IsWindowVisible(w.HWND(h)) and U.GetWindowTextLengthW(w.HWND(h)) > 0:
            seen.append(h)
        return True
    U.EnumWindows(CALL(one), 0)
    return seen


def who_listens(port):
    """The process that has a port of this computer, as the system says it."""
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        x = line.split()
        if len(x) >= 5 and x[1] == f"127.0.0.1:{port}" and x[3].startswith("LISTEN"):
            return int(x[4])
    return 0


# ---- the mouse and the keys

class Mouse(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class Key(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class Either(ctypes.Union):
    _fields_ = [("mouse", Mouse), ("key", Key)]


class Input(ctypes.Structure):
    _fields_ = [("kind", w.DWORD), ("it", Either)]


def send(one):
    ctypes.set_last_error(0)
    n = U.SendInput(1, ctypes.byref(one), ctypes.sizeof(Input))
    if n != 1:
        raise RuntimeError(f"SendInput was refused: {ctypes.get_last_error()}")


def move(x, y):
    wide, high = U.GetSystemMetrics(0), U.GetSystemMetrics(1)
    send(Input(0, Either(mouse=Mouse(int(x * 65536 / wide) + 1, int(y * 65536 / high) + 1, 0, 0x8001, 0, 0))))


def button(down):
    send(Input(0, Either(mouse=Mouse(0, 0, 0, 0x0002 if down else 0x0004, 0, 0))))


def key(vk):
    for flags in (0, 2):
        send(Input(1, Either(key=Key(vk, 0, flags, 0, 0))))
        time.sleep(0.05)


def glide(a, b, steps=40, rest=0.02):
    for n in range(1, steps + 1):
        move(a[0] + (b[0] - a[0]) * n / steps, a[1] + (b[1] - a[1]) * n / steps)
        time.sleep(rest)


def click(at):
    move(*at)
    time.sleep(0.2)
    button(True)
    time.sleep(0.08)
    button(False)
    time.sleep(0.4)


def to_front(h):
    # Windows lets a program come to the front only after a key.
    key(0x12)
    U.SetForegroundWindow(w.HWND(h))
    return until(lambda: U.GetForegroundWindow() == h, 5)


def middle(e):
    return (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)


def named(eyes, window, *parts):
    """The smallest thing in the window whose name has all of these words."""
    all = [e for e in eyes.look(window) if all_in(e["name"], parts) and e["w"] > 4 and e["h"] > 4]
    return min(all, key=lambda e: e["w"] * e["h"]) if all else None


def all_in(name, parts):
    return bool(name) and all(p in name for p in parts)


# ---- who gets in

def taken(s, n):
    got = b""
    try:
        while len(got) < n:
            x = s.recv(n - len(got))
            if not x:
                break
            got += x
    except (ConnectionError, TimeoutError, socket.timeout):
        pass
    return got


def knock(port, key_, last=None):
    """Does what a client does, with this key. Gives what came back after the proof."""
    with socket.create_connection(("127.0.0.1", port), 10) as s:
        s.settimeout(15)
        mine = os.urandom(32)
        s.sendall(b"\0daemon\1" + mine)
        back = taken(s, 64)
        theirs = back[:32]
        text = lambda who: f"loopback 1 {who} {port} ".encode() + mine + theirs
        true = hmac.compare_digest(back[32:], hmac.new(key_, text("daemon"), hashlib.sha256).digest())
        try:
            s.sendall(last if last is not None else hmac.new(key_, text("client"), hashlib.sha256).digest())
            s.sendall(b'{"protocol":6}\n')
        except ConnectionError:
            pass
        return true, taken(s, 15)


def plain(port, what):
    with socket.create_connection(("127.0.0.1", port), 10) as s:
        s.settimeout(15)
        try:
            s.sendall(what)
        except ConnectionError:
            pass
        return taken(s, 1)


def door():
    """Says only which of them went well, by number."""
    home = Home()
    results = []
    p = None
    try:
        home.bring("a letter")
        p, _ = home.start()
        until(lambda: (home.folder / "mail.db.run" / "port").exists(), 30)
        port, right = home.port()
        results.append(who_listens(port) == p.pid)
        results.append(knock(port, right) == (True, b'{"protocol":6}\n'[:15]) or knock(port, right)[1].startswith(b'{"protocol"'))
        results.append(all(knock(port, k)[1] == b"" for k in (bytes(32), os.urandom(32), right[:31] + bytes([right[31] ^ 1]))))
        results.append(all(plain(port, x) == b"" for x in (b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n" + b"x" * 64, b'{"protocol":6}\n{"id":1,"do":"list-accounts","with":{}}\n' + b" " * 64, b"\0daemon\2" + bytes(64))))
        results.append(home.mail("accounts")[0] == 0)
        file = home.folder / "mail.db.run" / "port"
        acl = lambda *a: subprocess.run(["icacls", str(file), *a], capture_output=True).returncode == 0
        results.append(acl("/grant", "*S-1-1-0:(R)"))
        code, out, err = home.mail("accounts")
        results.append(code != 0 and "other users" in out + err and "Home" not in out)
        results.append(acl("/remove", "*S-1-1-0") and home.mail("accounts")[0] == 0)
    except Exception:
        results.append(False)
    finally:
        if p and p.poll() is None:
            p.kill()
        home.end()
    print("numbers:", " ".join(f"{i + 1}:{'ok' if r else 'no'}" for i, r in enumerate(results)), flush=True)
    return len(results) == 8 and all(results)


# ---- the window and the command line at once

def both(eyes):
    home = Home()
    try:
        for x in ("Drawings", "Ladder", "Harbour"):
            home.bring(x)
        p, h = home.start()
        see = lambda *parts: named(eyes, h, *parts)
        say("the window shows the mail that the command line put there", until(lambda: see("Drawings") and see("Ladder") and see("Harbour"), 60))
        port, _ = home.port()
        say("they are two programs: the port of the store belongs to the one with the window", who_listens(port) == p.pid, f"process {p.pid}")
        said = home.inbox()
        say("the command line lists the same mail while the window is open", {"Drawings", "Ladder", "Harbour"} <= set(said), sorted(said))
        picture("both-1")

        code, out, err = home.bring("Crane")
        say("new mail from the command line comes into the window by itself", code == 0 and until(lambda: see("Crane"), 20), out + err)
        home.must("archive", said["Ladder"])
        say("what the command line archives goes out of the window by itself", until(lambda: not see("Ladder"), 20) and see("Drawings"))
        picture("both-2")

        # The owner archives one in the window: a click on its line, and the key.
        to_front(h)
        click(middle(see("Harbour")))
        until(lambda: see("This is about Harbour"), 15)
        key(ord("E"))
        say("what is archived in the window is gone for the command line", until(lambda: "Harbour" not in home.inbox(), 20) and "Crane" in home.inbox())
        picture("both-3")

        # Many programs at once, while the window is used.
        failed, done = [], threading.Event()
        def bring(part):
            for n in range(8):
                r = home.bring(f"Rope {part} {n}")
                if r[0] != 0:
                    failed.append(r)
        many = [threading.Thread(target=bring, args=(x,)) for x in range(5)]
        for t in many:
            t.start()
        keys = 0
        while any(t.is_alive() for t in many):
            if U.GetForegroundWindow() == h:
                key(ord(random.choice("JK")))
                keys += 1
            time.sleep(0.05)
        for t in many:
            t.join()
        wanted = {f"Rope {a} {b}" for a in range(5) for b in range(8)}
        say("forty changes from five programs at once, while keys are pressed in the window, are all there", not failed and wanted <= set(home.inbox()), f"{len(failed)} failed, {keys} keys")
        say("and the window is still the same program", p.poll() is None and until(lambda: see("Rope"), 20))
        picture("both-4")

        # It is ended without a word, in the middle of more changes. Whoever comes next goes on with the store.
        t = threading.Thread(target=bring, args=(9,))
        t.start()
        time.sleep(0.7)
        p.kill()
        t.join()
        until(lambda: home.mail("accounts")[0] == 0, 30)
        kept = set(home.inbox())
        say("the store works after the window was killed in the middle", wanted <= kept and {"Drawings", "Crane"} <= kept and not {"Ladder", "Harbour"} & kept, f"{len(kept)} threads")
        say("and it is whole", home.whole() == ("ok", []), home.whole())

        # Now the command line has the store, and the window is the guest.
        d = subprocess.Popen([str(MAIL), "--store", str(home.store), "daemon"], env=home.env, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        ready = d.stdout.readline().strip()
        p, h = home.start()
        say("the window uses the daemon of the command line when that was first", ready == b"ready" and until(lambda: see("Crane") or see("Rope"), 60) and who_listens(home.port()[0]) == d.pid, f"daemon {d.pid}, window {p.pid}")
        home.bring("Anchor")
        say("and sees what comes", until(lambda: see("Anchor"), 20))
        d.kill()
        d.wait()
        say("when that one is killed, the window goes on by itself, with a daemon of its own", until(lambda: home.mail("accounts")[0] == 0 and who_listens(home.port()[0]) == p.pid, 60))
        home.bring("Buoy")
        say("and still sees what the command line does", until(lambda: see("Buoy"), 30))
        U.PostMessageW(h, 0x10, 0, 0)
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            pass
        say("the window closes, and ends", p.poll() == 0, p.poll())
        say("the store is whole at the end, and has all of it", home.whole() == ("ok", []) and {"Anchor", "Buoy", "Drawings", "Crane"} | wanted <= set(home.inbox()), home.whole())
    finally:
        home.end()


# ---- a file that is dragged out

RECEIVER = r"""
param([string]$Out,[int]$X,[int]$Y,[int]$W,[int]$H)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$f=New-Object Windows.Forms.Form
$f.Text='Receiver'; $f.StartPosition='Manual'; $f.Location=New-Object Drawing.Point($X,$Y); $f.Size=New-Object Drawing.Size($W,$H); $f.TopMost=$true; $f.AllowDrop=$true; $f.BackColor='LightYellow'
$log={ param($t) [IO.File]::AppendAllText("$Out\receiver.log","$t`r`n") }
$f.Add_DragEnter({ & $log ("enter: "+($_.Data.GetFormats() -join ', ')+"; allowed "+$_.AllowedEffect); if($_.Data.GetDataPresent([Windows.Forms.DataFormats]::FileDrop)){ $_.Effect='Copy' } })
$f.Add_DragDrop({
  $n=0
  foreach($p in $_.Data.GetData([Windows.Forms.DataFormats]::FileDrop)) {
    [IO.File]::WriteAllBytes("$Out\got-$n.bin",[IO.File]::ReadAllBytes($p)); [IO.File]::WriteAllText("$Out\got-$n.txt",[IO.Path]::GetFileName($p)); $n++
  }
  & $log "dropped $n"; [IO.File]::WriteAllText("$Out\done.txt","$n")
})
$f.Add_Shown({ & $log 'shown' })
[Windows.Forms.Application]::Run($f)
"""


def drag_to(eyes, home, h, name, target, get):
    """Pulls the line of the file to the middle of the target, as a hand does."""
    e = until(lambda: named(eyes, h, "Open", name), 20)
    if not e:
        return "the line of the file is not in the window"
    to_front(h)
    a = (e["x"] + min(30, e["w"] / 2), e["y"] + e["h"] / 2)
    move(*a)
    time.sleep(0.4)
    under = U.GetAncestor(U.WindowFromPoint(w.POINT(int(a[0]), int(a[1]))), 2)
    print(f"      the file is at {a}, the target at {target}; under the pointer is {'the window' if under == h else under}", flush=True)
    button(True)
    try:
        time.sleep(0.15)
        glide(a, (a[0] + 14, a[1] + 4), 7, 0.03)
        # The file is fetched from the store, and then Windows takes over the pointer.
        time.sleep(1.5)
        glide((a[0] + 14, a[1] + 4), target, 50, 0.03)
        for n in range(12):
            move(target[0] + n % 3, target[1] + n % 2)
            time.sleep(0.08)
        picture(f"drag-{get}")
    finally:
        button(False)
    time.sleep(1)
    return ""


def drag(eyes):
    home = Home()
    here = OUT / "receiver"
    here.mkdir()
    shell = None
    try:
        # Every byte there is, the ends of lines and zeros, and longer than a pipe or a page.
        data = bytes(range(256)) * 3 + b"\r\n\n\r\0\x1a\xff\xfe" + random.Random(7).randbytes(300_001)
        name = "hull æ drawing.bin"
        (home.folder / "sent.bin").write_bytes(data)
        say("mail with a file is there", home.bring("Drawing", (name, data))[0] == 0)
        p, h = home.start()
        wide, high = U.GetSystemMetrics(0), U.GetSystemMetrics(1)
        print(f"      the screen is {wide} x {high}")
        # The window on the left, and whoever gets the file on the right.
        U.SetWindowPos(w.HWND(h), None, 0, 0, wide - 300, high - 60, 0x0040)
        line = until(lambda: named(eyes, h, "Drawing"), 60)
        to_front(h)
        click(middle(line))
        until(lambda: named(eyes, h, "Open", "drawing.bin"), 20)
        picture("drag-0-open")
        script = home.folder / "receiver.ps1"
        script.write_text(RECEIVER, encoding="utf-8-sig")
        shell = subprocess.Popen([POWERSHELL, "-NoProfile", "-Sta", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Out", str(here), "-X", str(wide - 290), "-Y", "60", "-W", "280", "-H", "300"], stdin=subprocess.DEVNULL)
        say("a program that takes files stands beside it", until(lambda: windows(shell.pid), 60))
        time.sleep(1)
        why = drag_to(eyes, home, h, "drawing.bin", (wide - 150, 220), "receiver")
        until((here / "done.txt").exists, 20)
        got = (here / "got-0.bin").read_bytes() if (here / "got-0.bin").exists() else None
        log = (here / "receiver.log").read_text() if (here / "receiver.log").exists() else "nothing"
        say("the file that was dragged out has the same bytes as the one that was sent", got == data, why or f"{len(got) if got is not None else 'no'} bytes of {len(data)}, sha256 {hashlib.sha256(got or b'').hexdigest()[:16]} and {hashlib.sha256(data).hexdigest()[:16]}; {log.strip()}")
        say("and its name", (here / "got-0.txt").exists() and (here / "got-0.txt").read_text(encoding="utf-8") == name)
        said = until(lambda: named(eyes, h, "Copied"), 3)
        print(f"      the window says: {said['name'] if said else 'nothing that was read'}")
        picture("drag-1-done")
        shell.kill()

        # The same into a folder in Explorer.
        into = home.folder / "drop"
        into.mkdir()
        subprocess.Popen(["explorer.exe", str(into)])
        def folder_window():
            found = []
            def one(x, _):
                t, c = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(100)
                U.GetWindowTextW(w.HWND(x), t, 300)
                U.GetClassNameW(w.HWND(x), c, 100)
                if c.value == "CabinetWClass" and U.IsWindowVisible(w.HWND(x)):
                    found.append(x)
                return True
            U.EnumWindows(CALL(one), 0)
            return found
        f = until(folder_window, 40)
        if say("Explorer opens a folder", f):
            U.SetWindowPos(w.HWND(f[0]), None, wide - 420, 0, 420, high - 60, 0x0040)
            U.SetWindowPos(w.HWND(h), None, 0, 0, wide - 420, high - 60, 0x0040)
            time.sleep(3)
            r = w.RECT()
            U.GetWindowRect(w.HWND(f[0]), ctypes.byref(r))
            picture("drag-2-explorer")
            why = drag_to(eyes, home, h, "drawing.bin", (r.right - 110, (r.top + r.bottom) // 2 + 90), "explorer")
            until((into / name).exists, 20)
            time.sleep(1)
            got = (into / name).read_bytes() if (into / name).exists() else None
            say("the file that was dragged to Explorer has the same bytes", got == data, why or [x.name for x in into.iterdir()])
            try:
                mark = open(f"{into / name}:Zone.Identifier", "rb").read()
            except OSError:
                mark = b""
            say("and the mark that it came from the internet", b"ZoneId=3" in mark, mark)
            picture("drag-3-done")
            U.PostMessageW(w.HWND(f[0]), 0x10, 0, 0)
        say("the window goes on after it", p.poll() is None and home.mail("accounts")[0] == 0)
    finally:
        if shell and shell.poll() is None:
            shell.kill()
        home.end()


def main():
    if PART == "door":
        return 0 if door() else 1
    eyes = Eyes()
    for part in (both, drag):
        if PART and part.__name__ != PART:
            continue
        print(f"== {part.__name__}", flush=True)
        try:
            part(eyes)
        except Exception as e:
            picture(f"{part.__name__}-failed")
            say(part.__name__, False, f"{type(e).__name__}: {e}")
    eyes.end()
    print(f"{len(wrong)} wrong", *wrong, sep="\n  ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
