#!/usr/bin/env python3
"""Runs the tests of the packages that can hold in Windows, by their names, and says which ones were not tried.

Usage: windows-tests.py SOURCE works|is-busy
SOURCE is a copy from scripts/patched-source.sh. It is changed: scripts/windows-tests.blood is put in it. scripts/windows-tests.txt has the names,
and says what has to come of each. `blood` is the one in PATH. The other tests need files, modes or folders that Windows does not have.

It ends with 1 when something is wrong, and with 3 when nothing was, but not all could be run, mostly because the time was too short.
It can be started on Linux too, with `works`, to see that the names are right. That says nothing about Windows, and its last line says so.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == "nt"
PACKAGES = ("store", "own", "place", "daemon")
ENOUGH = 60 * float(os.environ.get("MINUTES", "60"))
began = time.monotonic()
wrong, slow = [], []


def left():
    return ENOUGH - (time.monotonic() - began)


def names_in(source, package):
    found = []
    for name in sorted(os.listdir(os.path.join(source, package))):
        if name.endswith(".blood"):
            with open(os.path.join(source, package, name), encoding="utf-8") as f:
                found += re.findall(r'^test "([^"]*)"', f.read(), re.M)
    return found


def run(package, names, log):
    """Runs exactly these. Gives what it ended with and what it said, and nothing when it was too slow."""
    # To a file, because what it has started could hold a pipe open after it was ended.
    with open(log, "wb") as out:
        p = subprocess.Popen([blood, "--db", f"build/db/{package}", "test", *(f"{package}.{n}" for n in names)], cwd=source, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env,
                             start_new_session=not WINDOWS)
        try:
            code = p.wait(max(left(), 1))
        except subprocess.TimeoutExpired:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            else:
                os.killpg(p.pid, signal.SIGKILL)
            p.wait(60)
            code = None
    with open(log, encoding="utf-8", errors="replace") as f:
        said = f.read()
    return None if "case timed out" in said else code, said


def count(said):
    got = re.findall(r"picked=(\d+) executed=\d+ passed=(\d+) failed=(\d+) skipped=(\d+) refused=(\d+)", said)
    return tuple(int(n) for n in got[-1]) if got else None


def group(what, package, names, fails):
    """All of these have to have run, and to pass, or to fail with what the store says itself and not with something that was not as expected."""
    if left() < 60:
        slow.append(what)
        print(f"TOO LITTLE TIME: {what} was not begun", flush=True)
        return
    start = time.monotonic()
    code, said = run(package, names, os.path.join(work, "log"))
    took = f"in {time.monotonic() - start:.0f} s"
    n, got = len(names), count(said)
    if code is None:
        slow.append(what)
        print(f"{said[-6000:]}\nTOO LITTLE TIME: {what} was ended {took}. That is not known to be wrong", flush=True)
        return
    if fails:
        text = " ".join(said.split())
        other = [x for x in names if f"test {package}.{x} returned error store.Error (" not in text]
        ok = code != 0 and got == (n, 0, n, 0, 0) and not other
    else:
        other, ok = [], code == 0 and got == (n, n, 0, 0, 0)
    if ok:
        print(f"ok    {what}: {n} tests {'fail, each with an error of the store' if fails else 'pass'}, {took}", flush=True)
    else:
        wrong.append(what)
        print(f"{said[-12000:]}\nFAIL: {what}: {n} were asked for, it ended with {code}, and picked, passed, failed, skipped and refused are {got}", flush=True)
        for x in other:
            print(f"      it did not fail with an error of the store: {x}", flush=True)


if len(sys.argv) != 3 or sys.argv[2] not in ("works", "is-busy") or not WINDOWS and sys.argv[2] != "works":
    raise SystemExit(__doc__)
source, expect = os.path.abspath(sys.argv[1]), sys.argv[2]
if os.path.exists(os.path.join(source, ".git")):
    raise SystemExit("FAIL: this is not a copy, and it would be changed")
blood = shutil.which("blood")
if not blood:
    raise SystemExit("FAIL: there is no blood in PATH")
shutil.copyfile(os.path.join(HERE, "windows-tests.blood"), os.path.join(source, "store", "windows_short_tests.blood"))
os.makedirs(os.path.join(source, "build", "db"), exist_ok=True)

there = {p: names_in(source, p) for p in PACKAGES}
listed = []
with open(os.path.join(HERE, "windows-tests.txt"), encoding="utf-8") as f:
    for line in f:
        if line.strip() and not line.startswith("#"):
            mark, package, name = re.fullmatch(r"(both|busy|new|look) +(\w+): (.+)", line.strip()).groups()
            listed.append((mark, package, name))
ours = [n for n in there["store"] if n.startswith(("works: ", "is-busy: "))]
listed += [("both" if n.startswith(expect + ": ") else "other", "store", n) for n in ours]

wanted = {"works": ("both", "busy", "new"), "is-busy": ("both", "busy")}[expect]
for mark, package, name in listed:
    if mark in wanted and there[package].count(name) != 1:
        wrong.append(name)
        print(f"FAIL: it is in the list, and not once in {package}: {name}", flush=True)
pick = lambda package, *marks: [n for m, p, n in listed if m in marks and p == package and n in there[p]]

work = os.path.realpath(tempfile.mkdtemp(prefix="mail-tests-"))
try:
    folder = os.path.join(work, "tmp")
    os.mkdir(folder)
    # A test puts its folder in this one. Without it that would be /tmp, which Windows has only by chance.
    env = dict(os.environ, TMPDIR=folder.replace("\\", "/"))
    env.setdefault("BLOOD_TEST_TIMEOUT_MS", "300000")
    r = subprocess.run([blood, "pkg", "fetch"], cwd=source, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    if r.returncode != 0:
        print(f"NOT SEEN: the packages could not be fetched\n{r.stdout.decode('utf-8', 'replace')}")
        raise SystemExit(3)
    if expect == "works":
        group("store", "store", pick("store", *wanted), False)
    else:
        group("store, what the fault does not touch", "store", pick("store", "both"), False)
        group("store, what the fault stops", "store", pick("store", "busy"), True)
    for p in PACKAGES[1:]:
        group(p, p, pick(p, *wanted), False)

    decided = {(p, n) for m, p, n in listed if m in wanted}
    for p in PACKAGES:
        rest = [n for n in there[p] if (p, n) not in decided]
        print(f"\nNot tried in Windows, {len(rest)} of {len(there[p])} in {p}:", flush=True)
        for n in rest:
            print(f"      {n}")
    # Nobody has seen these in Windows. They are shown to whoever reads this, and decide nothing.
    looks = pick("store", "look")
    if expect == "works" and looks and left() > 300:
        print("\nOnly looked at. What comes of these decides nothing:", flush=True)
        code, said = run("store", looks, os.path.join(work, "log"))
        print(f"{said[-8000:]}\n      it ended with {code}", flush=True)
finally:
    shutil.rmtree(work, ignore_errors=True)

print()
if wrong:
    print("WRONG: " + "; ".join(wrong) + ("".join(f"; too little time for {x}" for x in slow)))
    raise SystemExit(1)
if slow:
    print("TOO LITTLE TIME, and nothing was wrong until then: " + "; ".join(slow))
    raise SystemExit(3)
print(f"TESTED {expect}" if WINDOWS else "ONLY LINUX: the names are right and these tests pass here. This says nothing about Windows")
