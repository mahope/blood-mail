#!/usr/bin/env python3
"""Measures the search in a large mailbox, with a real daemon that makes the second index by itself.

Usage: scripts/measure-large.py BENCH MAIL [MESSAGES [EARLIER]]. BENCH is `blood build bench --release` and MAIL is `blood build cli --release`. 33000 messages
are some gigabytes and take most of an hour. Nothing else should be running. It uses invented mail, in a folder that it takes away again.
MEASURE_INDEX is an index of the same messages to begin with, and MEASURE_KEEP where the one that was made is left.
EARLIER is the program as it was before a change: it is asked the same with the same index, and what it finds is compared.
"""
import contextlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

BENCH, MAIL = (os.path.abspath(p) for p in sys.argv[1:3])
COUNT = sys.argv[3] if len(sys.argv) > 3 else "33000"
EARLIER = os.path.abspath(sys.argv[4]) if len(sys.argv) > 4 else None


def most_memory(pid):
    if os.name == "nt":
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).PeakWorkingSet64"], capture_output=True, text=True)
        return int(r.stdout.strip() or 0) // 1_000_000
    with open(f"/proc/{pid}/status") as f:
        return next(int(line.split()[1]) // 1000 for line in f if line.startswith("VmHWM"))


def size(*paths):
    return sum(os.path.getsize(p) for p in paths if os.path.exists(p)) // 1_000_000


def asked(program, store, env, home):
    d = subprocess.Popen([program, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        # It says so when it is ready.
        print(d.stdout.readline().strip().replace(home, "HOME"), flush=True)
        before = most_memory(d.pid)
        r = subprocess.Popen([BENCH, "ask-large", store], env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        found = []
        for line in r.stdout:
            print(line.rstrip(), flush=True)
            if line.startswith("found "):
                found.append(line)
        if r.wait() != 0 or not found:
            raise SystemExit("FAIL: it was not asked for everything")
        print(f"the daemon had at most {most_memory(d.pid)} MB of memory, and {before} MB when it began", flush=True)
        print(f"the second index: {size(store + '.search', store + '.search-wal')} MB", flush=True)
        # It is made again when that happens, and then what is measured after it says little.
        with contextlib.closing(sqlite3.connect(store)) as s:
            for (outcome,) in s.execute("SELECT outcome FROM audit WHERE action = 'read-all-mail' ORDER BY id"):
                print(f"the process with the index ended: {outcome}", flush=True)
        why = store + ".search-why"
        if os.path.exists(why):
            with open(why, encoding="utf-8", errors="replace") as f:
                for line in f:
                    print("noted: " + line.rstrip().replace(home, "HOME"), flush=True)
        else:
            print("noted: nothing", flush=True)
        return found
    finally:
        d.terminate()
        d.wait(60)


def main():
    home = tempfile.mkdtemp(prefix="data-", dir=os.environ.get("MEASURE_DIR"))
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        print(f"{os.cpu_count()} cores, {shutil.disk_usage(home).free // 1_000_000_000} GB free", flush=True)
        began = time.monotonic()
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True)
        print(f"the store: {size(store, store + '-wal')} MB, made in {time.monotonic() - began:.0f} s, {shutil.disk_usage(home).free // 1_000_000_000} GB free", flush=True)
        ready = os.environ.get("MEASURE_INDEX")
        if ready:
            for end in ("", "-wal"):
                if os.path.exists(ready + end):
                    shutil.copyfile(ready + end, store + ".search" + end)
        found = asked(MAIL, store, env, home)
        keep = os.environ.get("MEASURE_KEEP")
        if keep:
            for end in ("", "-wal"):
                if os.path.exists(store + ".search" + end):
                    shutil.copyfile(store + ".search" + end, keep + end)
        if EARLIER:
            print("the program before the change, with the same index", flush=True)
            same = asked(EARLIER, store, env, home) == found
            print("both find the same" if same else "FAIL: they do not find the same", flush=True)
            sys.exit(0 if same else 1)
    finally:
        shutil.rmtree(home, ignore_errors=True)


main()
