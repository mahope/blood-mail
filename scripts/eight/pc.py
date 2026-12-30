# The part of add.py that runs on the computer with the program. It comes on standard input, is never saved there, and is followed by one line of
# JSON that says what to do. For "add" the rest of standard input is the password.
#
# It answers with one line of JSON that has only yes and no, numbers and fixed words. The password goes through a named pipe, which only this user can
# open, to a hidden task in the session where the owner's windows are, and from there to the standard input of the program. It is never in a
# file, an argument or a variable of the system. The task is needed because Windows may not open the key for the passwords when somebody has signed
# in over SSH with a key.
import ctypes, json, os, pathlib, re, struct, subprocess, sys, threading, time
from ctypes import wintypes as w

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
STORE = HOME / "mail" / "mail.db"
PROGRAM = HOME / "Programs" / "Blood Mail"
WORK = HOME / "blood-mail-accounts"
HIDDEN = 0x08000000
MOST = 150  # seconds for the program to add one account
VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")
K = ctypes.WinDLL("kernel32", use_last_error=True)
A = ctypes.WinDLL("advapi32", use_last_error=True)
K.CreateToolhelp32Snapshot.restype = K.OpenProcess.restype = K.CreateNamedPipeW.restype = w.HANDLE
K.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
K.CloseHandle.argtypes = (w.HANDLE,)
K.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))
K.CreateNamedPipeW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, ctypes.c_void_p)
K.ConnectNamedPipe.argtypes = (w.HANDLE, ctypes.c_void_p)
K.GetNamedPipeClientProcessId.argtypes = (w.HANDLE, ctypes.POINTER(w.DWORD))
K.WriteFile.argtypes = K.ReadFile.argtypes = (w.HANDLE, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p)
A.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = (w.LPCWSTR, w.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p)


class Stop(Exception): pass


class Entry(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("base", w.LONG), ("flags", w.DWORD), ("name", w.WCHAR * 260)]


class Room(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("load", w.DWORD), ("all", ctypes.c_uint64), ("free", ctypes.c_uint64), ("rest", ctypes.c_uint64 * 5)]


class Rights(ctypes.Structure): _fields_ = [("size", w.DWORD), ("what", ctypes.c_void_p), ("inherits", w.BOOL)]


K.Process32FirstW.argtypes = K.Process32NextW.argtypes = (w.HANDLE, ctypes.POINTER(Entry))


def path_of(pid):
    h = K.OpenProcess(0x1000, False, pid)
    if not h: return None
    try:
        n, room = w.DWORD(32768), ctypes.create_unicode_buffer(32768)
        return room.value if K.QueryFullProcessImageNameW(h, 0, room, ctypes.byref(n)) else None
    finally: K.CloseHandle(h)


def real(p): return os.path.normcase(os.path.realpath(p))


def window():
    """The number of the window's program, when exactly one runs and it is ours."""
    found, h, e = [], K.CreateToolhelp32Snapshot(2, 0), Entry()
    e.size = ctypes.sizeof(e)
    more = K.Process32FirstW(h, ctypes.byref(e))
    while more:
        if e.threads and e.name.lower() == "mail-app.exe": found.append(e.pid)
        more = K.Process32NextW(h, ctypes.byref(e))
    K.CloseHandle(h)
    return found[0] if len(found) == 1 and real(path_of(found[0]) or "").startswith(real(PROGRAM) + os.sep) else 0


def free():
    r = Room(size=ctypes.sizeof(Room))
    if not K.GlobalMemoryStatusEx(ctypes.byref(r)): raise Stop("memory")
    return r.free


