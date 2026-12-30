# Puts a new version in place of an installed 0.1.3 on Windows by hand, and takes it back.
#
#     python -I -X utf8 - see < swap.py                          what runs, what waits to be sent, and how long the computer has not been used
#     python -I -X utf8 - close < swap.py                        closes the window as its owner does, when nobody uses the computer
#     python -I -X utf8 - count < swap.py                        what is in the store
#     python -I -X utf8 - in FILE SHA256 VERSION COPY < swap.py  FILE is the archive, COPY the name of a folder that copy.py made
#     python -I -X utf8 - back COPY [anyway] < swap.py           also ends an `in` or a `back` that was cut off
#     python -I -X utf8 - open < swap.py                         opens the window again, when `close` closed it
#
# Only numbers, times, versions and fixed words are written: no mail, subjects, addresses, names or paths. Nothing is ever ended by force but the
# one command that `in` starts itself. While the program runs, it is asked through its own command line, and that is never started for a store that
# nobody has: then the file is read, without a lock and without being able to write. What is done is noted in a small file before each step, so
# `back` can go on from any of them. The passwords are never read or changed.
import ctypes, datetime, hashlib, json, msvcrt, os, pathlib, re, shutil, sqlite3, subprocess, sys, tarfile, threading, time, winreg
from ctypes import wintypes as w

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
STORE = HOME / "mail" / "mail.db"
PROGRAMS = HOME / "Programs"
PROGRAM = PROGRAMS / "Blood Mail"
COPIES = HOME / "blood-mail-backup"
WORK = HOME / "blood-mail-swap"
NOTE = WORK / "swap.json"
LEFT = WORK / "left.json"
BACK = STORE.parent / "mail.db.putting-back"
IDLE = 15 * 60  # seconds without a key or the mouse
CLOSING = 60  # seconds to close in
SPARE = 15_000_000_000  # bytes that stay free while the store is changed. Going back needs one more copy of it
MEMORY = 1_500_000_000  # the most that the new version may use while it changes the store
CHANGING = 45 * 60  # seconds for that
PART = 4 << 20
START = time.monotonic()
VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")
# What the owner can have done without losing it when the store from before is put back: it only reads, or the server has it.
KEPT_ELSEWHERE = {"archive", "label", "mark", "move", "move-to-bin", "put-back", "sync", "status", "search", "read", "check-update", "update-status", "agent-changes", "list-providers", "read-request", "copy-markdown", "find-people", "read-draft",
                  "get-attachment", "get-html", "get-signature-picture", "read-thread", "read-time", "show-signature", "begin-backup", "end-backup", "fetch-signature-pictures", "try-account", "dismiss-notice", "suggest-search", "keep-search", "forget-searches",
                  "fetch-message-pictures", "get-message-pictures"}


class Stop(Exception): pass


def say(name, answer): print(f"{name}: {answer}", flush=True)
def since(): return f"{time.monotonic() - START:.0f} s"
def yes(x): return "yes" if x else "NO"
def gb(n): return f"{n / 1e9:.2f} GB"


# This part is also sent to the owner's own session.
SHARED = r'''
import ctypes, json, os, subprocess, sys, time
from ctypes import wintypes as w
K = ctypes.WinDLL("kernel32", use_last_error=True)
U = ctypes.WinDLL("user32", use_last_error=True)
K.CreateToolhelp32Snapshot.restype = w.HANDLE
K.OpenProcess.restype = w.HANDLE
K.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
K.CloseHandle.argtypes = (w.HANDLE,)
K.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))


class Entry(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("base", w.LONG), ("flags", w.DWORD), ("name", w.WCHAR * 260)]


K.Process32FirstW.argtypes = K.Process32NextW.argtypes = (w.HANDLE, ctypes.POINTER(Entry))


def path_of(pid):
    h = K.OpenProcess(0x1000, False, pid)
    if not h: return None
    try:
        n, room = w.DWORD(32768), ctypes.create_unicode_buffer(32768)
        return room.value if K.QueryFullProcessImageNameW(h, 0, room, ctypes.byref(n)) else None
    finally: K.CloseHandle(h)


def processes(folder):
    """The numbers of our windows and of our other programs, and how many with the same names are not ours or cannot be seen."""
    start = os.path.normcase(os.path.realpath(folder)) + os.sep
    apps, mails, others, me = [], [], 0, False
    h = K.CreateToolhelp32Snapshot(2, 0)
    e = Entry()
    e.size = ctypes.sizeof(e)
    more = K.Process32FirstW(h, ctypes.byref(e))
    while more:
        me |= e.pid == os.getpid()
        name = e.name.lower()
        if e.threads and name in ("mail.exe", "mail-app.exe"):
            p = path_of(e.pid)
            if p is None or not os.path.normcase(os.path.realpath(p)).startswith(start): others += 1
            else: (apps if name == "mail-app.exe" else mails).append(e.pid)
        more = K.Process32NextW(h, ctypes.byref(e))
    K.CloseHandle(h)
    if not me: raise OSError("the list of programs is not whole")
    return apps, mails, others
'''
exec(SHARED)

