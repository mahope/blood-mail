#!/usr/bin/env python3
"""Tries on Windows what the program does while its window is closed: python scripts/background-try.py FOLDER OUT

FOLDER has the programs of a release, and OUT gets what was measured and pictures of the screen. It needs a desktop that nobody uses, makes a store with
invented mail, and starts and ends the app many times. It ends with 1 when something was not as it should be.
"""
import ctypes
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import time
import winreg
from ctypes import wintypes as w

FOLDER, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
APP, MAIL = FOLDER / "mail-app.exe", FOLDER / "mail.exe"
OUT.mkdir(parents=True, exist_ok=True)
HERE = OUT / "work"
STORE = HERE / "mail.db"
U, K, S = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.WinDLL("shell32")
CALL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
U.PostMessageW.argtypes = U.SendMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
U.SendMessageW.restype = ctypes.c_ssize_t
U.IsWindowVisible.argtypes = U.GetWindowTextLengthW.argtypes = (w.HWND,)
U.GetWindow.argtypes = (w.HWND, w.UINT)
U.GetWindow.restype = U.GetForegroundWindow.restype = w.HWND
K.OpenProcess.restype = w.HANDLE
CLOSE, END_SESSION, FROM_ICON = 0x10, 0x16, 0x8001
wrong = []


class Memory(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak", "working", "a", "b", "c", "d", "file", "peak_file", "private")]


class IconAt(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("window", w.HWND), ("id", w.UINT), ("guid", ctypes.c_byte * 16)]


def say(name, ok, more=""):
    print(f"{'ok   ' if ok else 'WRONG'} {name}{': ' + str(more) if more != '' else ''}", flush=True)
    if not ok: wrong.append(name)


def windows(pid):
    """The windows of a process that can be seen, and the hidden one that hears."""
    seen, hears = [], []
    def one(h, _):
        owner = w.DWORD()
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(owner))
        if owner.value != pid: return True
        name = ctypes.create_unicode_buffer(200)
        U.GetClassNameW(w.HWND(h), name, 200)
        if name.value.startswith("mail.window."): hears.append(h)
        elif U.IsWindowVisible(h) and not U.GetWindow(h, 4): seen.append(h)
        return True
    U.EnumWindows(CALL(one), 0)
    return seen, hears


def until(ready, most=20.0):
    end = time.monotonic() + most
    while time.monotonic() < end:
        if ready(): return True
        time.sleep(0.05)
    return bool(ready())


def memory(pid):
    m = Memory()
    m.size = ctypes.sizeof(m)
    h = K.OpenProcess(0x1010, False, pid)
    K.K32GetProcessMemoryInfo(w.HANDLE(h), ctypes.byref(m), m.size)
    n = w.DWORD()
    K.GetProcessHandleCount(w.HANDLE(h), ctypes.byref(n))
    K.CloseHandle(w.HANDLE(h))
    return f"private {m.private // 1048576} MB, in memory {m.working // 1048576} MB, handles {n.value}"


def has_icon(hidden):
    at, where = IconAt(), w.RECT()
    at.size, at.window, at.id = ctypes.sizeof(at), hidden, 1
    return S.Shell_NotifyIconGetRect(ctypes.byref(at), ctypes.byref(where)) == 0


def picture(name):
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(OUT / f"{name}.png")
    except Exception as e: print("no picture", name, type(e).__name__)


def start(*words, play="", **more):
    env = dict(os.environ, MAIL_LOOK="light", **more)
    env.pop("MAIL_PLAY", None)
    if play: env["MAIL_PLAY"] = play
    return subprocess.Popen([str(APP), str(STORE), *words], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(OUT / "said.txt", "ab"))


def opened(p, most=30.0): return until(lambda: len(windows(p.pid)[0]) == 1, most)


def close(p):
    for h in windows(p.pid)[0]: U.PostMessageW(h, CLOSE, 0, 0)
    return until(lambda: not windows(p.pid)[0])


def quit(p):
    """As the menu of the icon, or an installer."""
    began = time.monotonic()
    for h in windows(p.pid)[1]: U.PostMessageW(h, CLOSE, 0, 0)
    try: p.wait(30)
    except subprocess.TimeoutExpired:
        p.kill()
        return None
    return round(time.monotonic() - began, 1)


