#!/usr/bin/env python3
"""Measures the search in a large mailbox, with a real daemon that makes the second index by itself.

Usage: scripts/measure-large.py BENCH MAIL [MESSAGES]. BENCH is `blood build bench --release` and MAIL is `blood build cli --release`. 33000 messages
are some gigabytes and take most of an hour. Nothing else should be running. It uses invented mail, in a folder that it takes away again.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

BENCH, MAIL = (os.path.abspath(p) for p in sys.argv[1:3])
COUNT = sys.argv[3] if len(sys.argv) > 3 else "33000"


def most_memory(pid):
    if os.name == "nt":
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).PeakWorkingSet64"], capture_output=True, text=True)
        return int(r.stdout.strip() or 0) // 1_000_000
    with open(f"/proc/{pid}/status") as f:
        return next(int(line.split()[1]) // 1000 for line in f if line.startswith("VmHWM"))


def size(*paths):
    return sum(os.path.getsize(p) for p in paths if os.path.exists(p)) // 1_000_000


def main():
    home = tempfile.mkdtemp(prefix="data-", dir=os.environ.get("MEASURE_DIR"))
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        print(f"{os.cpu_count()} cores, {shutil.disk_usage(home).free // 1_000_000_000} GB free", flush=True)
        began = time.monotonic()
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True)
        print(f"the store: {size(store, store + '-wal')} MB, made in {time.monotonic() - began:.0f} s, {shutil.disk_usage(home).free // 1_000_000_000} GB free", flush=True)
        d = subprocess.Popen([MAIL, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
        try:
            # It says so when it is ready.
            print(d.stdout.readline().strip().replace(home, "HOME"), flush=True)
            before = most_memory(d.pid)
            r = subprocess.run([BENCH, "ask-large", store], env=env)
            print(f"the daemon had at most {most_memory(d.pid)} MB of memory, and {before} MB when it began", flush=True)
            print(f"the second index: {size(store + '.search', store + '.search-wal')} MB", flush=True)
        finally:
            d.terminate()
            d.wait(60)
        sys.exit(r.returncode)
    finally:
        shutil.rmtree(home, ignore_errors=True)


main()
