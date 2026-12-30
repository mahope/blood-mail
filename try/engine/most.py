#!/usr/bin/env python3
"""Runs a program on Windows and says the most memory it held."""
import ctypes
import ctypes.wintypes as w
import subprocess
import sys


class Held(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "most", "now", "a", "b", "c", "d", "pages", "most_pages")]


p = subprocess.Popen(sys.argv[1:])
p.wait()
held = Held()
held.cb = ctypes.sizeof(held)
ask = ctypes.WinDLL("psapi").GetProcessMemoryInfo
ask.argtypes = [w.HANDLE, ctypes.POINTER(Held), w.DWORD]
if ask(int(p._handle), ctypes.byref(held), held.cb):
    print(f"most memory {held.most / 1e6:.0f} MB, of its own {held.most_pages / 1e6:.0f} MB", flush=True)
sys.exit(p.returncode)
