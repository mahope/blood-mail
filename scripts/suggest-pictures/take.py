#!/usr/bin/env python3
"""Uses the search of the real program with real keys and clicks in Xvfb, and takes a picture after each step.

Usage: take.py APP STORE OUT [MATCH]. Each scene has a copy of the store of its own.
"""
import os
import shutil
import subprocess
import sys
import time

APP, STORE, OUT = (os.path.abspath(x) for x in sys.argv[1:4])
MATCH = sys.argv[4] if len(sys.argv) > 4 else ""
WIDE, SMALL, LEAST = (1280, 800), (700, 520), (400, 480)

# What is done: "type:" writes, "key:" presses, "click:x,y" clicks at a place in the window, "clear" empties the field, and "=name" takes a picture.
SCENES = [
    ("a-start", WIDE, ["=inbox", "key:slash", "=empty-field"]),
    ("b-name", WIDE, ["key:slash", "type:c", "=c", "type:l", "=cl", "type:a", "=cla", "type:ra h", "=clara-h", "clear", "type:bo", "=bo", "clear", "type:bo li", "=bo-li",
                      "clear", "type:sø", "=soe", "clear", "type:nob", "=no-name"]),
    ("c-subject", WIDE, ["key:slash", "type:draw", "=draw", "clear", "type:boat", "=boat", "clear", "type:invoice", "=invoice", "clear", "type:rød", "=roed"]),
    ("d-words", WIDE, ["key:slash", "type:from", "=from", "type::", "=from-colon", "type:bo", "=from-bo", "type:dil", "=from-bodil", "clear", "type:from:bo li", "=from-bo-li", "clear", "type:to:",
                       "=to-colon", "clear", "type:subject:", "=subject-colon", "clear", "type:has:", "=has-colon", "clear", "type:date:", "=date-colon", "clear", "type:date:last-w", "=date-last-w",
                       "clear", "type:account:", "=account-colon", "clear", "type:is:", "=is-colon", "clear", "type:kind:p", "=kind-p", "clear", "type:unread", "=unread"]),
    ("e-keys", WIDE, ["key:slash", "type:from:c", "=1-typed", "key:Down", "=2-down", "key:Down", "=3-down", "key:Up", "=4-up", "key:Return", "=5-enter", "type:hall", "=6-one-more-word", "key:Return",
                      "=7-enter-again", "key:Escape", "=8-escape"]),
    ("f-tab", WIDE, ["key:slash", "type:cla", "=1-typed", "key:Down", "=2-down", "key:Up", "key:Up", "=3-two-up", "key:Tab", "=4-tab", "type:has:", "=5-has", "key:Tab", "=6-tab", "key:Escape", "=7-escape",
                     "key:slash", "=8-again"]),
    ("g-nothing", WIDE, ["key:slash", "type:zzqx", "=nothing", "clear", "type:from:zz", "=from-nobody", "clear", "type:form:bo", "=wrong-word", "clear", "type:boat zzqx", "=one-of-two"]),
    ("h-earlier", WIDE, ["key:slash", "type:boat hall", "key:Return", "=1-opened", "key:Escape", "key:Escape", "key:slash", "type:from:bo has:attachment", "=2-two-terms", "key:Return", "key:Escape", "key:Escape",
                         "key:slash", "=3-earlier", "type:bo", "=4-with-earlier", "clear", "key:Up", "=5-up", "key:Return", "=6-enter"]),
    ("i-list", WIDE, ["key:slash", "type:ida", "=1-many", "key:End", "=2-end", "key:Escape", "key:slash", "type:example", "=3-all", "key:Up", "key:Up", "=4-up", "key:Escape"]),
    ("k-two", WIDE, ["key:slash", "type:boat hull", "=1-hull-and-boat", "clear", "type:from:clara hall", "=2-from-and-word", "clear", "type:from:clara subject:prices", "=3-from-and-subject", "clear",
                     "type:hull OR mast", "=4-or", "clear", "type:boat -hall", "=5-without", "key:Return", "=6-open"]),
    ("l-all-found", WIDE, ["key:slash", "type:the is:read", "=1-typed"] + ["key:Down"] * 7 + ["=2-last", "key:Return", "=3-list", "key:Down", "=4-list-down", "key:slash", "=5-refine"]),
    ("m-click", WIDE, ["key:slash", "type:from:c", "=1-typed", "click:640,228", "=2-clicked", "type:hall", "=3-types-on", "clear", "click:640,320", "=4-click-again"]),
    ("n-small", SMALL, ["key:slash", "=1-empty", "type:bo", "=2-bo", "clear", "type:from:", "=3-from", "clear", "type:date:", "=4-date"]),
    ("p-folder", WIDE, ["key:slash", "type:bo", "=1-bo", "key:Return", "=2-enter", "key:Escape", "key:Escape", "key:slash", "type:inbox bo", "=3-inbox-bo", "key:Return", "=4-enter"]),
    ("o-least", LEAST, ["key:slash", "=1-empty", "type:bo", "=2-bo", "clear", "type:from:", "=3-from"]),
]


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
