#!/usr/bin/env python3
"""The real window with an account that only reads, in Xvfb, and a server that writes down all that it is told.

Usage: window.py OVERHEARS MAIL APP NAME OUT
"""
import importlib.util
import os
import subprocess
import sys
import time

OVERHEARS, MAIL, APP, NAME, OUT = sys.argv[1:6]
sys.argv = ["old-versions.py", OVERHEARS, MAIL]
spec = importlib.util.spec_from_file_location("old", os.path.join(os.path.dirname(os.path.abspath(__file__)), "old-versions.py"))
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
SIZE = (1280, 800)


def x(*a):
    return subprocess.run(["xdotool", *[str(i) for i in a]], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()


def palette(words):
    return ["key:ctrl+k", "type:" + words, "key:Return"]


STEPS = ["=1-start", "key:Return", "=2-read", "key:e", "=3-archived", "key:u", "=4-unread", "key:Escape", "key:ctrl+a", "key:e", "=5-all-archived", "key:z", "=6-undone", *palette("settings"), "=7-settings",
         "key:Escape", *palette("only read"), "=8-form"]


def look_at(look):
    t = old.Try("imap")
    try:
        t.run(MAIL, "account", "add", "work", t.url, "alice@example.test", "--read-only", typed="correct-horse\n")
        t.run(MAIL, "sync")
        _, before = t.ask()
        env = dict(os.environ, **t.env, MAIL_LOOK=look, XDG_STATE_HOME=f"{t.dir}/state")
        log = open(f"{OUT}/{NAME}-{look}.log", "w")
        p = subprocess.Popen([APP, f"{t.dir}/mail.db"], env=env, stdout=log, stderr=log)
        try:
            win, end = "", time.time() + 30
            while not win and time.time() < end and p.poll() is None:
                win = x("search", "--onlyvisible", "--name", "Blood Mail").split("\n")[-1]
                time.sleep(0.25)
            old.check(win, f"{NAME} {look}: there is a window")
            x("windowmove", win, 0, 0)
            x("windowsize", win, *SIZE)
            x("windowfocus", win)
            time.sleep(4)
            for s in STEPS:
                if s.startswith("="):
                    time.sleep(1.2)
                    subprocess.run(["import", "-window", "root", "-crop", f"{SIZE[0]}x{SIZE[1]}+0+0", "+repage", f"{OUT}/{s[1:]}-{NAME}-{look}.png"], check=True)
                elif s.startswith("type:"):
                    x("type", "--delay", 70, s[5:])
                    time.sleep(0.8)
                else:
                    x("key", s[4:])
                    time.sleep(1)
                old.check(p.poll() is None, f"{NAME} {look}: the window is there after {s}")
        finally:
            p.terminate()
            p.wait(20)
        t.run(MAIL, "sync")
        old.silent(t, before, f"{NAME} {look}, the window")
    finally:
        t.end()


os.makedirs(OUT, exist_ok=True)
for look in ("light", "dark"):
    look_at(look)
