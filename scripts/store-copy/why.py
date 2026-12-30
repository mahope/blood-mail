# Finds out why the folder could not be closed to others. Only for a machine that is thrown away.
import ctypes, os, pathlib, subprocess, sys
top = pathlib.Path(sys.argv[1])
top.mkdir(parents=True)
S = r"C:\Windows\System32" + "\\"
def back():
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    return k.SetPriorityClass(k.GetCurrentProcess(), 0x00100000)
def go(name, flags):
    f = top / name
    f.mkdir()
    print(name, "parent", subprocess.run([S + "icacls.exe", str(top)], capture_output=True, text=True).stdout.replace(chr(10), " | "), flush=True)
    for call in (["whoami.exe", "/user", "/fo", "csv", "/nh"], ["icacls.exe", str(f), "/inheritance:r", "/grant:r", f"*{SID}:(OI)(CI)F"], ["icacls.exe", str(f)]):
        try: r = subprocess.run([S + call[0], *call[1:]], capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=flags)
        except Exception as e: print(name, call[0], type(e).__name__, flush=True); continue
        print(name, call[0], r.returncode, len(r.stdout), r.stdout.count(b":("), r.stdout[-170:] if call[0] == "icacls.exe" else b"", flush=True)
SID = subprocess.run([S + "whoami.exe", "/user", "/fo", "csv", "/nh"], capture_output=True).stdout.decode().strip().split('"')[3]
go("plain", 0)
go("hidden", 0x08000000)
print("back", back(), flush=True)
go("plain-back", 0)
go("hidden-back", 0x08000000)
