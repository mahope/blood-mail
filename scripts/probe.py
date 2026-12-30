# Finds out how a console window can be closed from another program as with the cross in its corner.
import ctypes, subprocess, sys, tempfile, time, pathlib
from ctypes import wintypes as w
k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32", use_last_error=True)
if len(sys.argv) > 1:
    pid, how = int(sys.argv[1]), sys.argv[2]
    k.GetConsoleWindow.restype = ctypes.c_void_p
    log = []
    k.FreeConsole()
    log.append(("attach", k.AttachConsole(pid)))
    h = ctypes.c_void_p(k.GetConsoleWindow())
    name, owner = ctypes.create_unicode_buffer(99), w.DWORD()
    u.GetClassNameW(h, name, 99)
    u.GetWindowThreadProcessId(h, ctypes.byref(owner))
    log += [("window", h.value), ("class", name.value), ("shown", u.IsWindowVisible(h)), ("owner", owner.value, pid)]
    if how != "wait": k.FreeConsole()
    r = u.PostMessageW(h, 0x112, 0xF060, 0) if how == "sys" else u.EndTask(h, False, False) if how == "end" else u.PostMessageW(h, 0x10, 0, 0)
    log.append(("sent", r, ctypes.get_last_error()))
    if how == "wait": time.sleep(3)
    pathlib.Path(tempfile.gettempdir(), "probe.txt").write_text(str(log))
    sys.exit(0)
child = "import time,os,sys;open(sys.argv[1],'w').write(str(os.getpid()));time.sleep(40)"
f = pathlib.Path(tempfile.gettempdir()) / "pid.txt"
for how in "post", "wait", "sys", "end":
    f.unlink(missing_ok=True)
    c = pathlib.Path(tempfile.gettempdir()) / "x.cmd"
    s = pathlib.Path(tempfile.gettempdir()) / "x.py"
    s.write_text(child)
    c.write_text(f'@echo off\r\n"{sys.executable}" -I "{s}" "{f}"\r\npause\r\n')
    subprocess.run(["cmd", "/c", "start", "", str(c)])
    time.sleep(3)
    pid = f.read_text()
    subprocess.run([sys.executable, __file__, pid, how])
    began = time.time()
    alive = lambda: f" {pid} " in subprocess.run(["tasklist", "/NH", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
    while alive() and time.time() - began < 12: time.sleep(0.2)
    print(how, "alive" if alive() else f"gone after {time.time() - began:.1f} s", pathlib.Path(tempfile.gettempdir(), "probe.txt").read_text(), flush=True)
