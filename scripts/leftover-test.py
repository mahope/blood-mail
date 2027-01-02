#!/usr/bin/env python3
"""Starts a real daemon beside an index that a later version left, with real files: scripts/leftover-test.py MAIL

On Windows one of them is held open by another program, as when somebody looks through all files."""
import os
import shutil
import subprocess
import sys
import tempfile
import time

MAIL = os.path.abspath(sys.argv[1])
WINDOWS = os.name == "nt"
PIECE = "-0123456789abcdef"
bad = 0


def ok(what, good, more=""):
    global bad
    bad += not good
    print(f"{'ok  ' if good else 'FAIL'} {what}{'' if good else ' ' + str(more)[:300]}", flush=True)


def write(path, words):
    with open(path, "wb") as f: f.write(words)


def read(path):
    with open(path, "rb") as f: return f.read()


def started(store, env):
    """Has a daemon start and answer once, and end."""
    d = subprocess.Popen([MAIL, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        d.stdout.readline()
        return subprocess.run([MAIL, "--store", store, "accounts"], env=env, capture_output=True, timeout=120).returncode == 0
    finally:
        d.terminate()
        d.wait(60)
        time.sleep(0.5)


def main():
    # A folder as people have them, with a space and other letters, and on Windows with backslashes.
    home = os.path.realpath(tempfile.mkdtemp(prefix="left æøå here "))
    try:
        for name, store in ways_to_write(home):
            print(f"-- {name}", flush=True)
            beside(home, store)
    finally: shutil.rmtree(home, ignore_errors=True)
    print("all is as it should be" if not bad else f"{bad} wrong", flush=True)
    sys.exit(1 if bad else 0)


def ways_to_write(home):
    """The same store, as it can be written."""
    ways = [("as the system writes it", os.path.join(home, "mail.db"))]
    if WINDOWS:
        ways.append(("with a slash before the name, as the program does by itself", home + "/mail.db"))
        far = "\\\\localhost\\" + home[0] + "$" + home[2:]
        if os.path.isdir(far): ways.append(("as a folder on another computer", os.path.join(far, "mail.db")))
        else: print("not tried: this computer does not share its disk", flush=True)
    return ways


def beside(home, store):
    # Each way begins with nothing.
    shutil.rmtree(home)
    os.mkdir(home, 0o700)
    words = b"words of all mail " * 1000
    env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
    index, piece, notes = store + ".search", store + ".search" + PIECE, store + ".search-notes"
    ok("a daemon starts with no index", started(store, env))
    for name in (index, index + "-wal", piece, notes): write(name, words)
    ok("a daemon starts beside an index", started(store, env))
    ok("the index is gone", not any(os.path.exists(x) for x in (index, index + "-wal", piece)))
    ok("another file is left as it is", read(notes) == words)
    # Python lets others read and write what it has open on Windows, and not remove it.
    write(index, words)
    write(piece, words)
    with open(index, "rb"):
        ok("a daemon starts when one of the files is open", started(store, env))
        ok("a file that is open has no words left", not os.path.exists(index) or os.path.getsize(index) == 0)
        ok("it is still there on Windows, and only there", os.path.exists(index) == WINDOWS)
        ok("the others are gone", not os.path.exists(piece))
    ok("it goes the next time", started(store, env) and not os.path.exists(index))
    # Written as the store is: Windows gives no second name from one disk to another, also when both are the same.
    other = os.path.join(os.path.dirname(store), "other")
    write(other, words)
    os.link(other, index)
    with open(index, "rb"):
        ok("a daemon starts when it has another name and is open", started(store, env))
        ok("what has another name is not emptied", read(other) == words)
    ok("its name goes the next time, and the other stays", started(store, env) and not os.path.exists(index) and read(other) == words)
    try: os.symlink(other, index)
    except OSError as e: print("not tried: no link can be made here,", type(e).__name__, flush=True)
    else:
        ok("a daemon starts beside a link", started(store, env))
        ok("the link and what it leads to are left as they are", os.path.islink(index) and read(other) == words)


main()