HELPER = r'''
class Input(ctypes.Structure): _fields_ = [("size", w.UINT), ("time", w.DWORD)]


CALL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
U.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)


def windows(pids):
    found = []
    def one(h, _):
        pid = w.DWORD()
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(pid))
        if pid.value in pids and U.IsWindowVisible(w.HWND(h)) and not U.GetWindow(w.HWND(h), 4): found.append(h)
        return True
    U.EnumWindows(CALL(one), 0)
    return found


def idle():
    i = Input(ctypes.sizeof(Input), 0)
    if not U.GetLastInputInfo(ctypes.byref(i)): raise OSError("not known")
    return ((K.GetTickCount() - i.time) & 0xFFFFFFFF) / 1000


def wait(ready, most):
    end = time.monotonic() + most
    while not ready() and time.monotonic() < end: time.sleep(0.25)
    return ready()


def interrupt(pid, ours):
    """Ctrl+C in the console of a daemon, when nobody else is in that console. It is the only way that it ends by itself."""
    K.FreeConsole()
    if not K.AttachConsole(pid): return False
    K.SetConsoleCtrlHandler(None, True)
    room = (w.DWORD * 64)()
    n = K.GetConsoleProcessList(room, 64)
    alone = 0 < n <= 64 and all(p == os.getpid() or p in ours for p in room[:n])
    if alone:
        K.GenerateConsoleCtrlEvent(0, 0)
        time.sleep(1)
    K.FreeConsole()
    return alone


def main(ask):
    folder, what = ask["folder"], ask["what"]
    os.environ.update(ask["env"])
    if what == "idle": return {"idle": idle(), "windows": len(windows(processes(folder)[0]))}
    if what == "close":
        # Somebody can have come back since it was asked.
        if idle() < ask["idle"]: return {"used": True}
        apps, mails, _ = processes(folder)
        found = windows(apps)
        for h in found: U.PostMessageW(h, 0x10, 0, 0)
        gone = wait(lambda: not processes(folder)[0], ask["most"])
        shared = 0
        if gone:
            for p in processes(folder)[1]:
                if p in processes(folder)[1]: shared += not interrupt(p, processes(folder)[1])
            wait(lambda: not processes(folder)[1], 1 if shared else ask["most"])
        return {"used": False, "closed": len(found), "shared": shared}
    if what == "open":
        if not processes(folder)[0]: subprocess.Popen([os.path.join(folder, "mail-app.exe")], cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"windows": len(windows(processes(folder)[0])) if wait(lambda: windows(processes(folder)[0]), ask["most"]) else 0}
    if what == "daemon":
        subprocess.Popen([os.path.join(folder, "mail.exe"), "daemon"], cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        return {"up": wait(lambda: processes(folder)[1], 10) != []}


here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "ask.json"), encoding="utf-8") as f: ask = json.load(f)
try: answer = main(ask)
except Exception as e: answer = {"error": type(e).__name__}
with open(os.path.join(here, "half.json"), "w", encoding="utf-8") as f: json.dump(answer, f)
os.replace(os.path.join(here, "half.json"), os.path.join(here, "answer.json"))
'''

TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Principals><Principal id="Author"><UserId>{sid}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><Hidden>true</Hidden><ExecutionTimeLimit>PT5M</ExecutionTimeLimit><Priority>5</Priority></Settings>
  <Actions Context="Author"><Exec><Command>{python}</Command><Arguments>-I -X utf8 "{script}"</Arguments></Exec></Actions>
