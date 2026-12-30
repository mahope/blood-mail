#!/usr/bin/env python3
"""Asks each version for large messages that the owner sent, right after its daemon began: measure-sent.py BENCH MESSAGES NAME=MAIL..."""
import os
import shutil
import subprocess
import sys
import tempfile
import time

BENCH, COUNT = os.path.abspath(sys.argv[1]), sys.argv[2]
MAILS = [(n, os.path.abspath(p)) for n, p in (x.split("=") for x in sys.argv[3:])]


def main():
    home = tempfile.mkdtemp(prefix="data-")
    try:
        store = os.path.join(home, "mail.db")
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/c", XDG_STATE_HOME=f"{home}/t", APPDATA=f"{home}/a", LOCALAPPDATA=f"{home}/l")
        subprocess.run([BENCH, "fill-large", store, COUNT], check=True, env=env)
        subprocess.run([BENCH, "add-sent-large", store], check=True, env=env)
        print(f"the store is {os.path.getsize(store) // 1_000_000} MB", flush=True)
        for n in (1, 2, 3):
            for name, program in MAILS:
                d = subprocess.Popen([program, "--store", store, "daemon"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
                try:
                    d.stdout.readline()
                    time.sleep(5)
                    print(f"== {name}, start {n}", flush=True)
                    r = subprocess.run([BENCH, "ask-sent-large", store], env=env, capture_output=True, text=True, encoding="utf-8")
                    print(r.stdout + r.stderr, flush=True)
                    if r.returncode: raise SystemExit("FAIL: it was not asked for everything")
                finally:
                    d.terminate()
                    d.wait(60)
    finally: shutil.rmtree(home, ignore_errors=True)


main()
