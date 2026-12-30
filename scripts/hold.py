"""Measures on Windows how soon a search shows what it finds, and for how long the window does not answer, before and after a new version.

    python -I hold.py foer FOLDER       just before 0.1.8 is replaced: FOLDER has its mail.exe, mail-app.exe and fonts
    python -I hold.py efter FOLDER      just after it, with the folder of the new version. The last line is DOM: BLIV, TILBAGE or UAFGJORT
                                        Without the first call it measures the new version alone, on mail of its own, and says UAFGJORT
    python -I hold.py ryd               removes what the first call keeps for the second

It copies the programs to a folder of its own, uses invented mail there, and starts the copy on a desktop of its own that is never shown. So the
window is not seen, cannot come to the front and does not get what is typed. It begins only when nobody has used the computer for a while, and ends
at once when somebody does. It prints only numbers. The first call makes a store and keeps it, with its numbers, and each version gets a copy of it.
It ends with 0 when it measured, 3 when it would not begin, 4 when it was stopped, and 1 when something went wrong. TILBAGE is said only when the
median is over SLOW and more than SLOWER over that of 0.1.8, both measured in at least LEAST whole rounds. No last line is as UAFGJORT.
"""
import ctypes
import hashlib
import json
import os
import pathlib
import random
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes as w

# How much mail, how long nobody has used the computer before it begins, and the longest it takes, all in seconds.
COUNT, QUIET, MOST = 33000, 15 * 60, 12 * 60
# How old the numbers of the first call may be when the second one uses them, in s.
OLDEST = 3 * 3600
# How many times the window is opened, the fewest that say anything, and how long a version may use for a store that is new to it, in s.
ROUNDS, LEAST, SETTLES = 5, 5, 300
# In ms, decided before anything was measured.
SLOW, SLOWER = 300, 100
# What has to be free on the disk.
ROOM = 8_000_000_000
# What has to be free in the memory before it begins, and the least that may be free while it runs: then it stops. The only place where they are.
MEMORY, LEAST_MEMORY = 4_000_000_000, 1_000_000_000
# The last part of the name of its folder, when somebody else has to know it. Else it is made up.
TOKEN = ""
# Whether it may measure while the computer is locked. The desktop of its own is there also then.
LOCKED = True
# How often the window is asked, in ms.
EACH = 20
# More of the processor than this in use is not a computer at rest, in %.
BUSY = 30
# None is the desktop that people see. Only the test on a machine that nobody uses sets that.
DESKTOP = "mail-hold"
FILES = ("mail.exe", "mail-app.exe")
PREFIX = "mail-hold-"

K = ctypes.WinDLL("kernel32", use_last_error=True)
U = ctypes.WinDLL("user32", use_last_error=True)
CALL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
P = ctypes.POINTER


def api(lib, name, back, *takes):
    f = getattr(lib, name)
    f.restype, f.argtypes = back, takes
    return f


class STARTUP(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("r", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in "x y xs ys xc yc fill flags".split()] + [
        ("show", w.WORD), ("r2", w.WORD), ("r3", ctypes.c_void_p), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE)]


class PROCESS(ctypes.Structure): _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]
class INPUT(ctypes.Structure): _fields_ = [("size", w.UINT), ("time", w.DWORD)]
class BASIC(ctypes.Structure): _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]
class LIMITS(ctypes.Structure): _fields_ = [("basic", BASIC), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
class PIDS(ctypes.Structure): _fields_ = [("all", w.DWORD), ("n", w.DWORD), ("pid", ctypes.c_size_t * 256)]


class STATUS(ctypes.Structure): _fields_ = [("size", w.DWORD), ("load", w.DWORD)] + [(n, ctypes.c_uint64) for n in "all free page_all page_free own_all own_free more".split()]
class USED(ctypes.Structure): _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in "most_seen seen a b c d page most_page own".split()]


