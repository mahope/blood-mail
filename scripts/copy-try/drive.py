"""Uses the real window on Windows with a real mouse and keyboard: marks words, copies, saves files and drags one out.

drive.py APP STORE OUT. Prints what the clipboard and the disk got. Only for a computer that is thrown away.
"""
import ctypes
import os
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import pythoncom
import uiautomation as reader
import win32api
import win32clipboard as cb
import win32con
import win32gui
from PIL import ImageGrab
from win32com.server.util import wrap

APP, STORE, OUT = (os.path.abspath(a) for a in sys.argv[1:4])
os.makedirs(OUT, exist_ok=True)
ctypes.windll.shcore.SetProcessDpiAwareness(2)
bad = []


def check(ok, what, more=""):
    print(("ok    " if ok else "WRONG ") + what + (f": {more!r}" if more != "" else ""), flush=True)
    if not ok:
        bad.append(what)


def shot(name):
    time.sleep(0.5)
    ImageGrab.grab().save(f"{OUT}/{name}.png")


def to(x, y, steps=8):
    a, b = win32api.GetCursorPos()
    for i in range(1, steps + 1):
        win32api.SetCursorPos((a + (x - a) * i // steps, b + (y - b) * i // steps))
        win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 0, 0)
        time.sleep(0.02)


DOWN = {"left": win32con.MOUSEEVENTF_LEFTDOWN, "right": win32con.MOUSEEVENTF_RIGHTDOWN}
UP = {"left": win32con.MOUSEEVENTF_LEFTUP, "right": win32con.MOUSEEVENTF_RIGHTUP}


def click(x, y, button="left", times=1):
    to(x, y)
    for _ in range(times):
        win32api.mouse_event(DOWN[button], 0, 0)
        time.sleep(0.04)
        win32api.mouse_event(UP[button], 0, 0)
        time.sleep(0.06)
    time.sleep(0.4)


def drag(x, y, p, q, wait=0.3):
    to(x, y)
    win32api.mouse_event(DOWN["left"], 0, 0)
    time.sleep(0.1)
    to(x + (12 if p > x else -12), y, 3)
    time.sleep(wait)
    to(p, q, 20)
    time.sleep(0.3)
    win32api.mouse_event(UP["left"], 0, 0)
    time.sleep(0.5)


KEYS = {"ctrl": 0x11, "shift": 0x10, "esc": 0x1B, "enter": 0x0D, "down": 0x28, "up": 0x26, "left": 0x25, "right": 0x27, "f10": 0x79, "apps": 0x5D, "alt": 0x12, "end": 0x23, "tab": 9}


def key(what):
    codes = [KEYS.get(k) or ord(k.upper()) for k in what.split("+")]
    for c in codes:
        win32api.keybd_event(c, win32api.MapVirtualKey(c, 0), 0, 0)
    for c in reversed(codes):
        win32api.keybd_event(c, win32api.MapVirtualKey(c, 0), win32con.KEYEVENTF_KEYUP, 0)
    time.sleep(0.4)


def names(top=0):
    """Everything that a screen reader finds in the window: its name and where it is."""
    out, todo = [], [reader.ControlFromHandle(top or win32gui.GetForegroundWindow())]
    while todo:
        one = todo.pop()
        r = one.BoundingRectangle
        if one.Name and r.right > r.left and r.bottom > r.top:
            out.append((one.Name, (r.left, r.top, r.right, r.bottom)))
        todo += one.GetChildren()
    return out


def seen(name, among=(0, 5000), wait=5.0, top=0):
    """Where the thing with this name is. One that is called exactly that comes first, then one that begins with it, and the first from the top."""
    until = time.time() + wait
    while True:
        all_ = names(top)
        for fits in (lambda n: n == name, lambda n: n.startswith(name)):
            some = [r for n, r in all_ if fits(n) and among[0] <= r[0] < among[1]]
            if some:
                return min(some, key=lambda r: (r[1], r[0]))
        if time.time() > until:
            print("names:", [n for n, _ in all_][:80], flush=True)
            return None
        time.sleep(0.3)


def mid(name, **more):
    r = seen(name, **more)
    check(r is not None, f"a screen reader finds {name!r}")
    if r is None:
        print("wrong:", bad)
        os._exit(1)
    return (r[0] + r[2]) // 2, (r[1] + r[3]) // 2


def spot(dx, dy):
    """A place in the message: so far from the left of the line that says who it is to, and so far under its middle."""
    r = seen("To me@example.org")
    if r is None:
        mid("To me@example.org")
    return r[0] + dx, (r[1] + r[3]) // 2 + dy


def types(text):
    for ch in text:
        for up in (0, 2):
            class K(ctypes.Structure):
                _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

            class U(ctypes.Union):
                _fields_ = [("k", K), ("pad", ctypes.c_byte * 32)]

            class I(ctypes.Structure):
                _fields_ = [("type", wintypes.DWORD), ("u", U)]
            i = I(1, U(k=K(0, ord(ch), 4 | up, 0, 0)))
            ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(I))
        time.sleep(0.01)
    time.sleep(0.3)


