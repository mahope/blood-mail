"""Tries hold.py on a machine that nobody uses: python hold-test.py NEW_FOLDER OLD_FOLDER measure|stops|locked|task

An installed program with invented mail runs beside it all the time, on the usual desktop and with the usual folders. Nothing of it may change.
"""
import ctypes
import hashlib
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hold

NEW, OLD, PART = *(os.path.abspath(x) for x in sys.argv[1:3]), sys.argv[3]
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


def registry():
    """Each value with the key that it is in."""
    out = {}
    for k in KEYS:
        key = ""
        for l in subprocess.run(["reg", "query", k, "/s"], capture_output=True, text=True, errors="replace").stdout.splitlines():
            if l.startswith("HKEY_"): key = l
            elif l.strip(): out[key + " |" + l.strip().split("    ")[0]] = l.strip()
            out.setdefault(key, "")
    return out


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


def left(): return [p for p in os.listdir(tempfile.gettempdir()) if p.startswith(hold.PREFIX) and p != hold.PREFIX + "kept"]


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


def begin(which, folder, change=""):
    """hold.py, and with other numbers where the test needs them."""
    code = f"import sys; sys.path.insert(0, {HERE!r}); import hold; {change}; sys.exit(hold.begin([{which!r}, {folder!r}]))"
    line = [sys.executable, "-I", "-c", code] if change else [sys.executable, "-I", os.path.join(HERE, "hold.py"), which, folder]
    return subprocess.Popen(line, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")


def until(p, word):
    """Reads what it says until this word, and shows that when the word did not come."""
    said = []
    while True:
        l = p.stdout.readline()
        said.append(l)
        if word in l: return
        if not l:
            print("       it ended before that:", said, flush=True)
            return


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
pool = hold.words_pool()
for n in range(50): (few / f"{n}.eml").write_bytes(hold.letter(n, 1798500000 + n, pool))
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
        if name == "the registry":
            # Windows and what comes with it write there all the time. Each change is shown, and none may be about this program.
            changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            for k in changed[:40]: print("       changed:", k[-150:], "|", str(a.get(k))[:120], "->", str(b.get(k))[:120], flush=True)
            ours = [k for k in changed if re.search("mail|blood", f"{k} {a.get(k)} {b.get(k)}", re.I)]
            check(f"{what}: nothing about this program changed in the registry", not ours, f"{len(changed)} other changes")
            continue
        check(f"{what}: {name} did not change", a == b, differ)
    check(f"{what}: the installed one answers", answers())


def last(said): return said.strip().splitlines()[-1] if said.strip() else ""


def stored(): return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in hold.kept().iterdir()} if hold.kept().exists() else {}


aside = os.path.join(tempfile.gettempdir(), "aside")


def put_back():
    """As it was after the first call."""
    hold.remove(hold.kept())
    shutil.copytree(aside, hold.kept())


# 1. As it is meant: before and after. It waits until nobody has used the machine for as long as it wants. Then the same on the desktop that people
# see, with the store that is there, to compare the numbers.
quiet(120)
before = state()
for change in ("hold.QUIET = 120", "hold.QUIET = 120; hold.DESKTOP = None") if PART == "measure" else ():
    for which, folder in (("foer", OLD), ("efter", NEW)):
        name = which + (" on the usual desktop" if "DESKTOP" in change else "")
        with Watch() as seen:
            p = begin(which, folder, change)
            said = p.communicate(timeout=1000)[0]
        print(f"== {name}\n{said}", flush=True)
        check(f"{name}: it measured", p.returncode == 0 and f"{hold.ROUNDS} rounds" in said and "connections out: 0" in said, p.returncode)
        check(f"{name}: its own folder is gone", gone())
        if which == "foer":
            check(f"{name}: the store and the numbers are kept, and nothing else", sorted(stored()) == ["foer.json", "mail.db", "store.json"], sorted(stored()))
            if "DESKTOP" not in change: shutil.copytree(hold.kept(), aside)
        else: check(f"{name}: it says what it means, and nothing is kept", last(said).startswith(("DOM: BLIV (median", "DOM: TILBAGE (median")) and not stored(), last(said))
        if "DESKTOP" in change: check(f"{name}: the test can see a window that comes, and it does here", len(seen.news) > 0, f"{len(seen.news)} windows, {len(seen.fronts)} in front")
        else:
            check(f"{name}: nothing came to the front", seen.fronts == {seen.was}, len(seen.fronts))
            check(f"{name}: no window was seen", not seen.news, len(seen.news))
            same(before, name)
    put_back()