</Task>"""


def tool(name, *words, most=60):
    """What a tool that comes with Windows answers, or None when it fails."""
    try: r = subprocess.run([str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name), *words], capture_output=True, stdin=subprocess.DEVNULL, timeout=most)
    except (OSError, subprocess.SubprocessError): return None
    return r.stdout if r.returncode == 0 else None


def sid():
    m = re.search(rb"S-1-[0-9-]+", tool("whoami.exe", "/user", "/fo", "csv", "/nh") or b"")
    if not m: raise Stop("it cannot be seen which user this is")
    return m.group().decode()


def from_shop(p): return "windowsapps" in str(p).lower() or "windowsapps" in os.path.realpath(p).lower()


def in_session(what, most, **more):
    """Does one thing in the session where the owner's windows are, with a hidden task that is removed again."""
    quiet = pathlib.Path(getattr(sys, "_base_executable", None) or sys.executable).with_name("pythonw.exe")
    if from_shop(quiet) or from_shop(sys.base_prefix) or not quiet.is_file(): raise Stop("this Python cannot work in the owner's session")
    who = os.urandom(6).hex()
    folder, name = WORK / f"session-{who}", f"blood-mail-swap-{who}"
    folder.mkdir()
    made = False
    try:
        ask = {"what": what, "folder": str(PROGRAM), "env": {k: os.environ[k] for k in ("LOCALAPPDATA", "APPDATA") if k in os.environ}, "most": most, **more}
        (folder / "ask.json").write_text(json.dumps(ask), "utf-8")
        (folder / "helper.py").write_text(SHARED + HELPER, "utf-8")
        plain = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;")
        (folder / "task.xml").write_text(TASK.format(sid=sid(), python=plain(quiet), script=plain(folder / "helper.py")), "utf-16")
        made = tool("schtasks.exe", "/Create", "/TN", name, "/XML", str(folder / "task.xml")) is not None
        if not made or tool("schtasks.exe", "/Run", "/TN", name) is None: raise Stop("nothing can be started in the owner's session")
        end = time.monotonic() + most * 2 + 30
        while not (folder / "answer.json").exists():
            if time.monotonic() > end: raise Stop("the owner's session does not answer. Perhaps nobody is signed in")
            time.sleep(0.2)
        answer = json.loads((folder / "answer.json").read_text("utf-8"))
        if "error" in answer: raise Stop(f"it went wrong in the owner's session ({answer['error']})")
        return answer
    finally:
        if made and tool("schtasks.exe", "/Delete", "/TN", name, "/F") is None: say("the hidden task is removed", "NO")
        for n in ("ask.json", "helper.py", "task.xml", "answer.json", "half.json"): (folder / n).unlink(missing_ok=True)
        try: folder.rmdir()
        except OSError: say("the folder for the hidden task is removed", "NO")


def used_program(folder=PROGRAM):
    """The version in use and its own path. The program beside `versions` first ends what an update has begun, and that can put a copy in the
    place of the real store. One that is started by its own path looks at none of it."""
    if not (folder / "versions" / "state").exists():
        if not (folder / "mail.exe").is_file(): raise Stop("the program is not where it is expected")
        return told(folder / "mail.exe")["version"], folder / "mail.exe"
    try: lines = (folder / "versions" / "state").read_text("utf-8").split("\n")
    except (OSError, UnicodeError): raise Stop("it cannot be seen which version is used") from None
    now = [l[4:] for l in lines if l.startswith("now ")]
    if lines[0] != "mail versions 1" or lines[-2:] != ["end", ""] or len(now) != 1 or now[0] and not VERSION.fullmatch(now[0]): raise Stop("it cannot be seen which version is used")
    if any(l.split(" ")[0] in ("trial", "stopped", "unable", "copy", "restore") for l in lines): raise Stop("an update has begun and not ended")
    if now[0] == "": raise Stop("the version before an update is used, and that is not known here")
    path = folder / "versions" / now[0] / "mail.exe"
    if not path.is_file(): raise Stop("the version in use is not there")
    return now[0], path