def board():
    """What is on the clipboard: words, HTML with what is marked in it, PNG and whether there are dots."""
    for _ in range(20):
        try:
            cb.OpenClipboard()
            break
        except Exception:
            time.sleep(0.1)
    try:
        text = cb.GetClipboardData(cb.CF_UNICODETEXT) if cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT) else ""
        kind, png = cb.RegisterClipboardFormat("HTML Format"), cb.RegisterClipboardFormat("PNG")
        html = cb.GetClipboardData(kind) if cb.IsClipboardFormatAvailable(kind) else b""
        picture = cb.GetClipboardData(png) if cb.IsClipboardFormatAvailable(png) else b""
        dots = bool(cb.IsClipboardFormatAvailable(cb.CF_DIB))
    finally:
        cb.CloseClipboard()
    part = ""
    if html:
        n = {k.decode(): int(v) for k, v in re.findall(rb"(\w+):(\d{10})", html)}
        part = html[n["StartFragment"]:n["EndFragment"]].decode()
        whole = html[n["StartHTML"]:n["EndHTML"]]
        check(whole.startswith(b"<html>") and whole.rstrip(b"\0").endswith(b"</html>"), "the numbers in the header of the HTML are right")
    return text, part, picture, dots


def empty():
    cb.OpenClipboard()
    cb.EmptyClipboard()
    cb.CloseClipboard()


class Drop:
    """A window beside the program that files can be dropped on."""
    _com_interfaces_ = [pythoncom.IID_IDropTarget]
    _public_methods_ = ["DragEnter", "DragOver", "DragLeave", "Drop"]
    got = []

    def DragEnter(self, data, keys, point, effect):
        return 1

    def DragOver(self, keys, point, effect):
        return 1

    def DragLeave(self):
        pass

    def Drop(self, data, keys, point, effect):
        medium = data.GetData((win32con.CF_HDROP, None, pythoncom.DVASPECT_CONTENT, -1, pythoncom.TYMED_HGLOBAL))
        from win32com.shell import shell
        Drop.got = [shell.DragQueryFileW(medium.data_handle, i) for i in range(shell.DragQueryFileW(medium.data_handle, -1))]
        Drop.said = [open(p, "rb").read() for p in Drop.got]
        return 1


def target():
    pythoncom.OleInitialize()
    w = win32gui.CreateWindowEx(win32con.WS_EX_TOPMOST, "STATIC", "drop here", win32con.WS_POPUP | win32con.WS_VISIBLE | 0x100, 20, 820 if win32api.GetSystemMetrics(1) > 900 else 640, 160, 100, 0, 0, 0, None)
    pythoncom.RegisterDragDrop(w, wrap(Drop(), pythoncom.IID_IDropTarget))
    Drop.at = win32gui.GetWindowRect(w)
    win32gui.PumpMessages()


def dialog():
    """Waits for a dialog of the system in front."""
    for _ in range(40):
        w = win32gui.GetForegroundWindow()
        if win32gui.GetClassName(w) == "#32770":
            time.sleep(1.0)
            return win32gui.GetWindowText(w)
        time.sleep(0.25)
    return ""


def files(folder):
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def main():
    papers = os.path.join(OUT, "papers")
    os.makedirs(papers)
    print("screen", win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))
    p = subprocess.Popen([APP, STORE], env=dict(os.environ, MAIL_LOOK=os.environ.get("TRY_LOOK", "light")))
    w = 0
    for _ in range(120):
        found = []
        win32gui.EnumWindows(lambda h, _: found.append(h) if win32gui.IsWindowVisible(h) and "Blood Mail" in win32gui.GetWindowText(h) else None, None)
        if found or p.poll() is not None:
            w = found[0] if found else 0
            break
        time.sleep(0.25)
    if not w:
        raise SystemExit(f"no window, {p.poll()}")
    win32gui.MoveWindow(w, 0, 0, 1000, 620, True)
    time.sleep(3)
    click(500, 10)
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.environ.get("TRY_STEPS", "steps.py"))).read(), dict(globals(), papers=papers, w=w, p=p))
    p.terminate()
    print("wrong:", bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    threading.Thread(target=target, daemon=True).start()
    main()