def ends():
    pad.kill()
    installed.kill()
    print("all is well" if not bad else f"{len(bad)} went wrong", flush=True)
    sys.exit(1 if bad else 0)


if PART == "measure": ends()


def run(which, folder, change="", most=1000):
    with Watch() as seen:
        p = begin(which, folder, change)
        said = p.communicate(timeout=most)[0]
    print(f"== {which} {change}\n{said}", flush=True)
    return p.returncode, said, seen


# The same numbers with the computer locked and not, one after the other, twice.
if PART == "locked":
    for n in (1, 2):
        for locked in (False, True):
            if locked:
                U.LockWorkStation()
                time.sleep(5)
                check("the computer is locked", hold.is_locked())
                if not hold.is_locked(): ends()
            quiet(120)
            for which, folder in (("foer", OLD), ("efter", NEW)):
                code, said, _ = run(which, folder, "hold.QUIET = 120")
                check(f"{which}, locked {locked}: it measured, and says so", code == 0 and f"l\u00e5st: {'ja' if locked else 'nej'}" in said, code)
                if which == "foer" and not os.path.exists(aside): shutil.copytree(hold.kept(), aside)
                check(f"{which}, locked {locked}: nothing is left", gone())
                if which == "efter": check(f"locked {locked}: it says what it means", last(said).startswith(("DOM: BLIV (median", "DOM: TILBAGE (median")), last(said))
            put_back()
        if n == 1:
            # Nobody types the password here, so it stays locked. The second time only that is measured.
            break
    ends()

