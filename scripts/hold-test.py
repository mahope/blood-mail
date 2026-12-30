"""Tries hold.py on a machine that nobody uses: python hold-test.py FOLDER OTHER_FOLDER

An installed program with invented mail runs beside it all the time, on the usual desktop and with the usual folders. Nothing of it may change.
"""
import ctypes
import hashlib
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hold

NEW, OLD = (os.path.abspath(x) for x in sys.argv[1:3])
U = hold.U
front = hold.api(U, "GetForegroundWindow", ctypes.c_void_p)
bad = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what + (f" ({more})" if more != "" else ""), flush=True)
    if not ok: bad.append(what)


def files():
    out = {}
    for top in (os.path.join(os.environ["LOCALAPPDATA"], "mail"), os.path.join(os.environ["APPDATA"], "mail"), NEW):
        for d, _, names in os.walk(top):
            for n in names:
                p = os.path.join(d, n)
                try: out[p] = (hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest(), os.stat(p).st_mtime_ns)
                except OSError: out[p] = "in use"
    return out


KEYS = [r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved", r"HKCU\Software\Classes",
    r"HKCU\Software\RegisteredApplications", r"HKCU\Software\Microsoft\Windows\Shell\Associations", r"HKCU\Control Panel\NotifyIconSettings",
    r"HKCU\Software\Microsoft\Windows\CurrentVersion\Notifications"]


def registry(): return {k: subprocess.run(["reg", "query", k, "/s"], capture_output=True).stdout for k in KEYS}


