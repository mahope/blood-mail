"""Measures on Windows for how long the window of the program does not answer while somebody rolls and new mail comes.

    python -I hold.py FOLDER            the folder with mail.exe, mail-app.exe and fonts, as it was installed

It copies the programs to a folder of its own, makes invented mail there, and starts the copy on a desktop of its own that is never shown. So the
window is not seen, cannot come to the front and does not get what is typed. It begins only when nobody has used the computer for a while, and ends
at once when somebody does. It prints only numbers. It ends with 0 when it measured, 3 when it would not begin, 4 when it was stopped, 1 when
something went wrong.
"""
import ctypes
import os
import pathlib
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
COUNT, QUIET, MOST = 3000, 120, 600
# How often the window is asked, and what counts as late, in ms.
EACH, LATE = 20, 100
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
class NotNow(Exception): pass


def say(*words): print(*words, flush=True)


def input_at():
    i = INPUT(ctypes.sizeof(INPUT))
    if not last_input(ctypes.byref(i)): raise Stopped("nobody can say when the computer was used")
    return i.time


def unused(): return ((ticks() - input_at()) & 0xFFFFFFFF) / 1000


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
    if is_locked(): raise NotNow("the computer is locked")
    if unused() < QUIET: raise NotNow(f"the computer was used {unused():.0f} s ago")
    state = ctypes.c_int()
    # 5 is that nothing is in the way. The others are a film, a game, a talk and the like.
    if at_ease(ctypes.byref(state)) != 0 or state.value not in (5, 6): raise NotNow(f"something fills the screen or wants quiet ({state.value})")
    busy = in_use()
    if busy > BUSY: raise NotNow(f"{busy:.0f} % of the processor is used")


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
        self.home, self.ended, self.why, self.net = folder, threading.Event(), "", 0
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

    def guard(self, since, until):
        """Ends it when somebody uses the computer, when it takes too long, and when one of the programs wants out on the network."""
        n = 0
        while not self.ended.is_set():
            try:
                if input_at() != since: return self.stop("the computer is used")
                if time.monotonic() > until: return self.stop("it took too long")
                n += 1
                if n % 5 == 0:
                    if is_locked(): return self.stop("the computer is locked")
                    self.net = far(self.pids())
                    if self.net: return self.stop(f"{self.net} connections went out")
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

    def store(self): return os.path.join(self.home, "mail.db")


