

# This part is put after pc.py in place of its last line. It only looks: whether the program is ready for one more account. It answers with yes and
# no, numbers and fixed words. Nothing that is written or shown in the window leaves the hidden task.
INPUT = r"""
import ctypes, json
from ctypes import wintypes as w
U, K = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
class Last(ctypes.Structure): _fields_ = [("size", w.UINT), ("time", w.DWORD)]
U.GetForegroundWindow.restype = ctypes.c_void_p
U.GetWindowThreadProcessId.argtypes = (ctypes.c_void_p, ctypes.POINTER(w.DWORD))
l, pid = Last(ctypes.sizeof(Last), 0), w.DWORD()
if not U.GetLastInputInfo(ctypes.byref(l)): raise OSError
U.GetWindowThreadProcessId(U.GetForegroundWindow(), ctypes.byref(pid))
print(json.dumps({"idle": ((K.GetTickCount() - l.time) & 0xFFFFFFFF) // 1000, "front": pid.value}))
"""

# A message that is being written has a field called "Subject" and one called "Message".
WRITES = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [Windows.Automation.AutomationElement]
$n = 0; $found = $false
foreach ($top in $A::RootElement.FindAll('Children', (New-Object Windows.Automation.PropertyCondition($A::ProcessIdProperty, WINDOW)))) {
  $n++
  foreach ($name in 'Subject', 'Message') { if ($top.FindFirst('Descendants', (New-Object Windows.Automation.PropertyCondition($A::NameProperty, $name)))) { $found = $true } }
}
if ($n -eq 0) { throw 'no window' }
if ($found) { 'true' } else { 'false' }
"""


def open_for(pid):
    """Seconds since the program with this number was started."""
    h = K.OpenProcess(0x1000, False, pid)
    if not h: raise Stop("the window does not run")
    try:
        t = [w.FILETIME() for _ in range(4)]
        K.GetProcessTimes.argtypes = (w.HANDLE, *[ctypes.POINTER(w.FILETIME)] * 4)
        if not K.GetProcessTimes(h, *map(ctypes.byref, t)): raise Stop("the window does not run")
        return int(time.time() - ((t[0].dwHighDateTime << 32 | t[0].dwLowDateTime) / 1e7 - 11644473600))
    finally: K.CloseHandle(h)


def in_session(line):
    r = through_pipe(line, b"", True)
    if r["code"] != 0 or r["whole"] is None: raise Stop("ready")
    return r["whole"]


def ready(ask):
    r = look({"what": "look", "accounts": ask["accounts"]}, b"")
    pid = window()
    r["open"] = open_for(pid) if pid else 0
    r["quiet"] = False
    # Nothing more is asked in the owner's session when it is not to be now anyway.
    if r["open"] < 120 or r["free"] < ask["room"]: return r
    i = in_session([str(pathlib.Path(getattr(sys, "_base_executable", None) or sys.executable).with_name("python.exe")), "-I", "-X", "utf8", "-c", INPUT])
    if i["idle"] < 120 and i["front"] == pid: return r
    power = str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")
    r["quiet"] = in_session([power, "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.b64encode(WRITES.replace("WINDOW", str(pid)).encode("utf-16-le")).decode()]) is False
    return r


look, main = main, lambda ask, secret: ready(ask) if ask["what"] == "ready" else look(ask, secret)
