#!/usr/bin/env python3
"""Looks at the process that makes the second index, as it is with a real daemon: that it ends with it, that only one has the index, and that a
search works without it. Usage: scripts/search-process-test.py MAIL, where MAIL is a program that is built with the index switched on.
ROUNDS says how often it is killed at any time, and SEED which times those are."""
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

MAIL = os.path.abspath(sys.argv[1])
WINDOWS = os.name == "nt"
bad = 0


def ok(what, good, more=""):
    global bad
    bad += not good
    print(f"{'ok  ' if good else 'FAIL'} {what}{'' if good else ' ' + str(more)[:400]}", flush=True)


def processes():
    """The number of each daemon and each process that searches, of this program."""
    if WINDOWS:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='mail.exe'\" | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"], capture_output=True, text=True)
        lines = r.stdout.splitlines()
    else:
        lines = subprocess.run(["ps", "-eo", "pid=,stat=,args="], capture_output=True, text=True).stdout.splitlines()
        lines = [" ".join([l.split()[0], *l.split()[2:]]) for l in lines if len(l.split()) > 2 and not l.split()[1].startswith("Z") and MAIL in l]
    return [int(l.split()[0]) for l in lines if "--search-mail" in l]


def until(what, seconds=40):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        got = what()
        if got:
            return got
        time.sleep(0.1)
    return what()


def kill(pid):
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        os.kill(pid, signal.SIGKILL)


def gone(path):
    """Takes a file away. On Windows that can fail for a moment after the process that had it was killed."""
    try:
        os.remove(path)
    except FileNotFoundError:
        return True
    except PermissionError:
        return False
    return True


def letter(n, end):
    text = "word " * 70_000 + end
    return f"From: Bo <bo@example.test>\r\nTo: a@example.test\r\nSubject: about {n}\r\nDate: Tue, 1 Dec 2026 11:{n % 60:02}:00 +0100\r\nMessage-ID: <{n}-{end}@example.test>\r\n\r\n{text}\r\n"


