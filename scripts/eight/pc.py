# The part of add.py that runs on the computer with the program. It comes on standard input, is never saved there, and is followed by one line of
# JSON that says what to do. For "add" the rest of standard input is the password.
#
# It answers with one line of JSON that has only yes and no, numbers and fixed words. The password goes through a named pipe, which only this user can
# open, to a hidden task in the session where the owner's windows are, and from there to the standard input of the program. It is never in a
# file, an argument or a variable of the system. The task is needed because Windows may not open the key for the passwords when somebody has signed
# in over SSH with a key.
import base64, ctypes, datetime, json, os, pathlib, re, shutil, struct, subprocess, sys, threading, time
from ctypes import wintypes as w

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
STORE = HOME / "mail" / "mail.db"
PROGRAM = HOME / "Programs" / "Blood Mail"
WORK = HOME / "blood-mail-accounts"
HIDDEN = 0x08000000
MOST = 150  # seconds for the program to add one account
COMES = 30  # seconds for the hidden task to come to the pipe
LIFE = 360  # seconds until Windows itself removes the task, when nobody else has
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


def running(name):
    """The number of each program with one of these names, and that of the one that started it."""
    found, h, e = [], K.CreateToolhelp32Snapshot(2, 0), Entry()
    e.size = ctypes.sizeof(e)
    more = K.Process32FirstW(h, ctypes.byref(e))
    while more:
        if e.threads and e.name.lower() in name: found.append((e.pid, e.parent))
        more = K.Process32NextW(h, ctypes.byref(e))
    K.CloseHandle(h)
    return found


def line_of(pid):
    """What a program was started with, or None when that cannot be seen."""
    h = K.OpenProcess(0x1000, False, pid)
    if not h: return None
    try:
        N = ctypes.WinDLL("ntdll")
        N.NtQueryInformationProcess.argtypes = (w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.POINTER(w.ULONG))
        room, n = ctypes.create_string_buffer(70000), w.ULONG()
        # It gives a length in bytes, and where in the same room the text is.
        if N.NtQueryInformationProcess(h, 60, room, len(room), ctypes.byref(n)) != 0: return None
        return ctypes.string_at(ctypes.c_void_p.from_buffer(room, 8).value, ctypes.c_ushort.from_buffer(room).value).decode("utf-16-le", "replace")
    finally: K.CloseHandle(h)


def pick(all):
    """The one with the window, of (number, who started it, path, what it was started with). 0 when it is not certain which one that is."""
    if any(not real(path).startswith(real(PROGRAM) + os.sep) for _, _, path, _ in all): return 0
    # A message in HTML is placed by a process of its own, that has no window. It stays until the window is closed.
    left = [p for p in all if "--place-messages" not in p[3]]
    # The program that was installed waits for the version that it has started.
    left = [p for p in left if not any(q[1] == p[0] for q in left)]
    return left[0][0] if len(left) == 1 else 0


