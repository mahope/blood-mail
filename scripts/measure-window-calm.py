#!/usr/bin/env python3
"""Measures on Windows how long the window does not answer: python measure-window.py BENCH MESSAGES NAME=APP=MAIL...

Another program asks the window for nothing at all, again and again, and the answer comes when the window takes in what has come. So the longest
answer is the longest turn that somebody could notice. It needs a desktop that nobody uses. The mail is invented.
"""
import ctypes
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes as w

BENCH, COUNT = os.path.abspath(sys.argv[1]), sys.argv[2]
APPS = [(n, os.path.abspath(a), os.path.abspath(c)) for n, a, c in (x.split("=") for x in sys.argv[3:])]
WORDS = ["kølrod", "faktura", "next week"]
LIMIT = 100.0
U = ctypes.WinDLL("user32", use_last_error=True)
CALL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
U.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
U.SendMessageTimeoutW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, ctypes.POINTER(ctypes.c_size_t))
U.SendMessageTimeoutW.restype = ctypes.c_ssize_t
U.GetWindow.argtypes = (w.HWND, w.UINT)
U.GetWindow.restype = w.HWND
KEY_DOWN, KEY_UP, WHEEL, DOWN = 0x100, 0x101, 0x20A, 0x28


def window_of(pid):
    seen = []
    def one(h, _):
        owner = w.DWORD()
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(owner))
        name = ctypes.create_unicode_buffer(200)
        U.GetClassNameW(w.HWND(h), name, 200)
        if owner.value == pid and not name.value.startswith("mail.window.") and U.IsWindowVisible(w.HWND(h)) and not U.GetWindow(h, 4): seen.append(h)
        return True
    U.EnumWindows(CALL(one), 0)
    return seen[0] if len(seen) == 1 else None


def script():
    out = []
    for word in WORDS:
        out.append("palette")
        out += ["type:" + word[:n].replace(" ", "_") for n in range(1, len(word) + 1) if word[n - 1] != " "]
        out += ["run", "down", "down", "back"]
    # The last search stays, to roll in.
    return out + ["palette", "type:faktura", "run"]


def at(all_, part): return sorted(all_)[min(len(all_) - 1, int(len(all_) * part))]


def tell(name, took):
    if not took: return print(f"  {name}: nothing was measured", flush=True)
    late = sum(1 for t in took if t > LIMIT)
    print(f"  {name}: p50 {at(took, .5):.1f} ms, p99 {at(took, .99):.1f} ms, worst {max(took):.1f} ms, over {LIMIT:.0f} ms {late} times ({len(took)} questions)", flush=True)


