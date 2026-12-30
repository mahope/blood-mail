#!/usr/bin/env python3
"""The real programs of this version and of older ones, with the same store and the same server, which writes down all that it is told.

Usage: old-versions.py OVERHEARS NEW OLD... It uses invented mail, and leaves nothing behind.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

OVERHEARS, NEW, *OLDS = [os.path.abspath(p) for p in sys.argv[1:]]
# What could change something, in either protocol. SELECT opens a folder so that it can be changed, and EXAMINE does not.
WRITES = re.compile(r"^\S+ \S+ (UID )?(STORE|MOVE|COPY|EXPUNGE|APPEND|CREATE|DELETE|RENAME|SUBSCRIBE|CLOSE)\b|/set\"|/import\"|/copy\"|/upload", re.I)
OPENS = re.compile(r"^\S+ \S+ SELECT\b", re.I)


def check(ok, what, more=""):
    if not ok:
        raise SystemExit(f"FAIL: {what}\n{more}")
    print(f"ok    {what}", flush=True)


class Try:
    def __init__(self, how):
        self.dir = tempfile.mkdtemp()
        self.how = how
        self.env = {"HOME": self.dir, "PATH": "/usr/bin:/bin", "XDG_CONFIG_HOME": f"{self.dir}/config"}
        self.server = subprocess.Popen([OVERHEARS, how, self.dir])
        end = time.time() + 20
        while not os.path.exists(f"{self.dir}/url"):
            check(time.time() < end, "the server is there") if time.time() >= end else time.sleep(0.05)
        self.url = open(f"{self.dir}/url").read()

    def ask(self, what="look"):
        with open(f"{self.dir}/ask.new", "w") as f:
            f.write(what)
        os.rename(f"{self.dir}/ask.new", f"{self.dir}/ask")
        end = time.time() + 20
        while os.path.exists(f"{self.dir}/ask"):
            if time.time() > end:
                raise SystemExit("FAIL: the server does not answer")
            time.sleep(0.02)
        said = open(f"{self.dir}/said").read().split("\n")
        return said, open(f"{self.dir}/mail").read()

    def run(self, program, *args, typed=None, fails=False):
        r = subprocess.run([program, "--store", f"{self.dir}/mail.db", *args], input=typed, capture_output=True, text=True, env=self.env, timeout=60)
        if (r.returncode != 0) != fails:
            raise SystemExit(f"FAIL: {os.path.basename(program)} {args} gave {r.returncode}\n{r.stdout}{r.stderr}")
        return r.stdout + r.stderr

    def daemon(self, program, seconds, during):
        d = subprocess.Popen([program, "--store", f"{self.dir}/mail.db", "daemon"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env)
        time.sleep(seconds)
        during()
        time.sleep(seconds)
        alive = d.poll() is None
        d.terminate()
        d.wait(30)
        check(alive, "the daemon ran all the time")

    def threads(self, program):
        """Whether each one in the inbox is unread and flagged, by its number."""
        out = {}
        for t in json.loads(self.run(program, "--json", "list"))["threads"]:
            out[t["from_message"]["subject"].split(" ")[-1]] = t
        return out

    def end(self):
        if self.server.poll() is None:
            self.ask("stop")
            self.server.wait(20)
        shutil.rmtree(self.dir)


def silent(t, before, when, opened=False):
    said, mail = t.ask()
    told = [x for x in said if WRITES.search(x) or (not opened and OPENS.search(x))]
    check(len(said) > 2, f"{when}: the server was spoken to")
    check(told == [], f"{when}: the server was asked to change nothing", "\n".join(told))
    check(mail == before, f"{when}: its mail is as it was", f"{before}\n--\n{mail}")


def through(how, old):
    name = f"{how}, {os.path.basename(old)}"
    t = Try(how)
    try:
        t.run(NEW, "account", "add", "work", t.url, "alice@example.test", "--read-only", typed="correct-horse\n")
        t.run(NEW, "sync")
        first = t.threads(NEW)
        check(sorted(first) == ["0", "1", "2", "3", "4"] and all(not m["seen"] for m in first.values()), f"{name}: five letters that nobody has read", str(first))
        ids = {k: str(m["message"]) for k, m in first.items()}
        _, before = t.ask()
        t.run(NEW, "mark", "read", ids["0"], ids["1"])
        t.run(NEW, "mark", "flagged", ids["1"])
        t.run(NEW, "archive", ids["2"], ids["3"])
        t.run(NEW, "sync")
        now = t.threads(NEW)
        check(sorted(now) == ["0", "1", "4"] and now["0"]["seen"] and now["1"]["seen"] and now["1"]["flagged"] and not now["4"]["seen"], f"{name}: marked here", str(now))
        silent(t, before, f"{name}, this version")

        # The older one opens the store as it is, and uses it.
        there = t.threads(old)
        check(sorted(there) == ["0", "1", "4"] and there["0"]["seen"], f"{name}: the older version opens the store and shows it", str(there))
        t.run(old, "sync")
        t.run(old, "read", ids["2"])
        t.run(old, "search", "letter")
        check("read-only" in t.run(old, "mark", "read", ids["4"], fails=True), f"{name}: the older version refuses as it did")
        t.run(old, "undo", fails=True)
        t.daemon(old, 3, lambda: t.ask("read 4"))
        t.run(old, "sync")
        check(t.threads(old)["4"]["seen"], f"{name}: the older version still gets what is new")
        t.ask("unread 4")
        t.run(old, "sync")
        silent(t, before, f"{name}, the older version")

        # The older one lets the account change mail.
        account = str(json.loads(t.run(old, "--json", "accounts"))["accounts"][0]["account"])
        t.run(old, "account", "read-only", account, "off")
        t.run(old, "sync")
        t.daemon(old, 3, lambda: t.ask())
        silent(t, before, f"{name}, the older version when it may change mail", opened=True)
        # What it is asked to do now does go, so the server would have noted the rest too.
        t.run(old, "mark", "read", ids["4"])
        t.run(old, "sync")
        said, after = t.ask()
        check(any(WRITES.search(x) for x in said) and after != before, f"{name}: what is done now is told")

        # Back to this version, with an account that may change mail, and what was marked before.
        t.run(NEW, "sync")
        t.daemon(NEW, 2, lambda: t.ask())
        for _ in range(4):
            r = subprocess.run([NEW, "--store", f"{t.dir}/mail.db", "undo"], capture_output=True, text=True, env=t.env, timeout=60)
            if r.returncode != 0:
                break
            t.run(NEW, "sync")
        _, last = t.ask()
        # The fifth letter is the one that was marked for the server.
        check(last.split("\n")[:4] == before.split("\n")[:4], f"{name}: nothing of what was marked is on the server at the end", f"{before}\n--\n{last}")
    finally:
        t.end()


if __name__ == "__main__":
    for how in ["imap", "jmap", "labels"]:
        for old in OLDS:
            through(how, old)
    print("all of it went well")