def letter(n, second):
    """An invented message. One in four has `faktura`, so that a search finds many."""
    words = "anchor report meeting next week garden window letter table river stone paper music train summer bridge lamp".split()
    r = n * 7919 + 13
    text = " ".join(words[(r >> i % 13) % len(words)] + (f"{(r * (i + 3)) % 9973}" if i % 9 == 0 else "") for i in range(60 + r % 340))
    subject = ("faktura " if n % 4 == 0 else "") + " ".join(words[(r // d) % len(words)] for d in (1, 17, 289))
    when = time.strftime("%d Dec 2026 %H:%M:%S +0000", time.gmtime(second))
    return f"From: Person {n % 211} <person{n % 211}@example.test>\r\nTo: Ida <ida@example.com>\r\nSubject: {subject} {n}\r\nDate: {when}\r\nMessage-ID: <{n}@example.test>\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{text}\r\n".encode()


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


def at(all_, part): return sorted(all_)[min(len(all_) - 1, int(len(all_) * part))]


def tell(name, took):
    if not took: return say(f"{name}: no answer began in this part")
    say(f"{name}: p50 {at(took, .5):.1f} ms, p99 {at(took, .99):.1f} ms, longest {max(took):.0f} ms, over {LATE} ms {sum(t > LATE for t in took)} of {len(took)} times, over 1 s {sum(t > 1000 for t in took)} times")


def measure(run, desktop):
    where = f"winsta0\\{DESKTOP}" if desktop else "winsta0\\default"
    p = run.start([os.path.join(run.home, "programs", "mail-app.exe"), run.store()], where)
    asked, wrong = {"all": []}, []
    try:
        window, end = None, time.monotonic() + 60
        while window is None:
            run.check()
            if time.monotonic() > end or wait_for(p.process, 0) == 0: raise OSError("the program has no window")
            window = window_of(p.pid)
            time.sleep(0.05)
        thread = threading.Thread(target=ask, args=(run, window, asked, desktop, wrong), daemon=True)
        thread.start()

        def rest(seconds):
            if run.ended.wait(seconds): raise Stopped(run.why)

        def key(how):
            """The arrow down: pressed, still held as Windows says it again and again, or let go."""
            post(window, 0x101 if how == "up" else 0x100, 40, {"down": 0x01500001, "held": 0x41500001, "up": 0xC1500001}[how])

        def roll(times_, each):
            for n in range(times_):
                key("held" if n else "down")
                rest(each)
            key("up")

        def wheel(times_):
            r = w.RECT()
            get_rect(window, ctypes.byref(r))
            x, y = r.left + 420, (r.top + r.bottom) // 2
            for _ in range(times_):
                post(window, 0x20A, (-120 & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
                rest(0.033)

        new = [0]

        def comes(each, times_, holds=False):
            """Twelve times one new message, and keys while it comes."""
            stop, bad = threading.Event(), []
            def bring():
                try:
                    for _ in range(12):
                        n = COUNT + new[0]
                        new[0] += 1
                        f = os.path.join(run.home, "new.eml")
                        pathlib.Path(f).write_bytes(letter(n, 1798600000 + n))
                        if "added 1" not in run.mail("import", f, "--unread"): raise OSError("no new mail")
                        if run.ended.wait(0.4): return
                except Exception as e: bad.append(e)
                finally: stop.set()
            t = threading.Thread(target=bring, daemon=True)
            t.start()
            n = 0
            while not stop.is_set() or n < times_:
                if times_:
                    key("held" if n and holds else "down")
                    if not holds: key("up")
                    n += 1
                rest(each or 0.1)
            if holds: key("up")
            t.join(30)
            if bad: raise bad[0]
            return n

        parts = []

        def part(name, does):
            began = time.perf_counter()
            more = does()
            # What was asked for is not done before the window has answered again.
            got = ctypes.c_size_t()
            send(window, 0, 0, 0, 0, 30000, ctypes.byref(got))
            parts.append((name + (f" ({more} keys)" if more else ""), began, time.perf_counter()))
            rest(2)

        rest(5)
        part("at rest", lambda: rest(5))
        part("a key held down, 30 a second", lambda: roll(240, 0.033))
        part("the wheel", lambda: wheel(150))
        part("a key held down, and new mail comes", lambda: comes(0.033, 240, True))
        part("a key 7 times a second, and new mail comes", lambda: comes(0.15, 40))
        part("nobody touches it, and new mail comes", lambda: comes(0, 0))
        asked["done"] = True
        thread.join(15)
        if wrong or thread.is_alive() or wait_for(p.process, 0) == 0: raise OSError("the window was not asked")
        run.check()
        for name, a, b in parts: tell(name, [t for s, t in asked["all"] if a <= s < b])
        long = sorted((t for _, t in asked["all"]), reverse=True)[:5]
        say("the five longest: " + ", ".join(f"{t:.0f}" for t in long) + " ms")
    finally:
        asked["done"] = True
        end_job(run.job, 0)
        wait_for(p.process, 10000)
        close(p.process)


def sweep(pid, folder):
    """Waits until the program that measures has ended, however that happens, and removes its folder. It touches no other folder."""
    path = pathlib.Path(folder)
    if not is_own(path): return 1
    h = open_process(0x100000, False, pid)
    say("ready")
    if h: wait_for(h, 0xFFFFFFFF)
    return 0 if remove(path) else 1


def is_own(path):
    return path.is_absolute() and re.fullmatch(re.escape(PREFIX) + r"[0-9a-f]{24}", path.name) is not None and not path.is_symlink() and path.parent == pathlib.Path(tempfile.gettempdir()).resolve()


def remove(path):
    for _ in range(100):
        if not path.exists(): return True
        shutil.rmtree(path, ignore_errors=True)
        time.sleep(0.1)
    return not path.exists()


def main(source):
    source = pathlib.Path(source).resolve()
    if not all((source / f).is_file() for f in FILES) or not (source / "fonts").is_dir(): raise NotNow("there is no installed program in that folder")
    may_begin()
    since, began = input_at(), time.monotonic()
    folder = pathlib.Path(tempfile.gettempdir()).resolve() / (PREFIX + secrets.token_hex(12))
    # It is there before the folder is, and is not one of those that end with this program.
    sweeper = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--sweep", str(os.getpid()), str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, cwd=tempfile.gettempdir(), creationflags=0x08000000 | 0x200)
    if sweeper.stdout.readline().strip() != b"ready": raise OSError("nobody would clean up")
    folder.mkdir()
    run, desktop, done = None, None, False
    try:
        run = Run(str(folder))
        threading.Thread(target=run.guard, args=(since, began + MOST), daemon=True).start()
        (folder / "programs").mkdir()
        for f in FILES: shutil.copyfile(source / f, folder / "programs" / f)
        (folder / "programs" / "fonts").mkdir()
        for f in (source / "fonts").iterdir():
            if f.is_file(): shutil.copyfile(f, folder / "programs" / "fonts" / f.name)
        run.check()
        # Nothing stays when the window closes, nothing is told, and no number is put on its button.
        pathlib.Path(run.store() + ".choices").write_bytes(b"stays no\ntelling nothing\nbadge no\nstay-told yes\n")
        version = re.search(r"\d+\.\d+\.\d+", run.mail("--version"))
        # Before anything else has the store: it never asks for a new version.
        run.mail("update", "auto", "off")
        mail = folder / "mail"
        mail.mkdir()
        for n in range(COUNT):
            if n % 50 == 0: run.check()
            (mail / f"{n:05}.eml").write_bytes(letter(n, 1798600000 - (COUNT - n) * 400))
        if f"added {COUNT}" not in run.mail("import", str(mail)): raise OSError("the mail was not taken in")
        say(f"version {version[0] if version else 'unknown'}, {COUNT} invented messages, ready after {time.monotonic() - began:.0f} s")
        if DESKTOP:
            desktop = create_desktop(DESKTOP, None, None, 0, 0x10000000, None)
            if not desktop: raise OSError("no desktop of its own")
        wrong = []

        def apart():
            # A thread sees the windows of its own desktop only.
            try:
                if desktop and not use_desktop(desktop): raise OSError("the desktop could not be used")
                measure(run, desktop)
            except BaseException as e: wrong.append(e)
        t = threading.Thread(target=apart)
        t.start()
        while t.is_alive(): t.join(0.2)
        if wrong: raise wrong[0]
        say(f"connections out: {run.net}. It took {time.monotonic() - began:.0f} s")
        done = True
    except Exception:
        # A program that was ended because of the reason to stop says something else.
        if run and run.why: raise Stopped(run.why) from None
        raise
    finally:
        if run:
            if not done: end_job(run.job, 1)
            run.ended.set()
        if desktop: close_desktop(desktop)
        gone = remove(folder)
        if run: close(run.job)
        say("its folder is gone" if gone else "FAIL: its folder is still there")


def begin(words):
    try:
        if len(words) == 3 and words[0] == "--sweep": return sweep(int(words[1]), words[2])
        if len(words) != 1:
            say(__doc__)
            return 1
        main(words[0])
        return 0
    except NotNow as e:
        say(f"not now: {e}")
        return 3
    except Stopped as e:
        say(f"stopped: {e}")
        return 4
    except KeyboardInterrupt:
        say("stopped: by hand")
        return 4
    except Exception as e:
        # Never a path: only what kind of thing went wrong, and the words of this program.
        say(f"FAIL: {type(e).__name__}" + (f": {e}" if type(e) is OSError and len(e.args) == 1 else ""))
        return 1


if __name__ == "__main__": sys.exit(begin(sys.argv[1:]))