def round_of(name, app, mail, store, home, env):
    steps = script()
    env = dict(env, MAIL_LOOK="light", MAIL_TIMES="1", MAIL_PLAY=" ".join(steps))
    p = subprocess.Popen([app, store], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    lines, pings, going = [], [], [True]

    def hear():
        for line in p.stderr: lines.append((time.perf_counter(), line.decode("utf-8", "replace").strip()))

    def ask(h):
        got = ctypes.c_size_t()
        while going[0]:
            began = time.perf_counter()
            ok = U.SendMessageTimeoutW(h, 0, 0, 0, 0, 10000, ctypes.byref(got))
            if ok: pings.append((began, (time.perf_counter() - began) * 1000))
            time.sleep(0.004)

    threading.Thread(target=hear, daemon=True).start()
    try:
        end = time.monotonic() + 60
        h = None
        while h is None and time.monotonic() < end:
            h = window_of(p.pid)
            time.sleep(0.02)
        if h is None: raise SystemExit(f"FAIL: {name} has no window")
        threading.Thread(target=ask, args=(h,), daemon=True).start()
        opened = time.perf_counter()
        played = lambda: [x for x in lines if "answered after" in x[1]]
        end = time.monotonic() + 240
        while len(played()) < len(steps) and time.monotonic() < end and p.poll() is None: time.sleep(0.1)
        if len(played()) < len(steps): print(f"FAIL: {name} did {len(played())} of {len(steps)} steps", flush=True)
        typed = time.perf_counter()
        # As when somebody presses a key again and again, and then rolls.
        for _ in range(80):
            U.PostMessageW(h, KEY_DOWN, DOWN, 0x01500001)
            time.sleep(0.15)
        U.PostMessageW(h, KEY_UP, DOWN, 0xC1500001)
        rect = w.RECT()
        U.GetWindowRect(w.HWND(h), ctypes.byref(rect))
        x, y = rect.left + 420, (rect.top + rect.bottom) // 2
        for _ in range(60):
            U.PostMessageW(h, WHEEL, (-120 & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
            time.sleep(0.15)
        rolled = time.perf_counter()
        picture(home, name)
        for n in range(12):
            f = pathlib.Path(home, f"{name}-{n}.eml")
            f.write_text(f"From: Ida <ida@example.test>\nDate: Wed, 30 Dec 2026 12:00:{n:02} +0000\nMessage-ID: <{name.replace(' ', '-')}{n}@example.test>\nSubject: faktura {n}\n\nA new faktura.\n", encoding="ascii")
            r = subprocess.run([mail, "--store", store, "import", str(f), "--unread"], env=env, capture_output=True, text=True, encoding="utf-8")
            if r.returncode or "added 1" not in r.stdout: print("FAIL: no new mail:", (r.stdout + r.stderr)[:200], flush=True)
            for _ in range(8):
                U.PostMessageW(h, KEY_DOWN, DOWN, 0x01500001)
                time.sleep(0.15)
        fetched = time.perf_counter()
        time.sleep(3)
        rest = time.perf_counter()
        time.sleep(5)
        going[0] = False
        time.sleep(0.3)
        print(f"== {name}", flush=True)
        for what, a, b in [("the window opens and typing, Enter and going down", opened, typed), ("rolling down the list", typed, rolled), ("new mail comes meanwhile", rolled, fetched), ("at rest", rest, rest + 5)]:
            tell(what, [t for s, t in pings if a <= s < b])
            turns = [[int(x) / 1000 for x in line.split()[1:5]] + [int(line.split()[5])] for s, line in lines if a <= s < b and line.startswith("turn ")]
            if turns:
                parts = [f"{n} p50 {at(c, .5):.0f}, worst {max(c):.0f}" for n, c in zip(("what came in", "what to show", "drawing", "our other work"), zip(*turns))]
                print(f"    {len(turns)} turns over 20 ms, worst {max(sum(t[:4]) for t in turns):.0f} ms, at most {max(t[4] for t in turns)} events in one: " + "; ".join(parts), flush=True)
                own = [t[0] + t[1] + t[3] for t in turns]
                print(f"    without the drawing: p50 {at(own, .5):.0f} ms, worst {max(own):.0f} ms, over {LIMIT:.0f} ms {sum(1 for t in own if t > LIMIT)} times; the slowest " + ", ".join("/".join(f"{p:.0f}" for p in t[:4]) + f" with {t[4]} events" for t in sorted(turns, key=lambda t: sum(t[:4]), reverse=True)[:4]), flush=True)
        slow = sorted([(t, s) for s, t in pings], reverse=True)[:6]
        for t, s in slow:
            # The step after which nothing had been drawn yet.
            done = len([1 for x in played() if x[0] < s])
            print(f"    {t:.1f} ms in step {done + 1}: {steps[done] if done < len(steps) else 'after the steps'}", flush=True)
        for what in ["type", "run", "down", "back", "palette"]:
            took = [int(x[1].split("answered after ")[1].split(" us")[0]) / 1000 for x in played() if x[1].startswith(what + ":")]
            drew = [int(x[1].split("drawn after ")[1].split(" us")[0]) / 1000 for x in played() if x[1].startswith(what + ":")]
            if took: print(f"  {what}: all is answered after p50 {at(took, .5):.0f} ms, worst {max(took):.0f} ms, and drawn after worst {max(drew):.0f} ms ({len(took)} times)", flush=True)
        for x in lines:
            if x[1].startswith("start:"): print("  " + x[1], flush=True)
        drawn(name, steps, lines)
    finally:
        going[0] = False
        p.kill()
        p.wait(30)
        time.sleep(1)


def drawn(name, steps, lines):
    """When the first of what a step asked for was seen, by the clock in the window."""
    os.makedirs("said", exist_ok=True)
    pathlib.Path("said", name.replace(" ", "-") + ".txt").write_text("\n".join(x[1] for x in lines), encoding="utf-8")
    n, by, keys = -1, {}, []
    for _, line in lines:
        if line.startswith("begin "): n += 1
        got = re.match(r"seen after (\d+) us: lines (\d+) hits (\d+) for (\d+) of (\d+) letters (\d+) open (\w+) counted (\w+) unnamed (\d+)", line)
        if got and 0 <= n < len(steps): by.setdefault(n, []).append((int(got[1]) / 1000, *(int(x) for x in got.groups()[1:6]), got[7] == "true", got[8] == "true", int(got[9])))
    first = lambda all_, fits: next((x[0] for x in all_ if fits(x)), None)
    ms = lambda t: "never" if t is None else f"{t:.0f} ms"
    word = ""
    for n, step in enumerate(steps):
        all_ = by.get(n, [])
        if step.startswith("type:"):
            word = step[5:]
            t = first(all_, lambda x: x[3] == x[4])
            if t is not None: keys.append(t)
        if step == "run":
            left = [x[8] for x in all_ if x[1] > 8]
            print(f"  Enter on {word}: the message {ms(first(all_, lambda x: x[5] > 0))}, the page {ms(first(all_, lambda x: x[1] > 8))}, the number {ms(first(all_, lambda x: x[7]))}, all the names {ms(first(all_, lambda x: x[1] > 8 and x[8] == 0))}, lines {max([x[1] for x in all_] or [0])}, without a name at first {left[0] if left else 0}", flush=True)
    if keys: print(f"  what was found is seen after a key: p50 {at(keys, .5):.0f} ms, p95 {at(keys, .95):.0f} ms, worst {max(keys):.0f} ms ({len(keys)} keys)", flush=True)


def picture(home, name):
    try:
        from PIL import ImageGrab
        os.makedirs("pictures", exist_ok=True)
        ImageGrab.grab().save(os.path.join("pictures", name.replace(" ", "-") + ".png"))
    except Exception as e: print("no picture", type(e).__name__, flush=True)


def main():
    home = tempfile.mkdtemp(prefix="data-")
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True, env=env)
        for n in (1, 2):
            for name, app, mail in APPS: round_of(f"{name} {n}", app, mail, store, home, env)
    finally: shutil.rmtree(home, ignore_errors=True)


main()