def links():
    out = set()
    for top in (os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu"), os.path.join(os.environ["USERPROFILE"], "Desktop"), os.path.join(os.environ["PROGRAMDATA"], "Microsoft", "Windows", "Start Menu")):
        for d, _, names in os.walk(top): out |= {os.path.join(d, n) for n in names}
    return out


def tops():
    """Every window that can be seen on the usual desktop, and whose it is."""
    out = set()
    def one(h, _):
        if hold.is_visible(h):
            o = hold.w.DWORD()
            hold.owner_of(h, ctypes.byref(o))
            out.add((h, o.value))
        return True
    hold.enum_windows(hold.CALL(one), 0)
    return out


def programs():
    t = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace").stdout
    return sorted(re.findall(r'^"(mail(?:-app)?\.exe)","(\d+)"', t, re.M))


def left(): return [p for p in os.listdir(tempfile.gettempdir()) if p.startswith(hold.PREFIX)]


class Watch:
    """What comes to the front and which windows are seen while something runs."""
    def __enter__(self):
        self.was, self.tops, self.fronts, self.news, self.going = front(), tops(), set(), set(), True
        def look():
            while self.going:
                self.fronts.add(front())
                self.news |= tops() - self.tops
                time.sleep(0.02)
        self.t = threading.Thread(target=look, daemon=True)
        self.t.start()
        return self

    def __exit__(self, *_):
        self.going = False
        self.t.join()


def begin(folder, change=""):
    """hold.py, and with other numbers where the test needs them."""
    code = f"import sys; sys.path.insert(0, {HERE!r}); import hold; {change}; sys.exit(hold.begin([{folder!r}]))"
    line = [sys.executable, "-I", "-c", code] if change else [sys.executable, "-I", os.path.join(HERE, "hold.py"), folder]
    return subprocess.Popen(line, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")


def until(p, word):
    """Reads what it says until this word."""
    while True:
        l = p.stdout.readline()
        if word in l or not l: return


def gone(most=10):
    end = time.monotonic() + most
    while time.monotonic() < end and (left() or programs() != still): time.sleep(0.1)
    return not left() and programs() == still


def move():
    class MOUSE(ctypes.Structure): _fields_ = [("type", ctypes.c_uint32), ("p", ctypes.c_uint32), ("x", ctypes.c_int32), ("y", ctypes.c_int32), ("d", ctypes.c_uint32), ("f", ctypes.c_uint32), ("t", ctypes.c_uint32), ("e", ctypes.c_uint64)]
    m = MOUSE(type=0, x=3, y=3, f=1)
    return U.SendInput(1, ctypes.byref(m), ctypes.sizeof(m))


def quiet(seconds): time.sleep(max(0, seconds + 1 - hold.unused()))


mode, mine = ctypes.c_int(), hold.w.DWORD()
hold.at_ease(ctypes.byref(mode))
hold.session_of(os.getpid(), ctypes.byref(mine))
print(f"unused for {hold.unused():.0f} s, locked {hold.is_locked()}, busy {hold.in_use():.0f} %, state {mode.value}, session {mine.value}, console {hold.console()}", flush=True)

# The installed one, with some mail, and with the key and the folders that it always has.
few = pathlib.Path(tempfile.mkdtemp(prefix="few-"))
for n in range(50): (few / f"{n}.eml").write_bytes(hold.letter(n, 1798500000 + n))
for words in (["import", str(few)], ["update", "auto", "off"]): check("the usual store takes " + words[0], subprocess.run([os.path.join(NEW, "mail.exe"), *words], capture_output=True).returncode == 0)
check("the usual store is where the test looks", any(p.endswith("mail.db") for p in files()), len(files()))
installed = subprocess.Popen([os.path.join(NEW, "mail-app.exe")])
time.sleep(25)
still = programs()
check("the installed one runs", installed.poll() is None and len(still) > 0, len(still))
window = hold.window_of(installed.pid)
check("and has a window", window is not None)
# Another program is in front, as when somebody has something open.
pad = subprocess.Popen(["notepad.exe"])
time.sleep(5)


def answers():
    got = ctypes.c_size_t()
    return installed.poll() is None and bool(hold.send(window, 0, 0, 0, 0, 2000, ctypes.byref(got)))


def state(): return files(), registry(), links(), programs(), hold.window_of(installed.pid)


def same(before, what):
    for name, a, b in zip(["its files", "the registry", "the shortcuts", "the programs that run", "its window"], before, state()):
        differ = [os.path.basename(k) for k in set(a) | set(b) if a.get(k) != b.get(k)][:8] if isinstance(a, dict) and a != b else ""
        check(f"{what}: {name} did not change", a == b, differ)
    check(f"{what}: the installed one answers", answers())


# 1. As it is meant, with both versions. The first waits until nobody has used the machine for as long as it wants.
quiet(hold.QUIET)
before = state()
for name, folder in (("0.1.9", NEW), ("0.1.8", OLD), ("0.1.9 again", NEW)):
    with Watch() as seen:
        p = begin(folder)
        said = p.communicate(timeout=700)[0]
    print(f"== {name}\n{said}", flush=True)
    check(f"{name}: it measured", p.returncode == 0 and "the five longest" in said and "connections out: 0" in said, p.returncode)
    check(f"{name}: nothing came to the front", seen.fronts == {seen.was}, len(seen.fronts))
    check(f"{name}: no window was seen", not seen.news, len(seen.news))
    check(f"{name}: nothing is left", gone())
    same(before, name)

# 2. The same on the desktop that people see, to compare the numbers.
with Watch() as seen:
    p = begin(NEW, "hold.DESKTOP = None")
    said = p.communicate(timeout=700)[0]
print(f"== 0.1.9 on the usual desktop\n{said}", flush=True)
check("on the usual desktop it measured", p.returncode == 0, p.returncode)
check("the test can see a window that comes, and it does here", len(seen.news) > 0, f"{len(seen.news)} windows, {len(seen.fronts)} in front")
check("on the usual desktop: nothing is left", gone())

# 3. Somebody moves the mouse, early and late.
for name, word, after in (("while the mail is made", "", 9), ("while it measures", "ready after", 15)):
    quiet(5)
    before = state()
    p = begin(NEW, "hold.QUIET = 5")
    if word: until(p, word)
    time.sleep(after)
    check(f"{name}: it still runs", p.poll() is None)
    t = time.monotonic()
    check(f"{name}: the mouse moved", move() == 1 and hold.unused() < 1)
    while programs() != still and time.monotonic() - t < 20: pass
    check(f"{name}: its programs are gone", programs() == still, f"{time.monotonic() - t:.1f} s")
    said = p.communicate(timeout=60)[0]
    check(f"{name}: it stopped because of that", p.returncode == 4 and "the computer is used" in said and "longest" not in said, f"{time.monotonic() - t:.1f} s, {p.returncode}")
    check(f"{name}: nothing is left", gone())
    same(before, name)
move()
p = begin(NEW)
check("just after somebody used it, it does not begin", p.communicate(timeout=60)[0].startswith("not now: the computer was used") and p.returncode == 3 and not left())

# 4. It is ended in the hardest way.
quiet(5)
p = begin(NEW, "hold.QUIET = 5")
until(p, "ready after")
time.sleep(15)
check("it has programs and a folder before it is ended", len(programs()) > len(still) and len(left()) == 1)
p.kill()
t = time.monotonic()
check("ended the hardest way: nothing is left", gone(), f"{time.monotonic() - t:.1f} s")
check("ended the hardest way: the installed one answers", answers())

# 5. It takes too long, a program goes wrong, and there is no program.
p = begin(NEW, "hold.QUIET = 5; hold.MOST = 40")
t = time.monotonic()
said = p.communicate(timeout=120)[0]
check("too long: it stops", p.returncode == 4 and "too long" in said, f"{time.monotonic() - t:.0f} s")
check("too long: nothing is left", gone())
p = begin(NEW, "hold.QUIET = 5")
until(p, "ready after")
time.sleep(12)
for name, pid in programs():
    if (name, pid) not in still: subprocess.run(["taskkill", "/f", "/pid", pid], capture_output=True)
said = p.communicate(timeout=300)[0]
check("its program ends: it says that it failed, and no numbers", p.returncode == 1 and "longest" not in said, p.returncode)
check("its program ends: nothing is left", gone())
p = begin(tempfile.gettempdir())
check("no program there: it does not begin", p.communicate(timeout=60)[0].startswith("not now: there is no installed") and p.returncode == 3 and not left())

# 6. The look at the network finds what it is for.
me = socket.create_connection(("1.1.1.1", 443), 10)
check("a connection out is found", hold.far({os.getpid()}) == 1)
me.close()
own = socket.socket()
own.bind(("127.0.0.1", 0))
own.listen()
check("one that only this computer reaches is not", hold.far({os.getpid()}) == 0)
wide = socket.socket()
wide.bind(("0.0.0.0", 0))
wide.listen()
check("one that listens to everybody is found", hold.far({os.getpid()}) == 1)

# 7. Traces that Windows itself makes.
r = subprocess.run(["reg", "query", "HKCU", "/s", "/f", hold.PREFIX], capture_output=True, text=True, errors="replace").stdout
print("where Windows itself wrote the name of the folder:", re.findall(r"^HKEY\S.*$", r, re.M)[:8], flush=True)

# 8. A locked computer. Not every machine can be locked, and then this is not shown.
U.LockWorkStation()
time.sleep(5)
if hold.is_locked():
    p = begin(NEW, "hold.QUIET = 5")
    check("locked: it does not begin", "locked" in p.communicate(timeout=60)[0] and p.returncode == 3)
else: print("this machine cannot be locked, so that was not tried", flush=True)

pad.kill()
installed.kill()
print("all is well" if not bad else f"{len(bad)} went wrong", flush=True)
sys.exit(1 if bad else 0)