def told(path):
    """The version that a program says it is, and the format of its store. It opens no store for that."""
    try:
        r = subprocess.run([str(path), "version", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        v = json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError): raise Stop("the program does not say which version it is") from None
    if r.returncode != 0 or not VERSION.fullmatch(str(v.get("version"))) or type(v.get("store")) is not int: raise Stop("the program does not say which version it is")
    return v


def log(): return next((e for e in ("-wal", "-journal") if (p := pathlib.Path(str(STORE) + e)).exists() and p.stat().st_size), None)


def must_be_closed(also_log=True):
    apps, mails, others = processes(PROGRAM)
    if apps or mails: raise Stop("the program runs")
    if others: raise Stop("a program with the same name runs from another folder")
    if also_log and log(): raise Stop("the store has a log beside it, so the program did not end well. Open and close it once")


def look(path):
    """Counts what is in a store that nobody has open, and gives sums of what may not change with the format."""
    c = sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        one = lambda q, *a: c.execute(q, a).fetchone()[0]

        def total(q):
            h = hashlib.sha256()
            for r in c.execute(q): h.update(repr(r).encode())
            return h.hexdigest()

        return {
            "format": one("PRAGMA user_version"), "tables": one("SELECT count(*) FROM sqlite_master WHERE type = 'table'"),
            "counts": {
                "accounts": one("SELECT count(*) FROM accounts"), "folders": one("SELECT count(*) FROM folders"), "messages": one("SELECT count(*) FROM messages"), "unread": one("SELECT count(*) FROM messages WHERE seen = 0"),
                "drafts": one("SELECT count(*) FROM drafts WHERE gone = 0"), "to send": one("SELECT count(*) FROM posts WHERE draft <> 0"), "of them at a chosen time": one("SELECT count(*) FROM posts WHERE draft <> 0 AND at <> 0"),
                "changes the server has not got": one("SELECT count(*) FROM changes WHERE state IN ('waiting', 'sending')"),
            },
            "mail": total("SELECT id, account, thread, date, seen, flagged, size FROM messages ORDER BY id"), "texts": total("SELECT id, length(data) FROM raw ORDER BY id"),
            "drafts": total("SELECT id, account, version, recipients, copies, hidden, subject, body, files FROM drafts WHERE gone = 0 ORDER BY id"),
            "accounts": total("SELECT id, name, address FROM accounts ORDER BY id"), "servers": total("SELECT account, url, user, read_only FROM servers ORDER BY account"),
            "log": one("SELECT coalesce(max(id), 0) FROM audit"), "ids": [r[0] for r in c.execute("SELECT id FROM drafts WHERE gone = 0 ORDER BY id")],
        }
    finally: c.close()


def whole(path):
    c = sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)
    try: return c.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
    finally: c.close()


