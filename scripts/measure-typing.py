#!/usr/bin/env python3
"""Measures on Windows how long it takes from a key until what was found is seen, and how long the window does not answer meanwhile:
python measure-typing.py BENCH MESSAGES NAME=APP=MAIL. The newest first and the best first, while the index is made and with the index in MEASURE_INDEX.

Another program asks the window for nothing at all, again and again, and the answer comes when the window takes in what has come. So the longest
answer is the longest turn that somebody could notice. It needs a desktop that nobody uses. The mail is invented.
"""
import ctypes
import json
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
WORDS = ["kølrod", "faktura", "next week", "soeren", "meeting with søren", "kielrod anchor", "capstan", "report", "from:bjoern", "fatkura", "meetnig", "sørne", "zzxxyy"]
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
    return out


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
        end = time.monotonic() + 600
        while len(played()) < len(steps) and time.monotonic() < end and p.poll() is None: time.sleep(0.1)
        if len(played()) < len(steps): print(f"FAIL: {name} did {len(played())} of {len(steps)} steps", flush=True)
        typed = time.perf_counter()
        going[0] = False
        time.sleep(0.3)
        print(f"== {name}", flush=True)
        tell("the window answers, all the time", [t for s, t in pings if opened <= s < typed])
        # Each step begins with a line of its own. What was asked while it was done counts for it.
        begins = [x[0] for x in lines if x[1].startswith("begin ")] + [typed]
        kinds = [x[1][6:] for x in lines if x[1].startswith("begin ")]
        for kind in ("type", "run", "down", "back", "palette"):
            tell(f"the window answers, {kind}", [t for s, t in pings if any(k == kind and a <= s < b for k, a, b in zip(kinds, begins, begins[1:]))])
        for t, s in sorted([(t, s) for s, t in pings], reverse=True)[:6]:
            done = len([1 for x in played() if x[0] < s])
            print(f"    {t:.1f} ms in step {done + 1}: {steps[done] if done < len(steps) else 'after the steps'}", flush=True)
        for what in ["type", "run", "down", "back", "palette"]:
            took = [int(x[1].split("answered after ")[1].split(" us")[0]) / 1000 for x in played() if x[1].startswith(what + ":")]
            drew = [int(x[1].split("drawn after ")[1].split(" us")[0]) / 1000 for x in played() if x[1].startswith(what + ":")]
            if took: print(f"  {what}: all is answered after p50 {at(took, .5):.0f} ms, worst {max(took):.0f} ms, and drawn after worst {max(drew):.0f} ms ({len(took)} times)", flush=True)
        for x in lines:
            if x[1].startswith("start:"): print("  " + x[1], flush=True)
        drawn(name, steps, lines)
        r = subprocess.run([mail, "--store", store, "search", "capstan", "--threads", "--limit", "9", "--json"], env=env, capture_output=True, text=True, encoding="utf-8")
        print("  then it says:", json.loads(r.stdout or "{}").get("missing"), r.stderr.strip()[:200], flush=True)
    finally:
        going[0] = False
        p.kill()
        p.wait(30)
        time.sleep(1)


def drawn(name, steps, lines):
    """When the first of what a step asked for was seen, by the clock in the window."""
    os.makedirs("said", exist_ok=True)
    pathlib.Path("said", name.replace(" ", "-").replace(",", "") + ".txt").write_text("\n".join(x[1] for x in lines), encoding="utf-8")
    n, by, keys = -1, {}, []
    for _, line in lines:
        if line.startswith("begin "): n += 1
        got = re.match(r"seen after (\d+) us: lines (\d+) hits (\d+) for (\d+) of (\d+) letters (\d+) open (\w+) counted (\w+) unnamed (\d+)", line)
        if got and 0 <= n < len(steps): by.setdefault(n, []).append((int(got[1]) / 1000, *(int(x) for x in got.groups()[1:6]), got[7] == "true", got[8] == "true", int(got[9])))
    first = lambda all_, fits: next((x[0] for x in all_ if fits(x)), None)
    ms = lambda t: "never" if t is None else f"{t:.0f} ms"
    word, lost = "", []
    for n, step in enumerate(steps):
        all_ = by.get(n, [])
        if step.startswith("type:"):
            word = step[5:]
            t = first(all_, lambda x: x[3] == x[4])
            if t is None: lost.append(word)
            else: keys.append(t)
        if step == "run":
            left = [x[8] for x in all_ if x[1] > 8]
            print(f"  Enter on {word}: the message {ms(first(all_, lambda x: x[5] > 0))}, the page {ms(first(all_, lambda x: x[1] > 8))}, the number {ms(first(all_, lambda x: x[7]))}, all the names {ms(first(all_, lambda x: x[1] > 8 and x[8] == 0))}, lines {max([x[1] for x in all_] or [0])}, without a name at first {left[0] if left else 0}", flush=True)
    if lost: print(f"  nothing new was seen after {len(lost)} keys: {' '.join(lost)}", flush=True)
    if keys: print(f"  what was found is seen after a key, over 200 ms {sum(k > 200 for k in keys)} times, over 400 ms {sum(k > 400 for k in keys)} times: p50 {at(keys, .5):.0f} ms, p95 {at(keys, .95):.0f} ms, worst {max(keys):.0f} ms ({len(keys)} keys)", flush=True)


def picture(home, name):
    try:
        from PIL import ImageGrab
        os.makedirs("pictures", exist_ok=True)
        ImageGrab.grab().save(os.path.join("pictures", name.replace(" ", "-").replace(",", "") + ".png"))
    except Exception as e: print("no picture", type(e).__name__, flush=True)


def main():
    home = tempfile.mkdtemp(prefix="data-")
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True, env=env)
        name, app, mail = APPS[0]
        # As the owner does it.
        said = subprocess.run([mail, "--store", store, "search-all", "on"], env=env, capture_output=True, text=True, encoding="utf-8")
        if said.returncode: raise SystemExit("FAIL: " + said.stderr)
        ready = os.environ["MEASURE_INDEX"]
        for made in (False, True):
            for end in ("", "-wal", "-shm"):
                # The process that had it can take a moment to end.
                for _ in range(100):
                    try: os.path.exists(store + ".search" + end) and os.remove(store + ".search" + end); break
                    except PermissionError: time.sleep(0.2)
                if made and os.path.exists(ready + end): shutil.copyfile(ready + end, store + ".search" + end)
            if made and not os.path.exists(store + ".search"): raise SystemExit("FAIL: there is no index")
            for n in (1, 2):
                for best in (False, True):
                    pathlib.Path(store + ".choices").write_text(f"best-first {'yes' if best else 'no'}\n", encoding="ascii")
                    round_of(f"{'best' if best else 'newest'} first, {'with the index' if made else 'while it is made'} {n}", app, mail, store, home, env)
    finally: shutil.rmtree(home, ignore_errors=True)


main()