def used():
    """The version in use, by its own path. The program beside `versions` could go on with an update that was begun."""
    if not (PROGRAM / "versions" / "state").exists(): path = PROGRAM / "mail.exe"
    else:
        lines = (PROGRAM / "versions" / "state").read_text("utf-8").split("\n")
        now = [l[4:] for l in lines if l.startswith("now ")]
        if lines[0] != "mail versions 1" or lines[-2:] != ["end", ""] or len(now) != 1 or now[0] and not VERSION.fullmatch(now[0]): raise Stop("version")
        if any(l.split(" ")[0] in ("trial", "stopped", "unable", "copy", "restore") for l in lines): raise Stop("an update has begun")
        path = PROGRAM / "versions" / now[0] / "mail.exe" if now[0] else PROGRAM / "mail.exe"
    if not path.is_file(): raise Stop("version")
    r = subprocess.run([str(path), "version", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=HIDDEN)
    v = json.loads(r.stdout).get("version") if r.returncode == 0 else None
    if not VERSION.fullmatch(str(v)): raise Stop("version")
    return v, path


def status(path):
    # Without the window the command would open the store itself.
    if not window(): raise Stop("the window does not run")
    r = subprocess.run([str(path), "--store", str(STORE), "status", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=HIDDEN)
    if r.returncode != 0: raise Stop("the program does not answer")
    return json.loads(r.stdout)["status"]


def how(h):
    return {"account": h["account"], "read_only": h["read_only"] is True, "sends": bool(h["sends_at"]), "problem": bool(h["problem"]), "synced": h["synced"] > 0 and h["wanted"] == 0 and not h["busy"], "messages": h["messages"], "wanted": h["wanted"], "skipped": h["skipped"], "outbox": h["outbox"]}


def is_it(h, a): return h["user"].lower() == a["address"].lower() or h["name"].lower() == a["address"].lower()


HELPER = r'''
import json, os, re, struct, subprocess, sys


def exactly(f, n):
    b = b""
    while len(b) < n:
        d = f.read(n - len(b))
        if not d: raise OSError("it ended")
        b += d
    return b


def part(f): return exactly(f, struct.unpack("<I", exactly(f, 4))[0])


WHY = (("is here already", "there"), ("there is an account called", "there"), ("does not accept the name or the password", "password"), ("without special letters", "password"),
       ("key store", "key"), ("cannot open the key", "key"), ("cannot be reached", "server"), ("did not answer", "server"), ("was lost", "server"), ("cannot connect", "server"), ("certificate", "certificate"), ("encrypted connection", "certificate"))
with open("\\\\.\\pipe\\" + sys.argv[1], "r+b", buffering=0) as f:
    ask, secret = json.loads(part(f)), part(f)
    p = subprocess.Popen(ask["line"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
    try:
        out, err = p.communicate(secret + b"\n", timeout=ask["most"])
        try: account = json.loads(out).get("account") if p.returncode == 0 else None
        except (ValueError, AttributeError): account = None
        said = err.decode("utf-8", "replace").lower()
        answer = {"code": p.returncode, "whole": json.loads(out) if ask["whole"] and p.returncode == 0 else None, "account": account if type(account) is int else None, "why": "" if p.returncode == 0 else next((b for a, b in WHY if a in said), "other")}
    except subprocess.TimeoutExpired:
        p.kill()  # only what was started above
        p.communicate()
        answer = {"code": -1, "account": None, "why": "time"}
    d = json.dumps(answer).encode()
    f.write(struct.pack("<I", len(d)) + d)
    # It waits until this has been read, so nothing is lost when the pipe closes.
    f.read(1)
'''

TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Principals><Principal id="Author"><UserId>{sid}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><Hidden>true</Hidden><ExecutionTimeLimit>PT5M</ExecutionTimeLimit><Priority>5</Priority></Settings>
  <Actions Context="Author"><Exec><Command>{python}</Command><Arguments>-I -X utf8 "{script}" {pipe}</Arguments></Exec></Actions>
</Task>"""


def tool(name, *words):
    try: r = subprocess.run([str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name), *words], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=HIDDEN)
    except (OSError, subprocess.SubprocessError): return None
    return r.stdout if r.returncode == 0 else None


def through_pipe(line, secret, whole=False):
    """Runs one command in the owner's session, with the password on its standard input. With `whole`, all that it answers comes back."""
    quiet = pathlib.Path(getattr(sys, "_base_executable", None) or sys.executable).with_name("pythonw.exe")
    if "windowsapps" in real(quiet) or not quiet.is_file(): raise Stop("this Python cannot work in the owner's session")
    m = re.search(rb"S-1-[0-9-]+", tool("whoami.exe", "/user", "/fo", "csv", "/nh") or b"")
    if not m: raise Stop("user")
    sid = m.group().decode()
    who = os.urandom(16).hex()
    folder, name, pipe = WORK / who, f"blood-mail-accounts-{who}", f"blood-mail-{who}"
    # Only this user, and also from a program without the rights of an administrator.
    about = ctypes.c_void_p()
    if not A.ConvertStringSecurityDescriptorToSecurityDescriptorW(f"D:P(A;;GA;;;{sid})S:(ML;;NW;;;ME)", 1, ctypes.byref(about), None): raise Stop("pipe")
    rights = Rights(ctypes.sizeof(Rights), about, False)
    # Both ways, the first and only one of its name, bytes, and nobody from another computer.
    h = K.CreateNamedPipeW("\\\\.\\pipe\\" + pipe, 0x3 | 0x80000, 0x8, 1, 65536, 65536, 0, ctypes.byref(rights))
    if not h or h == w.HANDLE(-1).value: raise Stop("pipe")
    got, made = {}, False

    def talk():
        def write(d):
            n = w.DWORD()
            if not K.WriteFile(h, d, len(d), ctypes.byref(n), None) or n.value != len(d): raise OSError("pipe")
        def exactly(size):
            b = b""
            while len(b) < size:
                room, n = ctypes.create_string_buffer(size - len(b)), w.DWORD()
                if not K.ReadFile(h, room, size - len(b), ctypes.byref(n), None) or not n.value: raise OSError("pipe")
                b += room.raw[:n.value]
            return b
        try:
            if not K.ConnectNamedPipe(h, None) and ctypes.get_last_error() != 535: raise OSError("pipe")
            pid = w.DWORD()
            if not K.GetNamedPipeClientProcessId(h, ctypes.byref(pid)) or real(path_of(pid.value) or "") != real(quiet): raise OSError("somebody else")
            ask = json.dumps({"line": line, "most": MOST, "whole": whole}).encode()
            write(struct.pack("<I", len(ask)) + ask + struct.pack("<I", len(secret)) + bytes(secret))
            size = struct.unpack("<I", exactly(4))[0]
            if size > 65536: raise OSError("pipe")
            got["answer"] = json.loads(exactly(size))
            write(b".")
        except (OSError, ValueError): got["failed"] = True

    try:
        folder.mkdir(parents=True)
        (folder / "helper.py").write_text(HELPER, "utf-8")
        plain = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;")
        (folder / "task.xml").write_text(TASK.format(sid=sid, python=plain(quiet), script=plain(folder / "helper.py"), pipe=pipe), "utf-16")
        t = threading.Thread(target=talk, daemon=True)
        t.start()
        made = tool("schtasks.exe", "/Create", "/TN", name, "/XML", str(folder / "task.xml")) is not None
        if not made or tool("schtasks.exe", "/Run", "/TN", name) is None: raise Stop("nothing can be started in the owner's session")
        t.join(MOST + 60)
        if "answer" not in got: raise Stop("the owner's session does not answer")
        return got["answer"]
    finally:
        left = made and tool("schtasks.exe", "/Delete", "/TN", name, "/F") is None
        for n in ("helper.py", "task.xml"): (folder / n).unlink(missing_ok=True)
        for f in (folder, WORK):
            try: f.rmdir()
            except OSError: left = left or f == folder
        got["left"] = left


# How large things are on each screen, as Windows says it to a program that asks for each screen by itself. It opens no window and changes nothing.
SCREENS = r"""
import ctypes, json
from ctypes import wintypes as w
U, S = ctypes.WinDLL("user32"), ctypes.WinDLL("shcore")
U.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
aware = bool(U.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)))
S.GetDpiForMonitor.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT))
class About(ctypes.Structure): _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]
CALL = ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, w.LPARAM)
U.GetMonitorInfoW.argtypes = (ctypes.c_void_p, ctypes.POINTER(About))
U.EnumDisplayMonitors.argtypes = (ctypes.c_void_p, ctypes.c_void_p, CALL, w.LPARAM)
out = []
def one(h, dc, r, x):
    a, d, e = About(size=ctypes.sizeof(About)), w.UINT(), w.UINT()
    if U.GetMonitorInfoW(h, ctypes.byref(a)) and S.GetDpiForMonitor(h, 0, ctypes.byref(d), ctypes.byref(e)) == 0:
        out.append({"wide": a.all.right - a.all.left, "high": a.all.bottom - a.all.top, "percent": round(d.value * 100 / 96), "main": bool(a.flags & 1)})
    return True
U.EnumDisplayMonitors(None, None, CALL(one), 0)
print(json.dumps({"aware": aware, "screens": out}))
"""


def screens():
    """What Windows says in the owner's session, and beside it what is saved: the size at the last sign-in, and how many screens have one of their own."""
    import winreg
    saved, own = None, None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\WindowMetrics") as k: saved = round(winreg.QueryValueEx(k, "AppliedDPI")[0] * 100 / 96)
    except OSError: pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\PerMonitorSettings") as k: own = winreg.QueryInfoKey(k)[0]
    except OSError: pass
    r = through_pipe([str(pathlib.Path(getattr(sys, "_base_executable", None) or sys.executable).with_name("python.exe")), "-I", "-X", "utf8", "-c", SCREENS], b"", True)
    if r["code"] != 0 or not r["whole"]: raise Stop("screens")
    return {**r["whole"], "saved": saved, "own": own}


def main(ask, secret):
    if ask["what"] == "screens": return screens()
    version, path = used()
    list = status(path)
    if ask["what"] == "look":
        there = []
        for a in ask["accounts"]:
            same = [h for h in list if is_it(h, a)]
            there.append(how(same[0]) if same else None)
        return {"version": version, "free": free(), "accounts": len(list), "there": there}
    if ask["what"] == "state":
        same = [h for h in list if h["account"] == ask["account"]]
        return {"free": free(), "accounts": len(list), "is": how(same[0]) if same else None}
    if ask["what"] != "add" or not secret: raise Stop("nothing to do")
    if any(is_it(h, ask) for h in list): raise Stop("there")
    if free() < ask["room"]: raise Stop("memory")
    pid = window()
    r = through_pipe([str(path), "--store", str(STORE), "account", "add", ask["address"], ask["url"], ask["address"], "--read-only", "--json"], secret)
    now = status(path)
    same = [h for h in now if is_it(h, ask)]
    return {"code": r["code"], "why": r["why"], "account": r["account"], "before": len(list), "accounts": len(now), "same_window": pid != 0 and window() == pid, "is": how(same[0]) if len(same) == 1 else None}


def begin():
    f = sys.stdin.buffer
    try: answer = main(json.loads(f.readline()), f.read())
    except Stop as e: answer = {"stop": str(e)}
    except Exception as e: answer = {"stop": type(e).__name__}
    print(json.dumps(answer), flush=True)
    # A thread that still waits for the pipe does not hold it back.
    os._exit(0)


begin()