class Box:
    def __init__(self, home):
        self.home, self.store, self.n = home, os.path.join(home, "mail.db"), 0
        self.env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")

    def run(self, *words):
        return subprocess.run([MAIL, "--store", self.store, *words], env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=120)

    def add(self, *ends, account="work"):
        folder = os.path.join(self.home, f"in{self.n}")
        os.mkdir(folder)
        for end in ends:
            self.n += 1
            with open(os.path.join(folder, f"{self.n}.eml"), "w", newline="") as f:
                f.write(letter(self.n, end))
        r = self.run("import", folder, "--account", account, "--address", f"{account}@example.test")
        assert r.returncode == 0, r.stderr

    def daemon(self):
        d = subprocess.Popen([MAIL, "--store", self.store, "daemon"], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        d.stdout.readline()
        return d

    def all_of(self, text):
        """What a search finds, and whether it says that everything was looked through."""
        r = json.loads(self.run("search", text, "--limit", "50", "--json").stdout)
        return sorted(m["message"] for m in r["messages"]), "missing" not in r

    def never_too_little(self, text, whole, seconds=90):
        """Asks until everything was looked through. True when no answer says so and has less than there is, and one was honest about it before."""
        end, honest = time.monotonic() + seconds, 0
        while time.monotonic() < end:
            got, complete = self.all_of(text)
            if complete and got != whole:
                return False, f"{len(got)} of {len(whole)} after {honest} answers that were not complete"
            if complete and honest > 0:
                return True, ""
            # The daemon can need a moment to see that the process has gone. Until then it knows the answer from before.
            honest += not complete
        return False, f"{honest} answers were not complete, and none after them was"

    def found(self, text):
        r = self.run("search", text, "--json")
        try:
            return len(json.loads(r.stdout)["messages"]) if r.returncode == 0 else -1
        except (ValueError, KeyError, TypeError):
            return -2


def stop(d):
    d.terminate() if not WINDOWS else kill(d.pid)
    d.wait(60)


def pile():
    """The process goes just after it has read all of a larger pile, with its index and without. Nobody is told too early that all was looked through."""
    home = os.path.realpath(tempfile.mkdtemp(prefix="seek-"))
    try:
        b = Box(home)
        index = b.store + ".search"
        b.add(*["mizzen"] * 120)
        d = b.daemon()
        ok("all of a larger pile is read", until(lambda: b.all_of("mizzen")[1], 120))
        whole, _ = b.all_of("mizzen")
        ok("and found", len(whole) == 50 or len(whole) == 120, len(whole))
        for lost in (False, True):
            was = processes()
            kill(was[0])
            if lost:
                # At once, before the daemon starts another one. To list the processes can take longer than that.
                for end in ("-wal", "-shm", ""):
                    until(lambda: gone(index + end), 5)
            good, how = b.never_too_little("mizzen", whole)
            ok(f"the process is killed {'and its index is lost' if lost else 'when all is read'}: no search claims too much, and then the same is found", good, how)
            ok("another process has it", until(lambda: [p for p in processes() if p not in was]))
        stop(d)
    finally:
        for p in processes():
            kill(p)
        shutil.rmtree(home, ignore_errors=True)


def children(pid):
    """The processes that this one started, fast enough to be asked at any time."""
    if not WINDOWS:
        r = subprocess.run(["ps", "-o", "pid=,stat=", "--ppid", str(pid)], capture_output=True, text=True).stdout.splitlines()
        return [int(l.split()[0]) for l in r if not l.split()[1].startswith("Z")]
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("base", wintypes.LONG), ("flags", wintypes.DWORD), ("name", ctypes.c_char * 260)]

    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.Process32First.argtypes = k.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap, e, out = k.CreateToolhelp32Snapshot(2, 0), Entry(), []
    e.size = ctypes.sizeof(Entry)
    more = k.Process32First(snap, ctypes.byref(e))
    while more:
        if e.parent == pid and e.name.lower() == b"mail.exe":
            out.append(e.pid)
        more = k.Process32Next(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    return out


def rounds(count, seed):
    """Kills the process at any time, often with its index lost as well, and asks all the while. No answer that says that everything was looked through may
    have less than there is. Each round has a daemon of its own, because one that loses its process often waits longer and longer before the next."""
    r = random.Random(seed)
    home = os.path.realpath(tempfile.mkdtemp(prefix="seek-"))
    asked = claims = lost = killed = 0
    wrong = []
    try:
        b = Box(home)
        index = b.store + ".search"
        b.add(*["mizzen"] * 40)
        whole = sorted(m["message"] for m in json.loads(b.run("search", "about", "--limit", "50", "--json").stdout)["messages"])
        ok("the pile for the rounds is there", len(whole) == 40, len(whole))
        for n in range(count):
            d = b.daemon()
            kid = until(lambda: children(d.pid), 20)
            if not kid:
                wrong.append((n, "no process began"))
            time.sleep(r.choice([0, 0.05, 0.3, 1, 2, 4]) * r.random())
            for _ in range(r.choice([0, 1, 3])):
                got, complete = b.all_of("mizzen")
                asked, claims = asked + 1, claims + complete
                if complete and got != whole:
                    wrong.append((n, "before", len(got)))
            for pid in children(d.pid):
                kill(pid)
                killed += 1
            if r.random() < 0.6:
                lost += all([until(lambda: gone(index + end), 5) for end in ("-wal", "-shm", "")])
            # Nothing new is asked in some rounds, so that the daemon has to see by itself that the process has gone.
            end, done = time.monotonic() + 90, 0
            while time.monotonic() < end and done < 3:
                got, complete = b.all_of("mizzen" if r.random() < 0.7 else "word mizzen")
                asked, claims = asked + 1, claims + complete
                if complete and got != whole:
                    wrong.append((n, "after", len(got)))
                done += complete and len(children(d.pid)) == 1
                time.sleep(r.random() * 0.2)
            if done < 3:
                wrong.append((n, "never complete again"))
            stop(d)
    finally:
        for p in processes():
            kill(p)
        shutil.rmtree(home, ignore_errors=True)
    ok(f"{count} rounds, seed {seed}: {killed} processes killed, {lost} times without the index after it, {asked} searches, {claims} that said that everything was looked through", not wrong and killed >= count * 0.9 and lost > 0, wrong)


def main():
    home = os.path.realpath(tempfile.mkdtemp(prefix="seek-"))
    try:
        b = Box(home)
        index = b.store + ".search"
        b.add("lighthouse", "anchor", "capstan")
        d = b.daemon()
        ok("ordinary words are found at once", b.found("about") == 3, b.run("search", "about", "--json"))
        ok("the end of a long text is found in the end", until(lambda: b.found("lighthouse") == 1), b.run("search", "lighthouse", "--json"))
        ok("one process searches", len(processes()) == 1, processes())
        b.add("davit")
        ok("a new message is found at once by what the store knows", b.found("about") == 4)
        ok("and by its end in a while", until(lambda: b.found("davit") == 1))
        ok("without what is left out", b.found("word -davit") == 3, b.found("word -davit"))

        # The process goes, and another one takes over.
        was = processes()
        kill(was[0])
        ok("without the process, ordinary words are found", b.found("about") == 4)
        ok("another process begins", until(lambda: [p for p in processes() if p not in was]))
        ok("and finds the same", until(lambda: b.found("anchor") == 1))

        # The daemon is killed. The process is gone with it, and the next daemon has one.
        was = processes()
        kill(d.pid)
        d.wait(60)
        ok("the process ends when the daemon is killed", until(lambda: not processes(), 10), processes())
        d = b.daemon()
        ok("the next daemon has one of its own", until(lambda: len(processes()) == 1), processes())
        ok("with the index that was there", until(lambda: b.found("capstan") == 1))

        # An account goes, and so do its words on the disk.
        b.add("bowsprit", account="away")
        ok("a word of another account", until(lambda: b.found("bowsprit") == 1))
        number = next(str(a["account"]) for a in json.loads(b.run("accounts", "--json").stdout)["accounts"] if a["name"] == "away")
        r = b.run("account", "remove", number)
        ok("the account is removed", r.returncode == 0, r.stderr)
        ok("and nothing of it is found", b.found("bowsprit") == 0)
        ok("the rest is found again", until(lambda: b.found("davit") == 1))

        # A damaged index is made again. One that cannot be made at all takes nothing from the ordinary search.
        stop(d)
        ok("the process ends with the daemon", until(lambda: not processes(), 10), processes())
        with open(index, "r+b") as f:
            f.write(b"not an index at all" * 50)
        d = b.daemon()
        ok("with a damaged index, ordinary words are found", b.found("about") == 4)
        ok("and it is made again", until(lambda: b.found("lighthouse") == 1))
        stop(d)
        until(lambda: not processes(), 10)
        for end in ("", "-wal", "-shm"):
            if os.path.exists(index + end):
                os.remove(index + end)
        d = b.daemon()
        ok("with no index there, ordinary words are found", b.found("about") == 4)
        ok("and it is made", until(lambda: b.found("lighthouse") == 1))
        stop(d)
        until(lambda: not processes(), 10)
        for end in ("", "-wal", "-shm"):
            if os.path.exists(index + end):
                os.remove(index + end)
        os.mkdir(index)
        d = b.daemon()
        time.sleep(6)
        ok("where no index can be made, ordinary words are found", b.found("about") == 4)
        ok("and the end of a long text is not", b.found("lighthouse") == 0)
        stop(d)
    finally:
        for p in processes():
            kill(p)
        shutil.rmtree(home, ignore_errors=True)
    pile()
    rounds(int(os.environ.get("ROUNDS", "5")), int(os.environ.get("SEED") or random.randrange(10**6)))
    print("GREEN" if not bad else f"RED: {bad}", flush=True)
    return 1 if bad else 0


sys.exit(main())
