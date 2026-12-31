#!/usr/bin/env python3
"""Measures on Windows how long the window does not answer: python measure-window-rounds.py BENCH MESSAGES NAME=APP=MAIL...

ROUNDS is "fill", or the rounds to do now, as "1 2", and KEY_MS is the time between two keys.
The versions take turns: A B, then B A, and so on. The first round of each is only to warm up. Every round is written down when it is done.

Another program asks the window for nothing at all, again and again, and the answer comes when the window takes in what has come. So the longest
answer is the longest turn that somebody could notice. It needs a desktop that nobody uses. The mail is invented.
"""
import ctypes
import json
import os
import pathlib
import re
import shutil
import statistics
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
PACE = int(os.environ.get("KEY_MS", "150")) / 1000
HOME = os.path.join(tempfile.gettempdir(), "stores")
NUMBERS = "numbers.json"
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
            if going[0]: pings.append((began, (time.perf_counter() - began) * 1000))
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
        for _ in range(int(12 / PACE)):
            U.PostMessageW(h, KEY_DOWN, DOWN, 0x01500001)
            time.sleep(PACE)
        U.PostMessageW(h, KEY_UP, DOWN, 0xC1500001)
        rect = w.RECT()
        U.GetWindowRect(w.HWND(h), ctypes.byref(rect))
        x, y = rect.left + 420, (rect.top + rect.bottom) // 2
        for _ in range(int(9 / PACE)):
            U.PostMessageW(h, WHEEL, (-120 & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
            time.sleep(PACE)
        rolled = time.perf_counter()
        picture(home, name)
        for n in range(12):
            f = pathlib.Path(home, f"{name}-{n}.eml")
            f.write_text(f"From: Ida <ida@example.test>\nDate: Wed, 30 Dec 2026 12:00:{n:02} +0000\nMessage-ID: <{name.replace(' ', '-')}{n}@example.test>\nSubject: faktura {n}\n\nA new faktura.\n", encoding="ascii")
            r = subprocess.run([mail, "--store", store, "import", str(f), "--unread"], env=env, capture_output=True, text=True, encoding="utf-8")
            if r.returncode or "added 1" not in r.stdout: print("FAIL: no new mail:", (r.stdout + r.stderr)[:200], flush=True)
            for _ in range(int(1.2 / PACE)):
                U.PostMessageW(h, KEY_DOWN, DOWN, 0x01500001)
                time.sleep(PACE)
        fetched = time.perf_counter()
        time.sleep(3)
        rest = time.perf_counter()
        time.sleep(5)
        going[0] = False
        time.sleep(0.3)
        print(f"== {name}", flush=True)
        numbers = {"holds": {k: max([t for s, t in pings if a <= s < b] or [-1]) for k, a, b in (("typing", opened, typed), ("rolling", typed, rolled), ("new mail", rolled, fetched))}, "steps": len(played()), "of": len(steps)}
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
        numbers.update(drawn(name, steps, lines))
        return numbers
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
    word, pages = "", []
    for n, step in enumerate(steps):
        all_ = by.get(n, [])
        if step.startswith("type:"):
            word = step[5:]
            t = first(all_, lambda x: x[3] == x[4])
            if t is not None: keys.append(t)
        if step == "run":
            pages.append((word, first(all_, lambda x: x[1] > 8)))
            left = [x[8] for x in all_ if x[1] > 8]
            print(f"  Enter on {word}: the message {ms(first(all_, lambda x: x[5] > 0))}, the page {ms(first(all_, lambda x: x[1] > 8))}, the number {ms(first(all_, lambda x: x[7]))}, all the names {ms(first(all_, lambda x: x[1] > 8 and x[8] == 0))}, lines {max([x[1] for x in all_] or [0])}, without a name at first {left[0] if left else 0}", flush=True)
    if keys: print(f"  what was found is seen after a key: p50 {at(keys, .5):.0f} ms, p95 {at(keys, .95):.0f} ms, worst {max(keys):.0f} ms ({len(keys)} keys)", flush=True)
    return {"keys": keys, "pages": pages}


def picture(home, name):
    try:
        from PIL import ImageGrab
        os.makedirs("pictures", exist_ok=True)
        ImageGrab.grab().save(os.path.join("pictures", name.replace(" ", "-") + ".png"))
    except Exception as e: print("no picture", type(e).__name__, flush=True)


def named_of(name, app, store, env):
    """Keys in a new search while the names in a list of sent mail are still being asked for. Time until what was found for that letter, or a later one, is seen."""
    word = "faktura"
    steps = ["palette", "type:in:sent", "run", "palette"] + ["type:" + word[:n] for n in range(1, len(word) + 1)]
    env = dict(env, MAIL_LOOK="light", MAIL_TIMES="1", MAIL_HURRY="1", MAIL_PLAY=" ".join(steps))
    p = subprocess.Popen([app, store], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    lines = []

    def hear():
        for line in p.stderr: lines.append((time.perf_counter(), line.decode("utf-8", "replace").strip()))

    threading.Thread(target=hear, daemon=True).start()
    try:
        end = time.monotonic() + 60
        while sum(x[1].startswith("begin ") for x in lines) < len(steps) and time.monotonic() < end and p.poll() is None: time.sleep(0.05)
        time.sleep(3)
    finally:
        p.kill()
        p.wait(30)
        time.sleep(1)
    os.makedirs("said", exist_ok=True)
    pathlib.Path("said", "names-" + name.replace(" ", "-") + ".txt").write_text("\n".join(f"{t:.4f} {x}" for t, x in list(lines)), encoding="utf-8")
    n, begun, out, unnamed = -1, {}, {}, 0
    for t, x in list(lines):
        if x.startswith("begin "):
            n += 1
            begun[n] = (t, unnamed)
        got = re.match(r"seen after \d+ us: lines \d+ hits \d+ for (\d+) of (\d+) letters .* unnamed (\d+)", x)
        if not got: continue
        unnamed = int(got[3])
        for k in range(4, n + 1):
            if k not in out and 0 < k - 3 <= int(got[1]): out[k] = (t - begun[k][0]) * 1000
    # One that never came counts as ten seconds.
    keys = [[out.get(k, 10000), begun[k][1] if k in begun else -1] for k in range(4, len(steps))]
    print(f"  while the names are asked for, {name}: " + ", ".join(f"{a:.0f} ms ({b} without a name)" for a, b in keys), flush=True)
    return keys


STORE = {"one": "new", "few": "new"}
SETS = {"one": {"MAIL_ONE": "1"}, "few": {"MAIL_FEW": "1"}}


def home_of(name): name = STORE.get(name, name); return os.path.join(HOME, name)


def env_of(home): return dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")


def label(path):
    """Two of three messages get one, two or three of eight labels of their account."""
    import sqlite3
    d = sqlite3.connect(path)
    names = ["Invoices", "Travel", "Family", "To be answered", "Receipts and guarantees", "Newsletters", "House", "Project North"]
    ids = {}
    for (a,) in d.execute("SELECT id FROM accounts").fetchall():
        ids[a] = [d.execute("INSERT INTO labels(account, name) VALUES(?, ?)", (a, n)).lastrowid for n in names]
    pairs, has = [], 0
    for k, (m, a) in enumerate(d.execute("SELECT id, account FROM messages ORDER BY id").fetchall()):
        if k % 3 == 2: continue
        has += 1
        pairs += [(ids[a][(k // 3 + j * 3) % 8], m) for j in range(1 + k // 3 % 3)]
    d.executemany("INSERT INTO labelled(label, message) VALUES(?, ?)", pairs)
    d.commit()
    ok = d.execute("PRAGMA quick_check").fetchone()[0]
    d.close()
    print(f"{has} messages have {len(pairs)} labels, and the file is {ok}", flush=True)
    if not has or ok != "ok": raise SystemExit("FAIL: there are no labels")


def fill():
    """One store is filled, and each version has its own copy of it."""
    first = home_of(APPS[0][0])
    os.makedirs(first)
    print(f"{shutil.disk_usage(HOME).free >> 20} MB are free", flush=True)
    subprocess.run([BENCH, "fill-large", os.path.join(first, "mail.db"), COUNT], check=True, env=env_of(first))
    label(os.path.join(first, "mail.db"))
    for name in [n for n, _, _ in APPS[1:] if n not in STORE]: shutil.copytree(first, home_of(name))
    print(f"{shutil.disk_usage(HOME).free >> 20} MB are free", flush=True)


def table(all_, pace):
    of = {n: [x for x in all_ if x["version"] == n and x["pace"] == pace] for n, _, _ in APPS}
    if not any(of.values()): return
    print(f"#### {pace} ms between the keys", flush=True)
    said = lambda t: "nothing" if not t else f"median {statistics.median(t):.0f} ms, worst {max(t):.0f} ms ({len(t)})"
    hold = lambda x: max(x["holds"].values())
    for n, rounds in of.items():
        for x in rounds:
            print(f"  {n} round {x['round']}{' (to warm up)' if x['warm'] else ''}: first found {said(x['keys'])}; pages " + ", ".join(f"{w} {'NEVER' if t is None else round(t)}" for w, t in x["pages"]) + "; longest hold " + ", ".join(f"{k} {v:.0f}" for k, v in x["holds"].items()) + ("" if x["steps"] == x["of"] else f"; ONLY {x['steps']} OF {x['of']} STEPS"), flush=True)
    for n, rounds in of.items():
        r = [x for x in rounds if not x["warm"]]
        if not r: continue
        # A page that never came counts as ten seconds.
        page = lambda x, only: max((10000 if t is None else t) for w, t in x["pages"] if only in w)
        print(f"  {n}, {len(r)} rounds: FIRST FOUND {said([k for x in r for k in x['keys']])}; the worst key of a round {said([max(x['keys']) for x in r if x['keys']])}; PAGE KØLROD {said([page(x, 'kølrod') for x in r])}; the slowest page of a round {said([page(x, '') for x in r])}; LONGEST HOLD {said([hold(x) for x in r])}; " + "; ".join(f"{k} {said([x['holds'][k] for x in r])}" for k in r[0]["holds"]), flush=True)


def main():
    if os.environ["ROUNDS"] == "fill": return fill()
    all_ = json.load(open(NUMBERS, encoding="utf-8")) if os.path.exists(NUMBERS) else []
    pace = int(PACE * 1000)
    for n in [int(x) for x in os.environ["ROUNDS"].split()]:
        for name, app, mail in (APPS if n % 2 else APPS[::-1]):
            home = home_of(name)
            got = round_of(f"{name} {pace} {n}", app, mail, os.path.join(home, "mail.db"), home, dict(env_of(home), **SETS.get(name, {})))
            if pace == 150: got["names"] = named_of(f"{name} {pace} {n}", app, os.path.join(home, "mail.db"), dict(env_of(home), **SETS.get(name, {})))
            all_.append(dict(got, version=name, round=n, pace=pace, warm=n == 1))
            with open(NUMBERS, "w", encoding="utf-8") as f: json.dump(all_, f)
    for p in (150, 33): table(all_, p)


main()