def window():
    """The number of the program that has the window, when there is one and it is ours."""
    for _ in range(15):
        all = [(pid, parent, path_of(pid), line_of(pid)) for pid, parent in running(("mail-app.exe",))]
        if all and not any(p is None for a in all for p in a): return pick(all)
        if not all: return 0
        # One of them has just begun or ended.
        time.sleep(0.2)
    return 0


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
# It takes away its own task and files first. What runs goes on, also when the connection from the other computer is cut.
subprocess.run([os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "schtasks.exe"), "/Delete", "/TN", sys.argv[2], "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000, timeout=20)
for n in ("task.xml", "helper.py"):
    try: os.remove(os.path.join(os.path.dirname(os.path.abspath(__file__)), n))
    except OSError: pass
with open("\\\\.\\pipe\\" + sys.argv[1], "r+b", buffering=0) as f:
    ask, secret = json.loads(part(f)), part(f)
    p = subprocess.Popen(ask["line"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
    try:
        out, err = p.communicate(secret + b"\n", timeout=ask["most"])
        try: account = json.loads(out).get("account") if p.returncode == 0 else None
        except (ValueError, AttributeError): account = None
        # With --json the program says on standard output what went wrong. Only a fixed word of it goes on.
        said = (out + err).decode("utf-8", "replace").lower()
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
  <Triggers><TimeTrigger><StartBoundary>2020-01-01T00:00:00</StartBoundary><EndBoundary>{end}</EndBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>
  <Settings><DeleteExpiredTaskAfter>PT0S</DeleteExpiredTaskAfter><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><Hidden>true</Hidden><ExecutionTimeLimit>PT5M</ExecutionTimeLimit><Priority>5</Priority></Settings>
  <Actions Context="Author"><Exec><Command>{python}</Command><Arguments>-I -X utf8 "{script}" {pipe} {name}</Arguments></Exec></Actions>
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
    got, made, came = {}, False, threading.Event()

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
            came.set()
            ask = json.dumps({"line": line, "most": MOST, "whole": whole}).encode()
            write(struct.pack("<I", len(ask)) + ask + struct.pack("<I", len(secret)) + bytes(secret))
            size = struct.unpack("<I", exactly(4))[0]
            if size > 65536: raise OSError("pipe")
            got["answer"] = json.loads(exactly(size))
            write(b".")
        except (OSError, ValueError): pass
        finally: came.set()

    try:
        folder.mkdir(parents=True)
        (folder / "helper.py").write_text(HELPER, "utf-8")
        plain = lambda x: str(x).replace("&", "&amp;").replace("<", "&lt;")
        (folder / "task.xml").write_text(TASK.format(sid=sid, python=plain(quiet), script=plain(folder / "helper.py"), pipe=pipe, name=name, end=(datetime.datetime.now() + datetime.timedelta(seconds=LIFE)).isoformat(timespec="seconds")), "utf-16")
        t = threading.Thread(target=talk, daemon=True)
        t.start()
        made = tool("schtasks.exe", "/Create", "/TN", name, "/XML", str(folder / "task.xml")) is not None
        if not made or tool("schtasks.exe", "/Run", "/TN", name) is None: raise Stop("nothing can be started in the owner's session")
        # Nobody can come to the pipe later than this: then this program ends, and the pipe with it.
        if not came.wait(COMES): raise Stop("the owner's session does not answer")
        t.join(MOST + 30)
        if "answer" not in got: raise Stop("the owner's session does not answer")
        return got["answer"]
    finally:
        # The helper has removed it already when it came so far.
        if made: tool("schtasks.exe", "/Delete", "/TN", name, "/F")
        for n in ("helper.py", "task.xml"): (folder / n).unlink(missing_ok=True)
        for f in (folder, WORK):
            try: f.rmdir()
            except OSError: pass


# Whether the names of accounts are in the window, as a screen reader is told them. It gets the names on standard input and answers only yes or no
# for each. It takes no focus, presses nothing, and what else is in the window is not kept or passed on.
SHOWN = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$ask = [Console]::In.ReadLine() | ConvertFrom-Json
$A = [Windows.Automation.AutomationElement]
$left = @{}; foreach ($n in $ask.names) { $left[$n] = $false }
foreach ($top in $A::RootElement.FindAll('Children', (New-Object Windows.Automation.PropertyCondition($A::ProcessIdProperty, [int]$ask.window)))) {
  foreach ($e in $top.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition)) {
    try { $t = $e.Current.Name } catch { continue }
    foreach ($n in $ask.names) { if (-not $left[$n] -and $t.IndexOf($n, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $left[$n] = $true } }
  }
}
'[' + (($ask.names | ForEach-Object { if ($left[$_]) { 'true' } else { 'false' } }) -join ',') + ']'
"""


def shown(names):
    pid = window()
    if not pid: raise Stop("the window does not run")
    power = str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")
    r = through_pipe([power, "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.b64encode(SHOWN.encode("utf-16-le")).decode()], json.dumps({"window": pid, "names": names}).encode(), True)
    if r["code"] != 0 or type(r["whole"]) is not list or len(r["whole"]) != len(names): raise Stop("shown")
    return {"shown": [x is True for x in r["whole"]]}


def tidy():
    """Files of an earlier try that was cut off. They have no password in them."""
    if not WORK.is_dir(): return
    for f in WORK.iterdir():
        if re.fullmatch(r"[0-9a-f]{32}", f.name) and time.time() - f.stat().st_mtime > 2 * LIFE: shutil.rmtree(f, ignore_errors=True)


def main(ask, secret):
    tidy()
    if ask["what"] == "shown": return shown(ask["names"])
    version, path = used()
    list = status(path)
    if ask["what"] == "look":
        there = []
        for a in ask["accounts"]:
            same = [h for h in list if is_it(h, a)]
            there.append(how(same[0]) if same else None)
        return {"version": version, "free": free(), "backup": bool(running(("bztransmit.exe", "bztransmit64.exe"))), "accounts": len(list), "there": there}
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
