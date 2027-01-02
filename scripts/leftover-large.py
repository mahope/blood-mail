#!/usr/bin/env python3
"""How long a program without the second index is held up by a large one that another version left: leftover-large.py BENCH MAIL [MEGABYTES]

The daemon is started with and without the files. What is timed is how long until it is ready, and until it has answered the first question."""
import os
import shutil
import subprocess
import sys
import tempfile
import time

BENCH, MAIL = (os.path.abspath(p) for p in sys.argv[1:3])
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 900
bad = 0


def fill(path, megabytes):
    piece = os.urandom(1_000_000)
    with open(path, "wb") as f:
        for i in range(megabytes): f.write(i.to_bytes(8, "little") + piece[8:])
        f.flush()
        os.fsync(f.fileno())


def left(home): return sorted(n for n in os.listdir(home) if n.startswith("mail.db.search") and n != "mail.db.search.lock")


def start(home, store, env):
    began = time.perf_counter()
    d = subprocess.Popen([MAIL, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        d.stdout.readline()
        ready = time.perf_counter() - began
        r = subprocess.run([MAIL, "--store", store, "accounts"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
        answered = time.perf_counter() - began
        if r.returncode: print("FAIL: it does not answer:", r.stderr[:200], flush=True)
        while left(home) and time.perf_counter() - began < 60: time.sleep(0.05)
        return ready, answered, time.perf_counter() - began, left(home), r.returncode
    finally:
        d.terminate()
        d.wait(60)


def main():
    global bad
    home = tempfile.mkdtemp(prefix="left-")
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        subprocess.run([BENCH, "fill-large", store, "500"], check=True, env=env)
        start(home, store, env)
        for n in range(5):
            for size in (0, SIZE):
                if size:
                    fill(store + ".search", size)
                    fill(store + ".search-wal", size // 4)
                ready, answered, gone, still, code = start(home, store, env)
                print(f"{size + size // 4} MB left: ready after {ready * 1000:.0f} ms, the first answer after {answered * 1000:.0f} ms, " + (f"FAIL: still there: {still}" if still else f"gone after {gone * 1000:.0f} ms at the latest"), flush=True)
                bad += bool(still) + bool(code)
    finally: shutil.rmtree(home, ignore_errors=True)
    sys.exit(1 if bad else 0)


main()
