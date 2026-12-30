#!/usr/bin/env python3
"""Shows invented messages in the real program on Windows, and keeps a picture of the window.

Usage: windows.py FOLDER OUT WORD [PER CENT]. FOLDER has the programs, WORD goes in the names of the pictures. With a number the screen is set to
show everything so much larger first, as an owner does in the settings of Windows. Nothing is fetched.
"""
import ctypes as c
import ctypes.wintypes as w
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
HOME, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
WORD = sys.argv[3]
SCALE = int(sys.argv[4]) if len(sys.argv) > 4 else 100
SHOWN = ("01", "02", "03", "06", "12", "13", "14") if SCALE == 100 else ("01", "03")
u, g = c.windll.user32, c.windll.gdi32
u.SetProcessDpiAwarenessContext.argtypes = [c.c_void_p]
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
for f, r, a in ((u.GetWindowDC, c.c_void_p, [w.HWND]), (u.PrintWindow, w.BOOL, [w.HWND, c.c_void_p, w.UINT]), (g.CreateCompatibleDC, c.c_void_p, [c.c_void_p]),
                (g.CreateCompatibleBitmap, c.c_void_p, [c.c_void_p, c.c_int, c.c_int]), (g.SelectObject, c.c_void_p, [c.c_void_p, c.c_void_p]),
                (g.GetDIBits, c.c_int, [c.c_void_p, c.c_void_p, w.UINT, w.UINT, c.c_void_p, c.c_void_p, w.UINT])):
    f.restype, f.argtypes = r, a


class Mode(c.Structure):
    _fields_ = [("name", w.WCHAR * 32), ("a", w.WORD * 2), ("size", w.WORD), ("extra", w.WORD), ("fields", w.DWORD), ("pos", c.c_long * 2), ("b", w.DWORD * 2), ("c", c.c_short * 5), ("form", w.WCHAR * 32),
                ("log", w.WORD), ("bits", w.DWORD), ("wide", w.DWORD), ("high", w.DWORD), ("flags", w.DWORD), ("often", w.DWORD), ("d", w.DWORD * 8)]


def largest_screen():
    best, n = None, 0
    m = Mode(size=c.sizeof(Mode))
    while u.EnumDisplaySettingsW(None, n, c.byref(m)):
        if m.bits == 32 and (best is None or m.wide * m.high > best[0] * best[1]):
            best = (m.wide, m.high, n)
        n += 1
    if best and u.EnumDisplaySettingsW(None, best[2], c.byref(m)):
        print("screen", best[:2], "said", u.ChangeDisplaySettingsW(c.byref(m), 0))
        time.sleep(2)


def set_scale(want):
    """There is no documented way. These two numbers are what the settings of Windows use, and what came of it is read back afterwards."""
    steps = [100, 125, 150, 175, 200, 225, 250, 300]

    class Path(c.Structure):
        _fields_ = [("from_id", w.DWORD * 2), ("source", w.DWORD), ("rest", w.DWORD * 15)]

    paths, modes = w.UINT(), w.UINT()
    u.GetDisplayConfigBufferSizes(2, c.byref(paths), c.byref(modes))
    p, m = (Path * paths.value)(), (c.c_byte * (64 * modes.value))()
    print("paths", paths.value, "said", u.QueryDisplayConfig(2, c.byref(paths), p, c.byref(modes), m, None))
    if not paths.value:
        return
    got = (c.c_int32 * 8)(-3, 32, *[c.c_int32(x).value for x in (*p[0].from_id, p[0].source)], 0, 0, 0)
    print("asked", u.DisplayConfigGetDeviceInfo(got), "least, now, most", list(got[5:8]))
    put = (c.c_int32 * 6)(-4, 24, got[2], got[3], got[4], steps.index(want) + got[5])
    print("set", u.DisplayConfigSetDeviceInfo(put))
    time.sleep(3)


def window_of(pid):
    found = []

    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(h, _):
        owner = w.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(owner))
        if owner.value == pid and u.IsWindowVisible(h):
            found.append(h)
        return True

    u.EnumWindows(each, 0)
    return found[0] if found else None


def picture(h, path):
    r = w.RECT()
    u.GetWindowRect(h, c.byref(r))
    wide, high = r.right - r.left, r.bottom - r.top
    dc = u.GetWindowDC(h)
    mem = g.CreateCompatibleDC(dc)
    bits = g.CreateCompatibleBitmap(dc, wide, high)
    g.SelectObject(mem, bits)
    ok = u.PrintWindow(h, mem, 2)
    head = struct.pack("<IiiHHIIiiII", 40, wide, -high, 1, 32, 0, 0, 0, 0, 0, 0) + b"\0" * 16
    raw = c.create_string_buffer(wide * high * 4)
    g.GetDIBits(mem, bits, 0, high, raw, c.create_string_buffer(head), 0)
    b = bytearray(raw.raw)
    b[0::4], b[2::4] = b[2::4], b[0::4]
    b[3::4] = b"\xff" * (wide * high)
    rows = b"".join(b"\0" + bytes(b[y * wide * 4:(y + 1) * wide * 4]) for y in range(high))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))
    print(os.path.basename(path), wide, high, "printed", ok, "scale", u.GetDpiForWindow(h) * 100 // 96, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    largest_screen()
    if SCALE != 100:
        set_scale(SCALE)
    base = os.path.join(os.environ["RUNNER_TEMP"], f"looks-{WORD}-{SCALE}")
    subprocess.run([sys.executable, f"{HERE}/mails.py", f"{base}/made"], check=True)
    for name in sorted(f[:-4] for f in os.listdir(f"{base}/made") if f.endswith(".eml") and f[:2] in SHOWN):
        home = f"{base}/{name}"
        os.makedirs(f"{home}/eml")
        shutil.copy(f"{base}/made/{name}.eml", f"{home}/eml/")
        env = dict(os.environ, USERPROFILE=home, APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l", MAIL_LOOK="light", MAIL_PLAY="open")
        for d in ("a", "l"):
            os.makedirs(f"{home}/{d}")
        subprocess.run([f"{HOME}/mail.exe", "--store", f"{home}/mail.db", "import", "--account", "home", "--address", "ida@example.com", f"{home}/eml"], env=env, check=True)
        p = subprocess.Popen([f"{HOME}/mail-app.exe", f"{home}/mail.db"], env=env)
        h = None
        for _ in range(120):
            h = window_of(p.pid)
            if h or p.poll() is not None:
                break
            time.sleep(0.25)
        if h:
            u.SetWindowPos(h, 0, 0, 0, 1400 * SCALE // 100, 1040 * SCALE // 100, 0x0404)
            time.sleep(7)
            picture(h, f"{OUT}/{name}-{WORD}{'' if SCALE == 100 else f'-{SCALE}'}.png")
        else:
            print(name, "no window", p.poll())
        p.terminate()
        p.wait(20)


main()