# Started as from another computer: a hidden task in the session of the owner, that is gone afterwards.
if PART == "task":
    import json
    def tasks(): return sorted(set(re.findall(r"blood-mail-hold-\w+", subprocess.run(["schtasks.exe", "/Query", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout)))
    home = pathlib.Path(tempfile.mkdtemp(prefix="placed-"))
    def ask(which, folder, change="", most=1000):
        env = dict(os.environ, HOLD_PROGRAM=folder, HOLD_CHANGE=change)
        with open(os.path.join(HERE, "pc-start-joined.py"), "rb") as f, Watch() as seen:
            r = subprocess.run([sys.executable, "-I", "-X", "utf8", "-", which], stdin=f, capture_output=True, text=True, encoding="utf-8", env=env, timeout=most)
        print(f"== task {which} {change}\n{r.stdout}{r.stderr}", flush=True)
        check(f"task {which} {change}: no window was seen and nothing came to the front", not seen.news and seen.fronts == {seen.was}, f"{len(seen.news)}, {len(seen.fronts)}")
        check(f"task {which} {change}: the task and its folders are gone", not tasks() and not left() and not list(pathlib.Path(tempfile.gettempdir()).glob("blood-mail-hold-*")), tasks())
        return r.returncode, r.stdout
    less = "hold.QUIET = 5; hold.COUNT = 3000"
    quiet(5)
    before = state()
    code, said = ask("foer", OLD, less)
    check("the first call measures", code == 0 and "5 rounds" in said, code)
    code, said = ask("efter", NEW, less)
    check("the second one says what it means", code == 0 and last(said).startswith(("DOM: BLIV (median", "DOM: TILBAGE (median")), last(said))
    same(before, "by a task")
    # Later, when the new version has taken the place of 0.1.8, and that is put aside as the change does it.
    later = home / "Programs"
    shutil.copytree(NEW, later / "Blood Mail")
    shutil.copytree(OLD, later / "Blood Mail 0.1.8 before 0.1.9")
    code, said = ask("foer", str(later / "Blood Mail"), less)
    check("the one that was put aside is measured", code == 0 and "version 0.1.8" in said, code)
    # It is stopped from outside when it takes longer than it may, also when it does not see that itself.
    code, said = ask("foer", OLD, less + "; START_MOST = 25")
    check("it is stopped from outside", code != 0 and gone() and "IKKE" in last(said), last(said))
    # The line is cut, and the program that waits dies with it. The next call finds what it left, and Windows drops the task by itself.
    def cut(change, wait):
        quiet(5)
        env = dict(os.environ, HOLD_PROGRAM=OLD, HOLD_CHANGE=change)
        with open(os.path.join(HERE, "pc-start-joined.py"), "rb") as f:
            p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", "foer"], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
            time.sleep(wait)
            p.kill()
            p.wait()
    mine = lambda: list(pathlib.Path(tempfile.gettempdir()).glob("blood-mail-hold-*"))
    stranger = pathlib.Path(tempfile.gettempdir(), "blood-mail-hold-of-somebody")
    stranger.mkdir()
    cut(less + "; hold.MOST = 60", 25)
    check("cut off: the task and a folder are left, so the test sees them", len(tasks()) == 1 and len(mine()) == 2, f"{tasks()}, {len(mine())}")
    end = time.monotonic() + 90
    while time.monotonic() < end and (left() or programs() != still): time.sleep(1)
    check("cut off: it ends by itself, and its own folder goes", not left() and programs() == still)
    young = subprocess.run([sys.executable, "-I", "-X", "utf8", "-", "ryd"], stdin=open(os.path.join(HERE, "pc-start-joined.py"), "rb"), capture_output=True, env=dict(os.environ, HOLD_PROGRAM=NEW), timeout=200)
    check("cut off: what is young is not touched, because it can be in use", young.returncode == 0 and len(tasks()) == 1 and len(mine()) == 2)
    # The helper wrote its answer in the folder just now, so that is not older than 30 s yet.
    time.sleep(40)
    old = subprocess.run([sys.executable, "-I", "-X", "utf8", "-", "ryd"], stdin=open(os.path.join(HERE, "pc-start-joined.py"), "rb"), capture_output=True, env=dict(os.environ, HOLD_PROGRAM=NEW, HOLD_CHANGE="START_ENDS = 30"), timeout=200)
    check("cut off: ryd removes what is old, and nothing of somebody else", old.returncode == 0 and not tasks() and mine() == [stranger], f"{tasks()}, {len(mine())}")
    stranger.rmdir()
    cut(less + "; hold.MOST = 30; START_ENDS = 100", 20)
    check("cut off once more", len(tasks()) == 1)
    end = time.monotonic() + 400
    while time.monotonic() < end and tasks(): time.sleep(5)
    check("cut off: Windows removes the task by itself", not tasks(), f"{time.monotonic() - end + 400:.0f} s")
    code, said = ask("ryd", NEW, "START_ENDS = 30")
    check("ryd leaves nothing", code == 0 and not mine() and not hold.kept().exists())
    same(before, "by a task, at the end")
    ends()

# 2. What it says when the numbers are others.
NONE = "DOM: UAFGJORT"
one = {"version": "0.1.8", "store": "a", "keys": 36, "median": 150, "medians": [1] * 5, "locked": False, "time": 1000.0, "sum": "a"}
for what, other in (("TILBAGE", {"median": 301}), ("BLIV", {"median": 300}), ("BLIV", {"median": 249}), ("UAFGJORT", {"median": 900, "medians": [1] * 4}), ("UAFGJORT", {"median": 900, "store": "b"}), ("UAFGJORT", {"median": 900, "keys": 35})):
    check(f"{other}: {what}", hold.verdict(one, {**one, "version": "0.1.9", "sum": "b", "time": 1000.0 + hold.OLDEST, **other})[0] == what)
check("350 after 250 stays, and 351 does not", [hold.verdict({**one, "median": 250}, {**one, "version": "0.1.9", "sum": "b", "time": 1000.0 + hold.OLDEST, "median": m})[0] for m in (350, 351)] == ["BLIV", "TILBAGE"])
check("locked the one time only says nothing", hold.verdict(one, {**one, "version": "0.1.9", "sum": "b", "time": 1000.0 + hold.OLDEST, "median": 900, "locked": True})[0] == "UAFGJORT")
late = {**one, "version": "0.1.9", "sum": "b", "median": 900}
check("numbers that are too old, from the future or without a time say nothing", all(hold.verdict(a, b)[0] == "UAFGJORT" for a, b in ((one, {**late, "time": 1001.0 + hold.OLDEST}), (one, {**late, "time": 999.0}), ({k: v for k, v in one.items() if k != "time"}, late))))
check("two times the same package says nothing", hold.verdict(one, {**late, "sum": "a"})[0] == "UAFGJORT")
check("one that is missing says nothing", hold.verdict(None, late)[0] == hold.verdict(one, None)[0] == "UAFGJORT")

# 3. Somebody moves the mouse, early and late.
FAST = "hold.QUIET = 5; hold.COUNT = 3000"
quiet(5)
p = begin("foer", OLD, FAST)
said = p.communicate(timeout=800)[0]
print(said, flush=True)
check("a first call with less mail", last(said) == "0.1.8 er m\u00e5lt" and p.returncode == 0)
shutil.copytree(hold.kept(), aside)
was = stored()
for which, folder, name, word, after in (("efter", NEW, "while it gets ready", "version", 4), ("efter", NEW, "while it measures", "round 1", 12), ("foer", OLD, "while the first is measured", "round 1", 12)):
    quiet(5)
    before = state()
    p = begin(which, folder, FAST)
    until(p, word)
    time.sleep(after)
    check(f"{name}: it still runs", p.poll() is None)
    t = time.monotonic()
    check(f"{name}: the mouse moved", move() == 1 and hold.unused() < 1)
    while programs() != still and time.monotonic() - t < 20: pass
    check(f"{name}: its programs are gone", programs() == still, f"{time.monotonic() - t:.1f} s")
    said = p.communicate(timeout=60)[0]
    check(f"{name}: it stopped because of that", p.returncode == 4 and "the computer is used" in said, f"{time.monotonic() - t:.1f} s, {p.returncode}")
    if which == "efter": check(f"{name}: it says nothing about the version, and what the first call kept is still there", last(said).startswith(NONE) and stored() == was, last(said))
    else: check(f"{name}: the numbers are gone, and the store is not", "IKKE" in last(said) and {k: v for k, v in was.items() if k != "foer.json"} == stored(), last(said))
    check(f"{name}: nothing is left", gone())
    same(before, name)
p = begin("efter", NEW, FAST + "; hold.may_begin = lambda: None; hold.Run.check = hold.Run.stop")
said = p.communicate(timeout=60)[0]
check("without the numbers of the first, and when it cannot run, it says nothing", last(said).startswith(NONE) and gone(), last(said))
put_back()
move()
p = begin("efter", NEW, "hold.COUNT = 3000")
said = p.communicate(timeout=60)[0]
check("just after somebody used it, it does not begin", said.startswith("not now: the computer was used") and p.returncode == 3 and last(said).startswith(NONE) and not left())

# 4. It is ended in the hardest way.
quiet(5)
p = begin("efter", NEW, FAST)
until(p, "done with the store")
time.sleep(15)
check("it has programs and a folder before it is ended", len(programs()) > len(still) and len(left()) == 1)
p.kill()
t = time.monotonic()
check("ended the hardest way: nothing is left", gone(20), f"{time.monotonic() - t:.1f} s")
check("ended the hardest way: the installed one answers", answers())
check("ended the hardest way: what the first call kept is still there", stored() == was)

# 5. It takes too long, a program goes wrong, there is no program, it is the wrong one, and there are too few rounds.
p = begin("efter", NEW, FAST + "; hold.MOST = 40")
t = time.monotonic()
said = p.communicate(timeout=120)[0]
check("too long: it stops", p.returncode == 4 and "too long" in said and last(said).startswith(NONE), f"{time.monotonic() - t:.0f} s")
check("too long: nothing is left", gone())
time.sleep(10)
p = begin("efter", NEW, FAST)
until(p, "done with the store")
time.sleep(12)
for name, pid in programs():
    if (name, pid) not in still: subprocess.run(["taskkill", "/f", "/pid", pid], capture_output=True)
said = p.communicate(timeout=300)[0]
check("its program ends: it says that it failed, and nothing about the version", p.returncode == 1 and last(said).startswith(NONE), said[-300:])
check("its program ends: nothing is left", gone())
p = begin("efter", NEW, FAST + "; hold.ROUNDS = 1; hold.SLOW = 0; hold.SLOWER = -9999")
said = p.communicate(timeout=600)[0]
check("one round is too few, however slow", p.returncode == 0 and last(said).startswith(NONE) and gone(), last(said))
p = begin("efter", NEW, FAST + "; hold.MEMORY = 10**13")
said = p.communicate(timeout=60)[0]
check("too little memory: it does not begin", p.returncode == 3 and "of the memory is free" in said and last(said) == NONE + " (for lidt hukommelse)" and gone(), last(said))
p = begin("efter", NEW, FAST + "; hold.LEAST_MEMORY = 10**13")
said = p.communicate(timeout=60)[0]
check("too little memory while it runs: it stops", p.returncode == 4 and "too little memory" in said and last(said) == NONE + " (for lidt hukommelse)" and gone(), last(said))
p = begin("foer", OLD, FAST + "; hold.MEMORY = 10**13")
check("too little memory for the first call: it does not begin", "IKKE m\u00e5lt (for lidt hukommelse)" in p.communicate(timeout=60)[0] and p.returncode == 3 and gone())
put_back()
p = begin("foer", NEW, FAST)
said = p.communicate(timeout=60)[0]
check("the first call takes only 0.1.8", p.returncode == 3 and "this is not 0.1.8" in said and gone())
p = begin("efter", tempfile.gettempdir())
said = p.communicate(timeout=60)[0]
check("no program there: it does not begin", said.startswith("not now: there is no installed") and p.returncode == 3 and last(said).startswith(NONE) and not left())
check("ryd removes what was kept, and only that", subprocess.run([sys.executable, "-I", os.path.join(HERE, "hold.py"), "ryd"]).returncode == 0 and not hold.kept().exists() and os.path.exists(aside))
time.sleep(10)
p = begin("efter", NEW, FAST)
said = p.communicate(timeout=700)[0]
check("without the first call it measures the new one alone, and says nothing about it", p.returncode == 0 and "5 rounds" in said and last(said).startswith(NONE) and gone() and not hold.kept().exists(), last(said))
shutil.rmtree(aside)

# 6. The look at the network finds what it is for.
own = socket.socket()
own.bind(("127.0.0.1", 0))
own.listen()
check("one that only this computer reaches is not", hold.far({os.getpid()}) == 0)
wide = socket.socket()
wide.bind(("0.0.0.0", 0))
wide.listen()
check("one that listens to everybody is found", hold.far({os.getpid()}) == 1)
wide.close()
own.close()
me = socket.create_connection(("1.1.1.1", 443), 10)
check("a connection out is found", hold.far({os.getpid()}) == 1)
me.close()

# 7. Traces that Windows itself makes.
r = subprocess.run(["reg", "query", "HKCU", "/s", "/f", hold.PREFIX], capture_output=True, text=True, errors="replace").stdout
print("where Windows itself wrote the name of the folder:", re.findall(r"^HKEY\S.*$", r, re.M)[:8], flush=True)

# 8. A locked computer, when it may not. Not every machine can be locked, and then this is not shown.
U.LockWorkStation()
time.sleep(5)
if hold.is_locked():
    p = begin("foer", OLD, FAST + "; hold.LOCKED = False")
    check("locked, when it may not: it does not begin", "locked" in p.communicate(timeout=60)[0] and p.returncode == 3)
else: print("this machine cannot be locked, so that was not tried", flush=True)
ends()
