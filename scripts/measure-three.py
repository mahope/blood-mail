#!/usr/bin/env python3
"""Asks three programs the same over one large invented store, and compares what they find, how long it takes, and what they use at rest.

Usage: measure-three.py BENCH NEW EARLIER LOCKED [MESSAGES]
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

BENCH, NEW, EARLIER, LOCKED = (os.path.abspath(p) for p in sys.argv[1:5])
COUNT = sys.argv[5] if len(sys.argv) > 5 else "33000"
REST = 60


def used(pid):
    """Memory now, private memory and the most of it in MB, and seconds of the processor."""
    if os.name == "nt":
        cmd = f"$p = Get-Process -Id {pid}; '{{0}} {{1}} {{2}} {{3}}' -f $p.WorkingSet64, $p.PrivateMemorySize64, $p.PeakWorkingSet64, $p.TotalProcessorTime.TotalMilliseconds"
        a = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True).stdout.replace(",", ".").split()
        return int(a[0]) / 1e6, int(a[1]) / 1e6, int(a[2]) / 1e6, float(a[3]) / 1000
    s = open(f"/proc/{pid}/status").read()
    get = lambda k: int(re.search(k + r":\s+(\d+)", s).group(1)) / 1000
    f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return get("VmRSS"), get("RssAnon"), get("VmHWM"), (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


def round_of(name, program, store, env):
    d = subprocess.Popen([program, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    try:
        d.stdout.readline()
        # Whatever begins by itself has begun after ten seconds.
        time.sleep(10)
        a = used(d.pid)
        time.sleep(REST)
        b = used(d.pid)
        print(f"== {name}: at rest {b[0]:.0f} MB in memory, {b[1]:.0f} MB private, {b[3] - a[3]:.2f} s of the processor in {REST} s", flush=True)
        r = subprocess.run([BENCH, "ask-large", store], env=env, capture_output=True, text=True, encoding="utf-8")
        out = r.stdout.splitlines()
        for line in out:
            print("  " + line, flush=True)
        if r.returncode != 0:
            raise SystemExit("FAIL: it was not asked for everything\n" + r.stderr)
        print(f"== {name}: at most {used(d.pid)[2]:.0f} MB while it was asked", flush=True)
        return [x for x in out if x.startswith("found ")]
    finally:
        d.terminate()
        d.wait(60)


def main():
    home = tempfile.mkdtemp(prefix="data-")
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        began = time.monotonic()
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True)
        print(f"{COUNT} messages, {os.path.getsize(store) // 1_000_000} MB, made in {time.monotonic() - began:.0f} s", flush=True)
        found = {}
        for n, (name, program) in enumerate([("0.1.8", EARLIER), ("locked", LOCKED), ("new", NEW), ("0.1.8 again", EARLIER), ("locked again", LOCKED), ("new again", NEW)]):
            found[name] = round_of(name, program, store, env)
            left = [f for _, _, names in os.walk(home) for f in names if ".search" in f]
            print(f"files of an index after {name}: {left}", flush=True)
            if left:
                raise SystemExit("FAIL: there is a file of an index")
        same = all(x == found["0.1.8"] for x in found.values())
        print("all six find the same, in the same order, with the same words around it" if same else "FAIL: they do not find the same", flush=True)
        for line in found["0.1.8"]:
            print("  " + line)
        sys.exit(0 if same else 1)
    finally:
        shutil.rmtree(home, ignore_errors=True)


main()