memory_status = api(K, "GlobalMemoryStatusEx", w.BOOL, P(STATUS))
memory_of = api(K, "K32GetProcessMemoryInfo", w.BOOL, w.HANDLE, P(USED), w.DWORD)
create_process = api(K, "CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, w.BOOL, w.DWORD, ctypes.c_void_p, w.LPCWSTR, P(STARTUP), P(PROCESS))
create_job = api(K, "CreateJobObjectW", w.HANDLE, ctypes.c_void_p, w.LPCWSTR)
set_job = api(K, "SetInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD)
ask_job = api(K, "QueryInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, P(w.DWORD))
into_job = api(K, "AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
end_job = api(K, "TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
resume = api(K, "ResumeThread", w.DWORD, w.HANDLE)
wait_for = api(K, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
exit_code = api(K, "GetExitCodeProcess", w.BOOL, w.HANDLE, P(w.DWORD))
close = api(K, "CloseHandle", w.BOOL, w.HANDLE)
open_process = api(K, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
ticks = api(K, "GetTickCount", w.DWORD)
own_thread = api(K, "GetCurrentThreadId", w.DWORD)
session_of = api(K, "ProcessIdToSessionId", w.BOOL, w.DWORD, P(w.DWORD))
console = api(K, "WTSGetActiveConsoleSessionId", w.DWORD)
times = api(K, "GetSystemTimes", w.BOOL, P(ctypes.c_uint64), P(ctypes.c_uint64), P(ctypes.c_uint64))
last_input = api(U, "GetLastInputInfo", w.BOOL, P(INPUT))
create_desktop = api(U, "CreateDesktopW", w.HANDLE, w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p)
seen_desktop = api(U, "OpenInputDesktop", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
close_desktop = api(U, "CloseDesktop", w.BOOL, w.HANDLE)
use_desktop = api(U, "SetThreadDesktop", w.BOOL, w.HANDLE)
name_of = api(U, "GetUserObjectInformationW", w.BOOL, w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, P(w.DWORD))
enum_windows = api(U, "EnumWindows", w.BOOL, CALL, w.LPARAM)
owner_of = api(U, "GetWindowThreadProcessId", w.DWORD, w.HWND, P(w.DWORD))
class_of = api(U, "GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
is_visible = api(U, "IsWindowVisible", w.BOOL, w.HWND)
get_window = api(U, "GetWindow", w.HWND, w.HWND, w.UINT)
get_rect = api(U, "GetWindowRect", w.BOOL, w.HWND, P(w.RECT))
post = api(U, "PostMessageW", w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
send = api(U, "SendMessageTimeoutW", ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, P(ctypes.c_size_t))
tcp_table = api(ctypes.WinDLL("iphlpapi"), "GetExtendedTcpTable", w.DWORD, ctypes.c_void_p, P(w.DWORD), w.BOOL, w.ULONG, ctypes.c_int, w.ULONG)
at_ease = api(ctypes.WinDLL("shell32"), "SHQueryUserNotificationState", ctypes.c_long, P(ctypes.c_int))


class Stopped(Exception): pass


class NotNow(Exception):
    """With a reason of a few words for the last line."""
    def __init__(self, what, reason=""):
        super().__init__(what)
        self.reason = reason


def say(*words): print(*words, flush=True)


def input_at():
    i = INPUT(ctypes.sizeof(INPUT))
    if not last_input(ctypes.byref(i)): raise Stopped("nobody can say when the computer was used")
    return i.time


def unused(): return ((ticks() - input_at()) & 0xFFFFFFFF) / 1000


def free_memory():
    s = STATUS(size=ctypes.sizeof(STATUS))
    if not memory_status(ctypes.byref(s)): raise Stopped("nobody can say how much memory is free")
    return s.free


def used_by(pids):
    """What these processes have in the memory, and what is theirs alone, in bytes."""
    seen = own = 0
    for pid in pids:
        h = open_process(0x1000, False, pid)
        if not h: continue
        u = USED(size=ctypes.sizeof(USED))
        if memory_of(h, ctypes.byref(u), ctypes.sizeof(u)):
            seen += u.seen
            own += u.own
        close(h)
    return seen, own


def is_locked():
    """Whether the desktop that is shown now is another than the usual one: it is locked, or asks for a password."""
    d = seen_desktop(0, False, 1)
    if not d: return True
    name = ctypes.create_unicode_buffer(200)
    ok = name_of(d, 2, name, 400, None)
    close_desktop(d)
    return not ok or name.value.lower() != "default"


def in_use():
    """How much of the processor is used, in %, over three seconds."""
    def now():
        t = [ctypes.c_uint64() for _ in range(3)]
        times(*(ctypes.byref(x) for x in t))
        return [x.value for x in t]
    a = now()
    time.sleep(3)
    b = now()
    idle, all_ = b[0] - a[0], b[1] - a[1] + b[2] - a[2]
    return 100 * (1 - idle / all_) if all_ else 100


def may_begin():
    mine = w.DWORD()
    if not session_of(os.getpid(), ctypes.byref(mine)) or mine.value == 0 or mine.value != console(): raise NotNow("this is not the session of the one who sits at the computer")
    locked = is_locked()
    if locked and not LOCKED: raise NotNow("the computer is locked", "l\u00e5st sk\u00e6rm")
    if unused() < QUIET: raise NotNow(f"the computer was used {unused():.0f} s ago", "pc'en var i brug")
    if free_memory() < MEMORY: raise NotNow(f"only {free_memory() / 1e6:.0f} MB of the memory is free, and {MEMORY / 1e6:.0f} are needed", "for lidt hukommelse")
    state = ctypes.c_int()
    # 5 is that nothing is in the way. The others are a film, a game, a talk and the like.
    # While it is locked Windows says 1, that nobody is there.
    if at_ease(ctypes.byref(state)) != 0 or state.value not in ((1, 5, 6) if locked else (5, 6)): raise NotNow(f"something fills the screen or wants quiet ({state.value})", "noget fyldte sk\u00e6rmen")
    busy = in_use()
    if busy > BUSY: raise NotNow(f"{busy:.0f} % of the processor is used", "pc'en arbejdede")
    return locked


def is_own_address(a):
    if len(a) == 4: return a[0] == 127
    return a == bytes(15) + b"\1" or a[:12] == bytes(10) + b"\xff\xff" and a[12] == 127


def far(pids):
    """How many connections these processes have, or wait for, that are not with this computer itself."""
    n = 0
    for family, row, own, near, there, wide in ((2, 24, 20, 4, 12, 4), (23, 56, 52, 0, 24, 16)):
        size = w.DWORD(0)
        tcp_table(None, ctypes.byref(size), False, family, 5, 0)
        room = ctypes.create_string_buffer(size.value + 4096)
        size = w.DWORD(len(room))
        if tcp_table(room, ctypes.byref(size), False, family, 5, 0) != 0: continue
        for i in range(int.from_bytes(room.raw[:4], "little")):
            r = room.raw[4 + i * row:4 + (i + 1) * row]
            if int.from_bytes(r[own:own + 4], "little") not in pids: continue
            here, away = r[near:near + wide], r[there:there + wide]
            # The far end of one that listens is nobody. One that listens to everybody has nobody at this end, and that counts.
            if not is_own_address(here) or any(away) and not is_own_address(away): n += 1
    return n


class Run:
    def __init__(self, folder):
        self.home, self.ended, self.why, self.net, self.new = folder, threading.Event(), "", 0, 0
        # In bytes: the most in the memory at once, the most that was theirs alone, and what was free at first and at least.
        self.seen, self.own, self.free, self.least = 0, 0, free_memory(), free_memory()
        self.job = create_job(None, None)
        limits = LIMITS()
        limits.basic.flags = 0x2000  # They end when this program does, however that happens.
        if not self.job or not set_job(self.job, 9, ctypes.byref(limits), ctypes.sizeof(limits)): raise OSError("no job")
        # A program on trial and one that plays steps are asked for so. Nothing of that is meant here.
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("MAIL_", "XDG_", "BLOOD_"))}
        for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
            self.env[name] = os.path.join(folder, "home", name.lower())
            os.makedirs(self.env[name], exist_ok=True)

    def check(self):
        if self.ended.is_set(): raise Stopped(self.why)

    def stop(self, why):
        if not self.ended.is_set():
            self.why = why
            self.ended.set()
            end_job(self.job, 1)

    def pids(self):
        p = PIDS()
        return set(p.pid[:p.n]) if ask_job(self.job, 3, ctypes.byref(p), ctypes.sizeof(p), None) else set()

    def guard(self, since, until, locked):
        """Ends it when somebody uses the computer, when it takes too long, and when one of the programs wants out on the network."""
        n = 0
        while not self.ended.is_set():
            try:
                if input_at() != since: return self.stop("the computer is used")
                if time.monotonic() > until: return self.stop("it took too long")
                n += 1
                if n % 5 == 0:
                    if is_locked() != locked: return self.stop("the computer was " + ("unlocked" if locked else "locked"))
                    self.net = far(self.pids())
                    if self.net: return self.stop(f"{self.net} connections went out")
                    seen, own = used_by(self.pids() | {os.getpid()})
                    self.seen, self.own, self.least = max(self.seen, seen), max(self.own, own), min(self.least, free_memory())
                    if self.least < LEAST_MEMORY: return self.stop("too little memory is free")
            except Exception as e: return self.stop(f"it could not look: {type(e).__name__}")
            time.sleep(0.03)

    def start(self, line, desktop=None, out=None):
        """Starts a program that belongs to the job before it does anything."""
        s, p = STARTUP(), PROCESS()
        s.cb, s.desktop, s.flags = ctypes.sizeof(s), desktop, 0x80  # No busy pointer.
        inherits = out is not None
        if inherits:
            import msvcrt
            h = msvcrt.get_osfhandle(out.fileno())
            os.set_handle_inheritable(h, True)
            s.flags |= 0x100
            s.o = s.e = h
        env = ctypes.create_unicode_buffer("".join(f"{k}={v}\0" for k, v in sorted(self.env.items(), key=lambda x: x[0].upper())) + "\0")
        self.check()
        # Not running yet, without a console, and with names in the environment that are not only English.
        if not create_process(line[0], ctypes.create_unicode_buffer(subprocess.list2cmdline(line)), None, None, inherits, 0x4 | 0x08000000 | 0x400, env, self.home, ctypes.byref(s), ctypes.byref(p)):
            raise OSError(f"could not start a program ({ctypes.get_last_error()})")
        try:
            if not into_job(self.job, p.process): raise OSError("a program would not be ended with this one")
            resume(p.thread)
        except BaseException:
            api(K, "TerminateProcess", w.BOOL, w.HANDLE, w.UINT)(p.process, 1)
            raise
        finally: close(p.thread)
        # It can have been stopped just before this one belonged to the job.
        if self.ended.is_set(): end_job(self.job, 1)
        return p

    def mail(self, *words):
        """The command line, on the store of this run and no other."""
        path = os.path.join(self.home, "said")
        with open(path, "wb") as out:
            p = self.start([os.path.join(self.home, "programs", "mail.exe"), "--store", self.store(), *words], out=out)
            while wait_for(p.process, 20) == 258: self.check()
            code = w.DWORD()
            exit_code(p.process, ctypes.byref(code))
            close(p.process)
        self.check()
        said = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
        if code.value: raise OSError(f"the command {words[0]} ended with {code.value}")
        return said

    def used(self):
        """Seconds of the processor that the programs of this run have used."""
        t = (ctypes.c_int64 * 6)()
        if not ask_job(self.job, 1, ctypes.byref(t), ctypes.sizeof(t), None): raise OSError("no job")
        return (t[0] + t[1]) / 1e7

    def end_all(self): end_job(self.job, 0)

    def store(self): return os.path.join(self.home, "mail.db")


SYLLABLES = "ka ro mel ti sun da ver lo ni pra ste gu fin ol ba rin te sko my lar vo den hus et ja kel".split()
COMMON = "anchor report meeting next week garden window letter table river stone paper music train summer bridge lamp and the with from that have your about when there which some them would other into time more could over".split()


def words_pool():
    """A long run of words, four in five of them common. Letters take a piece of it each, so 33,000 of them are made fast."""
    r = random.Random(1)
    rare = ["".join(r.choice(SYLLABLES) for _ in range(r.randint(2, 4))) for _ in range(60000)]
    return " ".join(r.choice(COMMON) if r.random() < 0.8 else r.choice(rare) for _ in range(400000)) + " "


def letter(n, second, pool):
    """An invented message, always the same for the same number. One in four says `faktura`, one in twenty is long, and one in eight has a file."""
    r = random.Random(n)
    def text(size):
        a = r.randrange(len(pool) - size)
        a = pool.index(" ", a) + 1
        t = pool[a:a + size]
        return "\r\n".join(t[i:i + 90] for i in range(0, len(t), 90))
    subject = " ".join((["faktura"] if n % 4 == 0 else []) + [r.choice(COMMON) for _ in range(4)] + [str(n)])
    body = text(r.randint(400, 3000) if n % 20 else r.randint(30000, 120000)) + ("\r\nk\u00f8lrod" if n % 20 == 3 else "")
    who = n % 911
    head = (f"From: Person {COMMON[who % 30]} {who} <person{who}@example.test>\r\nTo: Ida <ida@example.com>\r\nSubject: {subject}\r\nDate: {time.strftime('%d ', time.gmtime(second))}"
        f"{MONTHS[time.gmtime(second).tm_mon - 1]}{time.strftime(' %Y %H:%M:%S +0000', time.gmtime(second))}\r\nMessage-ID: <{n}@example.test>\r\nMIME-Version: 1.0\r\n")
    plain = f"Content-Type: text/plain; charset=utf-8\r\n\r\n{body}\r\n"
    if n % 8 == 1:
        plain = f"Content-Type: multipart/mixed; boundary=x{n}x\r\n\r\n--x{n}x\r\n{plain}--x{n}x\r\nContent-Type: text/csv; charset=utf-8; name=list-{n}.csv\r\nContent-Disposition: attachment; filename=list-{n}.csv\r\n\r\n{text(20000)}\r\n--x{n}x--\r\n"
    return (head + plain).encode()


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
LAST = 1798600000


def window_of(pid):
    seen = []
    def one(h, _):
        owner, name = w.DWORD(), ctypes.create_unicode_buffer(200)
        owner_of(h, ctypes.byref(owner))
        class_of(h, name, 200)
        if owner.value == pid and not name.value.startswith("mail.window.") and is_visible(h) and not get_window(h, 4): seen.append(h)
        return True
    enum_windows(CALL(one), 0)
    return seen[0] if len(seen) == 1 else None


def ask(run, window, asked, desktop, wrong):
    """Asks the window for nothing at all, again and again. The answer comes when it takes in what has come, so a long answer is a time that it
    stood still."""
    try:
        if desktop and not use_desktop(desktop): raise OSError("the desktop")
        got = ctypes.c_size_t()
        while not run.ended.is_set() and not asked.get("done"):
            began = time.perf_counter()
            # 10 s without an answer counts as 10 s, and it is asked again.
            if not send(window, 0, 0, 0, 0, 10000, ctypes.byref(got)) and time.perf_counter() - began < 9: raise OSError("no window")
            asked["all"].append((began, (time.perf_counter() - began) * 1000))
            time.sleep(EACH / 1000)
    except Exception as e: wrong.append(type(e).__name__)


def median(all_):
    s = sorted(all_)
    return (s[(len(s) - 1) // 2] + s[len(s) // 2]) / 2


# What is typed, one letter at a time, and then Enter. The last one stays, to roll in.
TYPED = ["faktura", "meeting", "k\u00f8lrod", "next week", "report bridge"]


def steps():
    out = []
    for word in TYPED:
        out.append("palette")
        out += ["type:" + word[:n].replace(" ", "_") for n in range(1, len(word) + 1) if word[n - 1] != " "]
        out += ["run", "back"]
    return out + ["palette", "type:faktura", "run"]


def one_round(run, desktop, number, pool):
    """Opens the window once. Gives how long each key took until all that it asked for was drawn, the same for each Enter, how long the window stood
    still in each part, all in ms."""
    play = steps()
    run.env.update(MAIL_PLAY=" ".join(play), MAIL_TIMES="1", MAIL_LOOK="light")
    heard = os.path.join(run.home, f"heard-{number}")
    with open(heard, "wb") as out:
        p = run.start([os.path.join(run.home, "programs", "mail-app.exe"), run.store()], f"winsta0\\{DESKTOP}" if desktop else "winsta0\\default", out)
    for name in ("MAIL_PLAY", "MAIL_TIMES", "MAIL_LOOK"): del run.env[name]
    asked, wrong = {"all": []}, []
    try:
        def rest(seconds):
            if run.ended.wait(seconds): raise Stopped(run.why)

        def done():
            return re.findall(r"^(\S.*): answered after (\d+) us, drawn after (\d+) us", pathlib.Path(heard).read_text(encoding="utf-8", errors="replace"), re.M)
        # The steps are done by the program itself, one after the other, and it says how long each took. That is in every version since 0.1.8.
        end = time.monotonic() + 120
        while len(done()) < len(play):
            if time.monotonic() > end or wait_for(p.process, 0) == 0: raise OSError("the program did not do what it was asked to")
            rest(0.2)
        window = window_of(p.pid)
        if window is None: raise OSError("the program has no window")
        said = done()
        keys = [int(drawn) / 1000 for name, _, drawn in said if name.startswith("type")][:-1]
        enter = [int(drawn) / 1000 for name, _, drawn in said if name == "run"]
        if len(keys) != sum(len(x.replace(" ", "")) for x in TYPED) or len(enter) != len(TYPED) + 1: raise OSError("the program said something else")
        thread = threading.Thread(target=ask, args=(run, window, asked, desktop, wrong), daemon=True)
        thread.start()

        def key(how):
            """The arrow down: pressed, still held as Windows says it again and again, or let go."""
            post(window, 0x101 if how == "up" else 0x100, 40, {"down": 0x01500001, "held": 0x41500001, "up": 0xC1500001}[how])

        def wheel():
            r = w.RECT()
            get_rect(window, ctypes.byref(r))
            x, y = r.left + 420, (r.top + r.bottom) // 2
            for _ in range(90):
                post(window, 0x20A, (-120 & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
                rest(0.033)

        def hold_down(goes_on):
            n = 0
            while goes_on(n):
                key("held" if n else "down")
                n += 1
                rest(0.033)
            key("up")

        def comes(holds):
            """Six times one new message, and a key is held down or not."""
            stop, bad = threading.Event(), []
            def bring():
                try:
                    for _ in range(6):
                        n = COUNT + run.new
                        run.new += 1
                        f = os.path.join(run.home, "new.eml")
                        pathlib.Path(f).write_bytes(letter(n, LAST + n, pool))
                        if "added 1" not in run.mail("import", f, "--unread"): raise OSError("no new mail")
                        if run.ended.wait(0.4): return
                except Exception as e: bad.append(e)
                finally: stop.set()
            t = threading.Thread(target=bring, daemon=True)
            t.start()
            if holds: hold_down(lambda n: not stop.is_set() or n < 120)
            else:
                while not stop.is_set(): rest(0.1)
            t.join(30)
            if bad: raise bad[0]

        parts = {}

        def part(name, does):
            began = time.perf_counter()
            does()
            # What was asked for is not done before the window has answered again.
            send(window, 0, 0, 0, 0, 30000, ctypes.byref(ctypes.c_size_t()))
            parts[name] = (began, time.perf_counter())
            rest(1)

        rest(1)
        part("at rest", lambda: rest(2))
        part("a key held down", lambda: hold_down(lambda n: n < 150))
        part("the wheel", wheel)
        part("a key held down, and new mail", lambda: comes(True))
        part("only new mail", lambda: comes(False))
        asked["done"] = True
        thread.join(15)
        if wrong or thread.is_alive() or wait_for(p.process, 0) == 0: raise OSError("the window was not asked")
        run.check()
        return keys, enter, {name: [t for s, t in asked["all"] if a <= s < b] or [0.0] for name, (a, b) in parts.items()}
    finally:
        asked["done"] = True
        # Both it and what it started. The store can take that, as when the computer is turned off.
        run.end_all()
        wait_for(p.process, 10000)
        close(p.process)


def verdict(old, new):
    """What the two calls say together. It was decided before anything was measured, and is about the first that is found only."""
    for what, x in (("0.1.8 blev ikke m\u00e5lt", old), ("den nye blev ikke m\u00e5lt", new)):
        if not x: return "UAFGJORT", what
    if not all(isinstance(x.get("time"), (int, float)) for x in (old, new)) or not 0 <= new["time"] - old["time"] <= OLDEST: return "UAFGJORT", "tallene for 0.1.8 er for gamle"
    if not old.get("sum") or old["sum"] == new.get("sum"): return "UAFGJORT", "det er ikke to forskellige pakker"
    if old["store"] != new["store"]: return "UAFGJORT", "de har ikke haft det samme lager"
    if old["version"] != "0.1.8" or new["version"] == "0.1.8": return "UAFGJORT", "det er ikke de to udgaver, der skulle m\u00e5les"
    if min(len(old["medians"]), len(new["medians"])) < LEAST: return "UAFGJORT", "der er for f\u00e5 runder"
    if old["keys"] != new["keys"]: return "UAFGJORT", "de er ikke spurgt om det samme"
    if old["locked"] != new["locked"]: return "UAFGJORT", "pc'en var l\u00e5st ved det ene kald og ikke ved det andet"
    a, b = old["median"], new["median"]
    text = f"median {b:.0f} ms mod {a:.0f} ms"
    return ("TILBAGE" if b > SLOW and b - a > SLOWER else "BLIV"), text


def kept(): return pathlib.Path(tempfile.gettempdir()).resolve() / (PREFIX + "kept")


def read_json(name):
    try: return json.loads((kept() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError): return None


def write_json(name, what):
    part = kept() / (name + ".part")
    part.write_text(json.dumps(what), encoding="utf-8")
    os.replace(part, kept() / name)


def copy(run, source, to):
    with open(source, "rb") as a, open(to, "wb") as b:
        while piece := a.read(1 << 22):
            run.check()
            b.write(piece)


def make_store(run, pool, keeps):
    """The store with all the invented mail, made by the version that is installed, and a copy of it for the other call."""
    began = time.monotonic()
    mail = pathlib.Path(run.home, "mail")
    mail.mkdir()
    for n in range(COUNT):
        if n % 50 == 0: run.check()
        folder = mail / f"{n // 1000:03}"
        if n % 1000 == 0: folder.mkdir()
        (folder / f"{n:05}.eml").write_bytes(letter(n, LAST - (COUNT - n) * 900, pool))
    written = time.monotonic() - began
    # Before anything else has the store: it never asks for a new version.
    run.mail("update", "auto", "off")
    if f"added {COUNT}" not in run.mail("import", str(mail)): raise OSError("the mail was not taken in")
    shutil.rmtree(mail, ignore_errors=True)
    if os.path.exists(run.store() + "-wal") and os.path.getsize(run.store() + "-wal"): raise OSError("the store was not closed")
    size = os.path.getsize(run.store())
    # One that a new version made cannot be opened by 0.1.8, so it is only for this call.
    if keeps:
        kept().mkdir(exist_ok=True)
        copy(run, run.store(), kept() / "mail.db.part")
        os.replace(kept() / "mail.db.part", kept() / "mail.db")
        write_json("store.json", {"store": secrets.token_hex(8), "count": COUNT, "size": size, "typed": TYPED})
    say(f"the store: {COUNT} invented messages, {size / 1e6:.0f} MB, made in {time.monotonic() - began:.0f} s ({written:.0f} s to write the messages)")


def settle(run):
    """Lets the version do once what it does with a store that is new to it, such as an index, until it does nothing for a while."""
    began = time.monotonic()
    path = os.path.join(run.home, "heard-daemon")
    with open(path, "wb") as out: p = run.start([os.path.join(run.home, "programs", "mail.exe"), "--store", run.store(), "daemon"], out=out)
    try:
        calm, last = 0, run.used()
        while calm < 8:
            if run.ended.wait(1): raise Stopped(run.why)
            if wait_for(p.process, 0) == 0: raise OSError("the daemon did not stay")
            if time.monotonic() - began > SETTLES: raise OSError("it was not done with the store in time")
            now = run.used()
            ready = b"ready" in pathlib.Path(path).read_bytes()
            calm = calm + 1 if ready and now - last < 0.05 else 0
            last = now
    finally:
        run.end_all()
        wait_for(p.process, 10000)
        close(p.process)
    size = sum(f.stat().st_size for f in pathlib.Path(run.home).glob("mail.db*") if f.is_file())
    say(f"done with the store after {time.monotonic() - began:.0f} s, {size / 1e6:.0f} MB in all")


def sweep(pid, folder):
    """Waits until the program that measures has ended, however that happens, and removes its folder. It touches no other folder."""
    path = pathlib.Path(folder)
    if not is_own(path): return 1
    h = open_process(0x100000, False, pid)
    say("ready")
    if h: wait_for(h, 0xFFFFFFFF)
    for half in kept().glob("*.part"): half.unlink(missing_ok=True)
    return 0 if remove(path) else 1


def is_own(path):
    return path.is_absolute() and re.fullmatch(re.escape(PREFIX) + r"([0-9a-f]{24}|kept)", path.name) is not None and not path.is_symlink() and path.parent == pathlib.Path(tempfile.gettempdir()).resolve()


def remove(path):
    if not is_own(path): return False
    for _ in range(100):
        if not path.exists(): return True
        shutil.rmtree(path, ignore_errors=True)
        time.sleep(0.1)
    return not path.exists()


def measure(which, source):
    """Gives what was measured, and writes it down when it is all there."""
    source = pathlib.Path(source).resolve()
    if not all((source / f).is_file() for f in FILES) or not (source / "fonts").is_dir(): raise NotNow("there is no installed program in that folder")
    about = read_json("store.json")
    whole = about and about["count"] == COUNT and about["typed"] == TYPED and (kept() / "mail.db").is_file() and (kept() / "mail.db").stat().st_size == about["size"]
    if shutil.disk_usage(tempfile.gettempdir()).free < ROOM: raise NotNow("there is too little room on the disk", "for lidt plads p\u00e5 disken")
    locked = may_begin()
    say(f"l\u00e5st: {'ja' if locked else 'nej'}")
    since, began = input_at(), time.monotonic()
    folder = pathlib.Path(tempfile.gettempdir()).resolve() / (PREFIX + (TOKEN or secrets.token_hex(12)))
    # It is there before the folder is, and is not one of those that end with this program.
    sweeper = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--sweep", str(os.getpid()), str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, cwd=tempfile.gettempdir(), creationflags=0x08000000 | 0x200)
    if sweeper.stdout.readline().strip() != b"ready": raise OSError("nobody would clean up")
    folder.mkdir()
    run, desktop, done, out = None, None, False, None
    try:
        run = Run(str(folder))
        threading.Thread(target=run.guard, args=(since, began + MOST, locked), daemon=True).start()
        (folder / "programs" / "fonts").mkdir(parents=True)
        for f in FILES: copy(run, source / f, folder / "programs" / f)
        for f in (source / "fonts").iterdir():
            if f.is_file(): copy(run, f, folder / "programs" / "fonts" / f.name)
        # Nothing stays when the window closes, nothing is told, and no number is put on its button.
        pathlib.Path(run.store() + ".choices").write_bytes(b"stays no\ntelling nothing\nbadge no\nstay-told yes\n")
        version = re.search(r"\d+\.\d+\.\d+", run.mail("--version"))
        version = version[0] if version else "unknown"
        if which == "foer" and version != "0.1.8": raise NotNow("this is not 0.1.8")
        say(f"version {version}")
        pool = words_pool()
        if whole: copy(run, kept() / "mail.db", run.store())
        else: make_store(run, pool, which == "foer")
        settle(run)
        if DESKTOP:
            desktop = create_desktop(DESKTOP, None, None, 0, 0x10000000, None)
            if not desktop: raise OSError("no desktop of its own")
        got, wrong = [], []

        def apart():
            # A thread sees the windows of its own desktop only.
            try:
                if desktop and not use_desktop(desktop): raise OSError("the desktop could not be used")
                for n in range(ROUNDS):
                    r = one_round(run, desktop, n + 1, pool)
                    got.append(r)
                    say(f"round {n + 1}: a key: median {median(r[0]):.0f}, worst {max(r[0]):.0f}. Enter: median {median(r[1]):.0f}, worst {max(r[1]):.0f}. Stood still: " +
                        ", ".join(f"{name} {max(t):.0f}" for name, t in r[2].items()) + " (ms)")
            except BaseException as e: wrong.append(e)
        t = threading.Thread(target=apart)
        t.start()
        while t.is_alive(): t.join(0.2)
        if wrong: raise wrong[0]
        keys, enter = [x for r in got for x in r[0]], [x for r in got for x in r[1]]
        still = [max(max(t) for t in r[2].values()) for r in got]
        say(f"== {version}, {len(got)} rounds")
        say(f"the first that is found after a key: median {median(keys):.0f} ms, p95 {at(keys, .95):.0f} ms, worst {max(keys):.0f} ms ({len(keys)} keys)")
        say(f"the whole page after Enter: median {median(enter):.0f} ms, worst {max(enter):.0f} ms ({len(enter)} times)")
        say(f"the longest that the window stood still in a round: median {median(still):.0f} ms, worst {max(still):.0f} ms")
        for name in got[0][2]: say(f"  {name}: median {median([max(r[2][name]) for r in got]):.0f} ms, worst {max(max(r[2][name]) for r in got):.0f} ms")
        disk = sum(f.stat().st_size for top in (folder, kept()) if top.exists() for f in top.rglob("*") if f.is_file())
        say(f"memory: all its programs together at most {run.seen / 1e6:.0f} MB, {run.own / 1e6:.0f} MB theirs alone. Free at first {run.free / 1e6:.0f} MB, at least {run.least / 1e6:.0f} MB. On the disk at the end {disk / 1e6:.0f} MB")
        say(f"connections out: {run.net}. It took {time.monotonic() - began:.0f} s")
        package = hashlib.sha256()
        for f in FILES: package.update((folder / "programs" / f).read_bytes())
        out = {"time": time.time(), "sum": package.hexdigest(), "version": version, "store": read_json("store.json")["store"] if whole or which == "foer" else "", "keys": len(keys) // len(got), "median": median(keys), "p95": at(keys, .95), "locked": locked, "medians": [median(r[0]) for r in got]}
        run.check()
        done = True
    except Exception:
        # A program that was ended because of the reason to stop says something else.
        if run and run.why: raise Stopped(run.why) from None
        raise
    finally:
        if run:
            if not done: run.end_all()
            run.ended.set()
        if desktop: close_desktop(desktop)
        gone = remove(folder)
        if run: close(run.job)
        say("its folder is gone" if gone else "FAIL: its folder is still there")
    return out


def at(all_, part): return sorted(all_)[min(len(all_) - 1, int(len(all_) * part))]


def begin(words):
    # Else a letter such as \u00e5 is written as this computer likes it when somebody else reads it.
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    if len(words) == 3 and words[0] == "--sweep": return sweep(int(words[1]), words[2])
    if words == ["ryd"]:
        ok = remove(kept())
        say("nothing is left" if ok else "FAIL: something is left")
        return 0 if ok else 1
    if len(words) != 2 or words[0] not in ("foer", "efter"):
        say(__doc__)
        return 64
    which, out, code, reason = words[0], None, 0, ""
    try:
        # What an earlier call said is not true any more.
        (kept() / f"{which}.json").unlink(missing_ok=True)
        out = measure(which, words[1])
        if which == "foer": write_json("foer.json", out)
    except NotNow as e:
        say(f"not now: {e}")
        code, reason = 3, e.reason
    except Stopped as e:
        say(f"stopped: {e}")
        code, reason = 4, {"the computer is used": "pc'en blev brugt", "too little memory is free": "for lidt hukommelse"}.get(str(e), "stoppet undervejs")
    except KeyboardInterrupt:
        say("stopped: by hand")
        code = 4
    except Exception as e:
        # Never a path: only what kind of thing went wrong, and the words of this program.
        say(f"FAIL: {type(e).__name__}" + (f": {e}" if type(e) is OSError and len(e.args) == 1 else ""))
        code = 1
    if which == "foer":
        say("0.1.8 er m\u00e5lt" if code == 0 else f"0.1.8 er IKKE m\u00e5lt ({reason or 'fejl'}). K\u00f8r foer igen, ellers bliver dommen UAFGJORT")
        return code
    old = read_json("foer.json")
    if out: say(f"over 0,3 s (median): {'ja' if out['median'] > SLOW else 'nej'}")
    if old and out:
        say(f"mere end {SLOWER} ms langsommere end 0.1.8 (median): {'ja' if out['median'] - old['median'] > SLOWER else 'nej'}")
    what, why = verdict(old, out)
    if code and reason: why = reason
    # The last line is what counts, so nothing is said after it.
    if what != "UAFGJORT" and not remove(kept()): say("the store is still there, use ryd")
    say(f"DOM: {what} ({why})")
    return code


if __name__ == "__main__": sys.exit(begin(sys.argv[1:]))
