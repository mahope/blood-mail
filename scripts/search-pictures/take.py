#!/usr/bin/env python3
"""Uses the search of the real program with real keys and clicks in Xvfb, and takes a picture after each step.

Usage: take.py APP STORE OUT [MATCH]. Each scene has a copy of the store of its own.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import time

APP, STORE, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
MATCH = sys.argv[4] if len(sys.argv) > 4 else ""
WIDE, SMALL, LEAST = (1280, 800), (700, 520), (400, 480)

# What is done: "type:" writes, "key:" presses, "click:x,y" clicks at a place in the window, "clear" empties the field, and "=name" takes a picture.
SCENES = [
    ("a-filters", WIDE, ["key:slash", "=1-empty", "type:boat", "=2-boat", "click:397,196", "=3-clicked"]),
    ("b-folder", WIDE, ["key:slash", "type:in:", "=1-in", "type:b", "=2-in-b", "key:Tab", "=3-taken", "clear", "type:is:starred", "=4-starred", "key:Return", "=5-list"]),
    ("c-missing", WIDE, ["key:slash", "type:zzqx", "=1-nothing", "clear", "type:boat", "=2-some", "key:Return", "=3-opened", "key:Escape", "=4-list"]),
    ("d-small", SMALL, ["key:slash", "=1-empty", "type:in:", "=2-in", "clear", "type:zzqx", "=3-nothing"]),
    ("f-deep", WIDE, ["wait:8", "key:slash", "type:soren", "=1-soren", "clear", "type:invioce", "=2-wrong", "clear", "type:anchor", "=3-file", "key:Return", "key:Escape", "=4-file-list", "key:slash", "clear", "type:boat", "key:Return", "key:Escape", "=5-saved", "key:Escape", "=6-places"]),
    ("g-small-saved", SMALL, ["wait:6", "key:slash", "type:boat", "key:Return", "key:Escape", "=1-list"]),
    ("e-middle", (760, 640), ["key:slash", "=1-empty", "type:boat", "key:Return", "key:Escape", "=2-list"]),
]

# In these the store says that an account waits for mail, so that something is missing.
MISSING = ("c-missing", "d-small", "e-middle")


def save(path):
    db = sqlite3.connect(path)
    for n, q in enumerate(["boat", "from:bo has:attachment", "is:unread -in:archive"]):
        db.execute("INSERT INTO searches(id, key, query) VALUES(?, ?, ?)", (-1 - n, q, q))
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()


def miss(path):
    db = sqlite3.connect(path)
    a = db.execute("SELECT id FROM accounts ORDER BY id LIMIT 1").fetchone()[0]
    db.execute("INSERT INTO servers(account, url, user, remote, read_only, state, listed, last, round, synced, problem, asked) VALUES(?, 'imaps://127.0.0.1:1', 'ida', '', 1, 's', 1, '', 1, 1, '', 0)", (a,))
    for n in range(312):
        db.execute("INSERT INTO wanted(account, remote) VALUES(?, ?)", (a, f"w{n}"))
    db.execute("UPDATE tallies SET wanted = 312 WHERE account = ?", (a,))
    db.execute("INSERT INTO skipped(account, remote, why) VALUES(?, 'x1', 'too large')", (a,))
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()



def x(*a):
    return subprocess.run(["xdotool", *[str(i) for i in a]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()


def picture(name, size):
    subprocess.run(["import", "-window", "root", "-crop", f"{size[0]}x{size[1]}+0+0", "+repage", f"{OUT}/{name}.png"], check=True)


def scene(name, size, steps, look):
    home = f"/tmp/scenes/{name}-{look}"
    os.makedirs(home)
    os.chmod(home, 0o700)
    shutil.copyfile(STORE, f"{home}/mail.db")
    os.chmod(f"{home}/mail.db", 0o600)
    if name in MISSING:
        miss(f"{home}/mail.db")
    if name[0] in "fg":
        save(f"{home}/mail.db")
    env = dict(os.environ, MAIL_LOOK=look, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t")
    log = open(f"{OUT}/{name}-{look}.log", "w")
    p = subprocess.Popen([APP, f"{home}/mail.db"], env=env, stdout=log, stderr=log)
    try:
        win = ""
        for _ in range(120):
            win = x("search", "--onlyvisible", "--name", "Blood Mail").split("\n")[-1]
            if win or p.poll() is not None:
                break
            time.sleep(0.25)
        if not win:
            raise SystemExit(f"{name}: no window, {p.poll()}: {open(log.name).read()[-500:]}")
        x("windowmove", win, 0, 0)
        x("windowsize", win, *size)
        x("windowfocus", win)
        x("mousemove", size[0] - 6, size[1] - 6)
        time.sleep(4)
        for s in steps:
            if s.startswith("="):
                time.sleep(1.2)
                picture(f"{name}-{s[1:]}-{look}", size)
            elif s.startswith("wait:"):
                time.sleep(int(s[5:]))
            elif s.startswith("type:"):
                x("type", "--delay", 70, s[5:])
            elif s.startswith("key:"):
                x("key", s[4:])
                time.sleep(0.5)
            elif s == "clear":
                x("key", "ctrl+a")
                x("key", "BackSpace")
                time.sleep(0.6)
            elif s.startswith("click:"):
                at = s[6:].split(",")
                x("mousemove", *at)
                time.sleep(0.3)
                x("click", 1)
                time.sleep(0.6)
                x("mousemove", size[0] - 6, size[1] - 6)
            if p.poll() is not None:
                raise SystemExit(f"{name}: the program ended at {s}: {open(log.name).read()[-500:]}")
        print(name, look, "ok", flush=True)
    finally:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


os.makedirs(OUT, exist_ok=True)
for look in ("light", "dark"):
    for name, size, steps in SCENES:
        if MATCH in name:
            scene(name, size, steps, look)