def asked(path):
    """Counts through the program that runs. It answers what it knows, and does nothing that it would not have done."""
    def one(what):
        try: r = subprocess.run([str(path), "--store", str(STORE), what, "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError): raise Stop("the program does not answer") from None
        if r.returncode != 0: raise Stop("the program does not answer")
        return json.loads(r.stdout)
    status, drafts, later = one("status"), one("drafts")["drafts"], one("scheduled")["scheduled"]
    return {
        "counts": {
            "accounts": len(status["status"]), "messages": sum(a["messages"] for a in status["status"]), "drafts": len(drafts), "on the way": sum(a["outbox"] for a in status["status"]) + len(status["leaving"]), "at a chosen time": len(later),
        }, "ids": sorted(d["draft"] for d in drafts),
    }


def show(name, counts): say(name, ", ".join(f"{k} {v}" for k, v in counts.items()))


def links():
    """How many shortcuts, starts and tasks there are to the program, and how many to a version in it, which is not there after a change."""
    base, roam = str(PROGRAM).lower(), pathlib.Path(os.environ["APPDATA"])
    user = pathlib.Path(os.environ["USERPROFILE"])
    seen = []
    for top in (roam / "Microsoft/Windows/Start Menu", roam / "Microsoft/Internet Explorer/Quick Launch", user / "Desktop", *user.glob("OneDrive*/Desktop"), *user.glob("OneDrive*/Skrivebord")):
        for f in (top.glob("*.lnk") if top.name in ("Desktop", "Skrivebord") else top.rglob("*.lnk")) if top.is_dir() else []:
            try: raw = f.read_bytes()
            except OSError: continue
            # The path stands in it as text, in one of the two ways or both.
            for text in (raw.decode("utf-16-le", "replace"), raw[1:].decode("utf-16-le", "replace"), raw.decode("latin-1")):
                if "blood mail\\" in text.lower():
                    seen.append(("shortcuts", "blood mail\\versions\\" in text.lower()))
                    break
    for kind, key, value in (("starts by itself", r"Software\Microsoft\Windows\CurrentVersion\Run", None), ("mail links", r"Software\Classes\mailto\shell\open\command", "")):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                for n in range(winreg.QueryInfoKey(k)[1]):
                    text = str(winreg.EnumValue(k, n)[1]).lower()
                    if base in text or "\\blood mail\\" in text: seen.append((kind, "blood mail\\versions\\" in text))
        except OSError: pass
    for kind in ("shortcuts", "starts by itself", "mail links"): say(f"{kind} to the program", f"{sum(k == kind for k, _ in seen)}, of them to a version inside it {sum(k == kind and v for k, v in seen)}")


def see(full=True):
    apps, mails, others = processes(PROGRAM)
    say("the window runs", yes(apps) if apps else "no")
    say("other programs of ours that run", f"{len(mails)}, and {others} with the same name from elsewhere")
    if apps or mails:
        version, path = used_program()
        now = asked(path)
        waits = now["counts"]["on the way"] + now["counts"]["at a chosen time"]
    else:
        version, _ = used_program()
        if log(): raise Stop("the store has a log beside it, so nothing is counted")
        now = look(STORE)
        waits = now["counts"]["to send"] + now["counts"]["changes the server has not got"]
    say("version", version)
    show("in the store", now["counts"])
    quiet = in_session("idle", 20)
    say("minutes since the computer was used", int(quiet["idle"] // 60))
    say("windows of ours", quiet["windows"])
    # The window saves a draft 0.9 seconds after the last letter. That one could not be saved is only seen in the window.
    say("a draft that is open had time to be saved", yes(quiet["idle"] >= 60))
    ready = quiet["idle"] >= IDLE and waits == 0 and others == 0
    say("ready to close", yes(ready))
    if full: links()
    return ready, now, bool(apps), bool(mails)


def close():
    if not any(processes(PROGRAM)[:2]):
        must_be_closed()
        if not LEFT.exists(): write(LEFT, {"window": False, "daemon": False})
        say("closed", "it was closed already")
        return count()
    ready, was, window, daemon = see(False)
    if not ready: raise Stop("it is in use, or something waits to be sent. Nothing was closed")
    if window or not LEFT.exists(): write(LEFT, {"window": window, "daemon": daemon and not window})
    r = in_session("close", CLOSING, idle=IDLE)
    if r["used"]: raise Stop("somebody uses the computer now. Nothing was closed")
    apps, mails, _ = processes(PROGRAM)
    if apps: raise Stop("the window did not close in time. Nothing was forced")
    if mails: raise Stop(f"{len(mails)} of our other programs still run. Nothing was forced" + (", because other programs use the same console" if r["shared"] else ""))
    for _ in range(20):
        if not log(): break
        time.sleep(0.5)
    must_be_closed()
    now = look(STORE)
    show("in the store after", now["counts"])
    say("drafts before and after", f"{len(was['ids'])} and {len(now['ids'])}, all are there: {yes(set(was['ids']) <= set(now['ids']))}")
    if now["counts"]["to send"]: raise Stop("something waits to be sent. It is closed, and `open` opens it again")
    say("closed", since())
    return 0


def open_again():
    left = read(LEFT)
    if left is None: raise Stop("it is not known whether it was open. Nothing was opened")
    if NOTE.exists() and read(NOTE)["step"] != "done": raise Stop("a change has begun and not ended. Use `back` first")
    if not left["window"] and not left["daemon"]:
        say("opened", "no, it was closed before")
        LEFT.unlink()
        return 0
    before = None if any(processes(PROGRAM)[:2]) or log() else look(STORE)
    if left["window"]:
        if not in_session("open", 60)["windows"]: raise Stop("no window came in 60 s")
        for _ in range(20):
            time.sleep(1)
            if not processes(PROGRAM)[0]: raise Stop("the window came and went away again")
        say("the window has been open for 20 s", "yes")
    elif not in_session("daemon", 20)["up"]: raise Stop("the daemon did not start")
    version, path = used_program()
    say("version", version)
    now = asked(path)
    show("in the store", now["counts"])
    if before:
        there = set(before["ids"]) <= set(now["ids"])
        say("drafts before and after", f"{len(before['ids'])} and {len(now['ids'])}, all are there: {yes(there)}")
        if not there: raise Stop("a draft is missing")
    LEFT.unlink()
    return 0


def read(path):
    try: return json.loads(path.read_text("utf-8"))
    except FileNotFoundError: return None
    except (OSError, ValueError): raise Stop("what was noted cannot be read") from None


def write(path, what):
    """It is always the old one or the new one, also after a loss of power."""
    half = path.with_suffix(".half")
    with open(half, "w", encoding="utf-8") as f:
        json.dump(what, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(half, path)


def note(j, step):
    j["step"] = step
    write(NOTE, j)
    pass  # the trial ends it here


def sum_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while d := f.read(PART): h.update(d)
    return h.hexdigest()


def move(a, b):
    """Windows, or what looks for viruses, can hold a file for a moment after its program has ended."""
    if os.path.lexists(b): raise Stop("a name that is needed is taken")
    for n in range(40):
        try: return os.rename(a, b)
        except PermissionError:
            if n == 39: raise Stop("a file is held by another program") from None
            time.sleep(0.5)


def free_name(path):
    n = 1
    while os.path.lexists(q := path.with_name(f"{path.name}{'' if n == 1 else f' {n}'}")): n += 1
    return q


def names(j): return PROGRAMS / f"Blood Mail {j['old']} before {j['version']}", PROGRAMS / f"Blood Mail {j['version']} new"


class Job(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", w.DWORD), ("least", ctypes.c_size_t), ("most", ctypes.c_size_t), ("active", w.DWORD), ("affinity", ctypes.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
                ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


class Memory(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD), ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]


def change(program):
    """The new version opens the store for a command that only reads. That makes its own copy, changes another one, and puts that in the place of the
    store in one step. Nothing on this way reaches the network. It has a limit for memory, and ends when this program does."""
    K.CreateJobObjectW.restype = w.HANDLE
    K.SetInformationJobObject.argtypes = (w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD)
    K.QueryInformationJobObject.argtypes = (w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.c_void_p)
    K.AssignProcessToJobObject.argtypes = (w.HANDLE, w.HANDLE)
    K.K32GetProcessMemoryInfo.argtypes = (w.HANDLE, ctypes.POINTER(Memory), w.DWORD)
    job = K.CreateJobObjectW(None, None)
    limits = Job(flags=0x2000 | 0x100, process_memory=MEMORY)
    if not job or not K.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)): raise Stop("no limit could be set for its memory")
    began, free, least = time.monotonic(), shutil.disk_usage(STORE.parent).free, None
    p = subprocess.Popen([str(program), "--store", str(STORE), "status"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    try:
        if not K.AssignProcessToJobObject(job, int(p._handle)) and p.poll() is None: raise Stop("no limit could be set for its memory")
        least = free
        while p.poll() is None:
            if time.monotonic() - began > CHANGING: raise Stop("the new version took too long")
            least = min(least, shutil.disk_usage(STORE.parent).free)
            time.sleep(0.1)
        m = Memory(size=ctypes.sizeof(Memory))
        K.K32GetProcessMemoryInfo(int(p._handle), ctypes.byref(m), m.size)
        K.QueryInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits), None)
        say("the store was changed in", f"{time.monotonic() - began:.1f} s, most memory {m.peak / 1e6:.0f} MB in use and {limits.peak_process / 1e6:.0f} MB asked for, most extra disk {gb(free - least)}")
    finally:
        if p.poll() is None: p.kill()  # only what was started above
        p.wait(60)
        K.CloseHandle(job)
    if p.returncode != 0: raise Stop("the new version could not open the store")


def unpack(archive, want, to):
    if sum_of(archive) != want: raise Stop("the file is not the one that was meant")
    to.mkdir()
    with tarfile.open(archive, "r:gz") as t:
        all = [m for m in t.getmembers() if not m.isdir()]
        if not all or any(not m.isreg() or not re.fullmatch(r"(fonts/)?[A-Za-z0-9][A-Za-z0-9._-]*", m.name) for m in all) or not {"mail.exe", "mail-app.exe"} <= {m.name for m in all}: raise Stop("the file has something else in it than a program")
        for m in all:
            d = t.extractfile(m).read()
            f = to / m.name
            f.parent.mkdir(exist_ok=True)
            with open(f, "xb") as o:
                o.write(d)
                o.flush()
                os.fsync(o.fileno())
            if f.read_bytes() != d: raise Stop("a file was not written well")


def copy_of(name):
    path = COPIES / name / "mail.db"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or not path.is_file(): raise Stop("there is no such copy")
    return path


def drop(new):
    """Only what `unpack` made, by its whole name."""
    for _ in range(10):
        shutil.rmtree(new, ignore_errors=True)
        if not new.exists(): break
        time.sleep(1)


def is_same(j):
    s = STORE.stat() if STORE.exists() else None
    return bool(s and not log() and (s.st_size, s.st_mtime_ns) == (j["size"], j["changed"]))


def format_of(path):
    """The number of the format, from the head of the file."""
    with open(path, "rb") as f: return int.from_bytes(f.read(64)[60:], "big")


def let_be(j):
    """The program as it was, when the new one has not touched the store. Then the store is left alone, also when its owner has used it since the copy."""
    old, new = names(j)
    if old.exists(): move(old, PROGRAM)
    drop(new)
    NOTE.unlink(missing_ok=True)


def restore(j):
    """Everything as it was before `in`. It can be begun again after any step of itself or of `in`."""
    must_be_closed(also_log=False)
    old, new = names(j)
    copy = copy_of(j["copy"])
    if old.exists():
        # First the program: the old one does not touch a store that is too new for it, and the new one would change the old store.
        if PROGRAM.exists():
            move(PROGRAM, free_name(PROGRAMS / f"Blood Mail {j['version']} put aside"))
            note(j, "back: the new program is put aside")
        move(old, PROGRAM)
        note(j, "back: the old program is in its place")
    if used_program()[0] != j["old"]: raise Stop("the old program is not there")
    drop(new)
    same = is_same(j) or STORE.exists() and not log() and STORE.stat().st_size == j["size"] and sum_of(STORE) == j["sum"]
    say("the store has been changed", "no" if same else "yes, so the copy is put back")
    if not same:
        BACK.unlink(missing_ok=True)
        if shutil.disk_usage(STORE.parent).free < j["size"] + 1_000_000_000: raise Stop("there is too little room to put the copy back")
        h = hashlib.sha256()
        with open(BACK, "xb") as b, open(copy, "rb") as a:
            # Nobody else can read it, and that before there is anything in it.
            if tool("icacls.exe", str(BACK), "/inheritance:r", "/grant:r", f"*{sid()}:F") is None: raise Stop("the copy cannot be closed to others")
            while d := a.read(PART):
                h.update(d)
                b.write(d)
            b.flush()
            os.fsync(b.fileno())
        if h.hexdigest() != j["sum"] or sum_of(BACK) != j["sum"]: raise Stop("the copy is not what it was")
        note(j, "back: the copy is beside the store")
        # That took a while, and the old program could be opened meanwhile.
        must_be_closed(also_log=False)
        aside = free_name(STORE.with_name(f"mail.db.of-{j['version']}"))
        # The log first: beside another store it would be read as a part of that one.
        for e in ("-wal", "-journal", "-shm"):
            if pathlib.Path(str(STORE) + e).exists(): move(pathlib.Path(str(STORE) + e), pathlib.Path(str(aside) + e))
        if STORE.exists(): move(STORE, aside)
        note(j, "back: the new store is put aside")
        move(BACK, STORE)
        note(j, "back: the copy is in its place")
    # What the new version had half made. It removes them itself too, when it starts.
    for n in ("mail.db.next", "mail.db.next-wal", "mail.db.next-shm", "mail.db.next-journal", "mail.db.next.lock", "mail.db.original.new", "mail.db.original.sum"):
        if n not in j["beside"]: (STORE.parent / n).unlink(missing_ok=True)


def is_back(j):
    must_be_closed()
    now = look(STORE)
    show("in the store", now["counts"])
    if now != j["before"]: raise Stop("the store is not as it was")
    NOTE.unlink()
    say("all is as it was before", f"yes, with {j['old']}, {since()}")


def what_was_done(j):
    """What the owner has done with the new version that is only in its store. Empty when nothing is lost."""
    now, was = look(STORE), j["before"]
    c = sqlite3.connect(STORE.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)
    try: done = {a: n for a, n in c.execute("SELECT action, count(*) FROM audit WHERE id > ? GROUP BY action", (was["log"],))}
    finally: c.close()
    out = {"changes that are only here": sum(n for a, n in done.items() if a not in KEPT_ELSEWHERE and not a.startswith("list-")), "drafts that are not as before": now["drafts"] != was["drafts"], "accounts that are not as before": (now["accounts"], now["servers"]) != (was["accounts"], was["servers"]),
           "mail to send": now["counts"]["to send"], "changes the server has not got": max(0, now["counts"]["changes the server has not got"] - was["counts"]["changes the server has not got"])}
    return {k: int(v) for k, v in out.items() if v}


def install(archive, want, version, copy_name):
    if not VERSION.fullmatch(version) or not re.fullmatch(r"[0-9a-f]{64}", want): raise Stop("the sum or the version is not one")
    archive = pathlib.Path(archive)
    if not archive.is_file(): raise Stop("the file is not there")
    if NOTE.exists(): raise Stop("this version is in place already" if read(NOTE)["step"] == "done" else "a change has begun and not ended. Use `back` first")
    must_be_closed()
    if from_shop(sys.executable) or from_shop(sys.base_prefix): raise Stop("this Python cannot make files where they belong")
    installed, path = used_program()
    say("version", installed)
    if installed == version: raise Stop("this version is in place already")
    copy = copy_of(copy_name)
    s = STORE.stat()
    j = {"old": installed, "version": version, "copy": copy_name, "size": s.st_size, "changed": s.st_mtime_ns, "beside": sorted(p.name for p in STORE.parent.iterdir())}
    if any(os.path.lexists(p) for p in (*names(j), BACK)): raise Stop("something is left of an earlier change")
    free, needs = shutil.disk_usage(STORE.parent).free, s.st_size * 2 + s.st_size // 5 + 67_108_864 + SPARE
    say("free", f"{gb(free)}, asked for {gb(needs)}")
    if free < needs: raise Stop("there is too little room")
    if sum_of(archive) != want: raise Stop("the file is not the one that was meant")
    j["sum"] = sum_of(copy)
    if sum_of(STORE) != j["sum"]: raise Stop("the store has changed since the copy. Make a new copy")
    say("the copy is the same as the store", f"yes, {since()}")
    j["before"] = look(STORE)
    show("in the store before", j["before"]["counts"])
    if j["before"]["counts"]["to send"]: raise Stop("something waits to be sent")
    if j["before"]["counts"]["changes the server has not got"]: raise Stop("the server has not got all changes yet. Open the program, let it finish, and close it")
    old, new = names(j)
    touched = False
    try:
        note(j, "in: begun")
        unpack(archive, want, new)
        about = told(new / "mail.exe")
        if about["version"] != version or about["store"] <= j["before"]["format"]: raise Stop("the file has another version in it")
        note(j, "in: unpacked")
        must_be_closed()
        move(PROGRAM, old)
        note(j, "in: the old program is put aside")
        # From here nobody can open the old one. What it did while the files were read is not in the copy.
        must_be_closed()
        if not is_same(j): raise Stop("the store has changed since the copy. Make a new copy")
        move(new, PROGRAM)
        touched = True
        note(j, "in: the new program is in its place")
        change(PROGRAM / "mail.exe")
        note(j, "in: the store is changed")
        must_be_closed()
        now = look(STORE)
        show("in the store after", now["counts"])
        say("format", f"{j['before']['format']} before, {now['format']} now, and {now['tables'] - j['before']['tables']} tables more")
        if now["format"] != about["store"]: raise Stop("the store does not have the new format")
        if any(now[k] != j["before"][k] for k in ("counts", "mail", "texts", "drafts", "accounts", "servers")): raise Stop("not all that was in the store is there")
        if not whole(STORE): raise Stop("the new store is not whole")
        say("all that was in the store is there, and it is whole", f"yes, {since()}")
        j["at"] = datetime.datetime.now().isoformat(timespec="seconds")
        note(j, "done")
    except BaseException as e:
        say("it went wrong", str(e) if isinstance(e, Stop) else type(e).__name__)
        if touched:
            restore(j)
            is_back(j)
        else: let_be(j)
        raise Stop("nothing was changed") from None
    say("in place", f"{version}, {since()}")
    return 0


def go_back(copy_name, anyway):
    j = read(NOTE)
    if j is None: raise Stop("nothing was put in place by this, so there is nothing to take back")
    if j["copy"] != copy_name: raise Stop("the change was made with another copy")
    must_be_closed(also_log=False)
    copy = copy_of(copy_name)
    if copy.stat().st_size != j["size"] or sum_of(copy) != j["sum"]: raise Stop("the copy is not what it was. Nothing was changed")
    say("the copy is what it was", f"yes, {since()}")
    say("where it was", j["step"])
    # After a `back` that was cut off, a store with the old format can have been used by the old program.
    if STORE.exists() and not anyway and (not j["step"].startswith("back") or format_of(STORE) == j["before"]["format"]):
        if log(): raise Stop("the store has a log, so it cannot be seen what was done since. Open and close the program once, or say `anyway`")
        done = what_was_done(j)
        if done:
            show("done since", done)
            raise Stop("that is lost when the copy is put back. Say `anyway` to do it. Nothing was changed")
    restore(j)
    is_back(j)
    return 0


def main():
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    what, words = (sys.argv[1:] or [""])[0], sys.argv[2:]
    does = {"see": (0, 0, lambda: see() and 0), "close": (0, 0, close), "open": (0, 0, open_again), "count": (0, 0, count), "in": (4, 4, install), "back": (1, 2, lambda c, x="": go_back(c, x == "anyway"))}
    if what not in does or not does[what][0] <= len(words) <= does[what][1] or what == "back" and words[1:] not in ([], ["anyway"]): raise Stop("say see, close, open, count, in FILE SHA256 VERSION COPY, or back COPY [anyway]")
    WORK.mkdir(exist_ok=True)
    with open(WORK / "lock", "a+b") as f:
        # Windows lets go of it when this ends, however it ends.
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("another one of these runs") from None
        return does[what][2](*words)


def count():
    apps, mails, _ = processes(PROGRAM)
    if apps or mails: show("in the store, as the program says", asked(used_program()[1])["counts"])
    else:
        if log(): raise Stop("the store has a log beside it, so nothing is counted")
        now = look(STORE)
        say("format", now["format"])
        show("in the store", now["counts"])
    return 0


try: code = main()
except Stop as e:
    say("STOP", e)
    code = 2
except Exception as e:  # never the text, because it can have a path in it
    at, lines = e.__traceback__, []
    while at:
        if at.tb_frame.f_code.co_filename == "<stdin>": lines.append(str(at.tb_lineno))
        at = at.tb_next
    say("error", f"{type(e).__name__} in lines {' '.join(lines)}")
    code = 1
sys.stdout.flush()
sys.exit(code)