def mail(*words):
    r = subprocess.run([str(MAIL), "--store", str(STORE), *words], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def choose(**choices): (HERE / "mail.db.choices").write_text("".join(f"{k.replace('_', '-')} {v}\n" for k, v in choices.items()), encoding="ascii")


def whole():
    """The store after the program has ended."""
    c = sqlite3.connect(f"file:{STORE.as_posix()}?mode=ro", uri=True)
    try: return c.execute("PRAGMA quick_check").fetchone()[0], c.execute("PRAGMA user_version").fetchone()[0]
    finally: c.close()


def one_window():
    choose(stays="yes", stay_told="no")
    p = start()
    say("the window opens", opened(p))
    time.sleep(4)
    print("      open:", memory(p.pid))
    picture("1-open")
    hidden = windows(p.pid)[1]
    say("one hidden window hears", len(hidden) == 1)
    say("the icon is there while the window is open", has_icon(hidden[0]))
    U.keybd_event(0x12, 0, 0, 0)
    U.keybd_event(0x12, 0, 2, 0)
    again = start()
    say("a second start ends by itself", until(lambda: again.poll() is not None, 15) and again.returncode == 0, again.returncode)
    say("there is still one window", len(windows(p.pid)[0]) == 1)
    say("the window is in front", until(lambda: U.GetForegroundWindow() in windows(p.pid)[0], 3))

    say("closing takes the window away", close(p))
    time.sleep(3)
    picture("2-closed")
    say("the program goes on", p.poll() is None)
    say("the icon is there", has_icon(hidden[0]))
    time.sleep(5)
    print("      closed:", memory(p.pid))
    say("the first time it is said, and only then", "stay-told yes" in (HERE / "mail.db.choices").read_text())
    code, text = mail("status", "--json")
    say("the daemon answers while there is no window", code == 0, text[:80] if code else "")

    for n in range(6):
        began = time.monotonic()
        if n % 2: again = start()
        else: U.PostMessageW(hidden[0], FROM_ICON, 0, 0x400)
        ok = opened(p)
        took = round((time.monotonic() - began) * 1000)
        time.sleep(1.5)
        if n == 5: picture("3-opened-again")
        if not ok or not close(p): say(f"round {n}", False)
        if n % 2: again.wait(15)
        time.sleep(4)
        print(f"      round {n}: window after {took} ms. Closed again: {memory(p.pid)}")
    say("it is the same program after six rounds", p.poll() is None and windows(p.pid)[1] == hidden)
    # What a new taskbar says to everybody.
    U.SendMessageW(hidden[0], U.RegisterWindowMessageW("TaskbarCreated"), 0, 0)
    say("the icon is there when the taskbar is new", until(lambda: has_icon(hidden[0]), 5))
    U.SendMessageW(hidden[0], END_SESSION, 1, 0)
    time.sleep(2)
    say("the end of the session alone does not hurry anything", p.poll() is None)
    took = quit(p)
    say("quitting ends it", took is not None and p.returncode == 0, f"{took} s, {p.returncode}")
    say("nothing is left beside the store", not list(HERE.glob("mail.db-wal")), [x.name for x in HERE.glob("mail.db*")])
    say("the store is whole", whole()[0] == "ok", whole())


def an_installer():
    p = start()
    opened(p)
    time.sleep(1)
    close(p)
    U.PostMessageW(windows(p.pid)[1][0], END_SESSION, 1, 1)
    say("an installer that asks for the files gets them", until(lambda: p.poll() is not None, 30), p.returncode)


def as_before():
    choose(stays="no")
    p = start()
    opened(p)
    time.sleep(1)
    say("there is no icon when it was not chosen", not has_icon(windows(p.pid)[1][0]))
    close(p)
    say("without the choice closing ends it", until(lambda: p.poll() is not None, 20) and p.returncode == 0, p.returncode)


def by_windows():
    choose(stays="yes", stay_told="yes")
    p = start("--tray")
    say("started by Windows it hears", until(lambda: len(windows(p.pid)[1]) == 1))
    time.sleep(6)
    say("and has no window", not windows(p.pid)[0])
    say("but an icon", has_icon(windows(p.pid)[1][0]))
    print("      never opened:", memory(p.pid))
    code, _ = mail("status", "--json")
    say("the daemon answers", code == 0)
    again = start()
    say("starting it opens the window", opened(p))
    again.wait(15)
    say("quit from the window ends all of it", quit(p) is not None)
    choose(stays="no")
    p = start("--tray")
    say("started by Windows it opens its window when it is not to stay", opened(p))
    quit(p)


def a_draft():
    choose(stays="yes", stay_told="yes")
    p = start(play="new write:Hello_from_a_draft")
    opened(p)
    time.sleep(8)
    picture("4-draft")
    close(p)
    time.sleep(1)
    say("what was written is kept when the window closes", "Hello from a draft" in mail("drafts", "--json")[1], mail("drafts")[1][:200])
    U.PostMessageW(windows(p.pid)[1][0], FROM_ICON, 0, 0x400)
    opened(p)
    time.sleep(1.2)
    picture("4-draft-again")
    quit(p)


def both_at_once():
    for n in range(5):
        two = [start(), start()]
        time.sleep(6)
        left = [p for p in two if p.poll() is None]
        say(f"two starts at once, {n}: one goes on", len(left) == 1 and len(windows(left[0].pid)[0]) == 1, [p.returncode for p in two])
        for p in left: quit(p)


def restarted_at_once():
    p = start()
    opened(p)
    U.PostMessageW(windows(p.pid)[1][0], CLOSE, 0, 0)
    again = start()
    say("started while the last one ends: it ends, and the next has a window", until(lambda: p.poll() is not None and len(windows(again.pid)[0]) == 1, 30), [p.poll(), again.poll()])
    # Both have come before the program looks. To quit is not forgotten.
    choose(stays="yes", stay_told="yes")
    quit(again)
    p = start("--tray")
    until(lambda: len(windows(p.pid)[1]) == 1)
    time.sleep(5)
    U.PostMessageW(windows(p.pid)[1][0], FROM_ICON, 0, 0x400)
    U.PostMessageW(windows(p.pid)[1][0], CLOSE, 0, 0)
    say("asked to open and to quit at once: it quits", until(lambda: p.poll() is not None, 15), p.poll())
    if p.poll() is None: quit(p)
    # Closed in the moment after it was asked for. The window does not come back by itself.
    p = start()
    opened(p)
    time.sleep(2)
    U.PostMessageW(windows(p.pid)[1][0], FROM_ICON, 0, 0x400)
    close(p)
    time.sleep(4)
    say("closed right after it was asked for: it stays closed", p.poll() is None and not windows(p.pid)[0])
    for x in (p, again):
        if x.poll() is None: quit(x)


def run_key():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k: return winreg.QueryValueEx(k, "Blood Mail")[0]
    except FileNotFoundError: return None


def at_start():
    choose(stays="yes", stay_told="yes")
    say("nothing is started from the beginning", run_key() is None)
    p = start(play="settings setting:sign_in_to_windows choice press")
    opened(p)
    until(lambda: run_key() is not None, 25)
    time.sleep(1)
    picture("5-settings")
    command = run_key()
    say("the settings have it started", command == f'"{APP}" "{STORE}" --tray', command)
    quit(p)
    if command is None: return
    p = subprocess.Popen(command, env=dict(os.environ, MAIL_LOOK="light"), stdin=subprocess.DEVNULL)
    time.sleep(6)
    say("the command starts it without a window", p.poll() is None and not windows(p.pid)[0] and len(windows(p.pid)[1]) == 1)
    quit(p)
    p = start(play="settings setting:in_the_background")
    opened(p)
    time.sleep(6)
    picture("5-settings-all")
    quit(p)
    p = start(play="settings setting:background_as_it_was press")
    opened(p)
    until(lambda: run_key() is None, 25)
    say("the settings take it away again", run_key() is None, run_key())
    quit(p)


def main():
    if HERE.exists(): shutil.rmtree(HERE)
    HERE.mkdir()
    subprocess.run([sys.executable, str(pathlib.Path(__file__).parent / "demo-store.py"), str(MAIL), str(STORE)], check=True)
    for part in (one_window, an_installer, as_before, by_windows, a_draft, both_at_once, restarted_at_once, at_start):
        print(f"== {part.__name__}", flush=True)
        try: part()
        except Exception as e: say(part.__name__, False, f"{type(e).__name__}: {e}")
        subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
        time.sleep(1)
    print(f"{len(wrong)} wrong", *wrong, sep="\n  ")
    shutil.rmtree(HERE, ignore_errors=True)
    return 1 if wrong else 0


if __name__ == "__main__": sys.exit(main())
