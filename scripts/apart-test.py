#!/usr/bin/env python3
"""Asks the process that places messages for the largest messages there is room for, and for more than it may have.

Usage: scripts/apart-test.py PATH-TO-MAIL-APP. It takes some seconds, uses invented mail, opens no window and leaves nothing behind.
The most that can be asked for takes about 700 MB, which is less than the process may have. So the last part is tried only with a program that was built
with a lower MOST_MEMORY in app/apart.blood, such as 200_000_000.
"""
import os
import pathlib
import re
import struct
import subprocess
import sys
import threading
import time

APP = os.path.abspath(sys.argv[1])
ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = re.search(r'const VERSION: str = "([^"]+)"', (ROOT / "program/program.blood").read_text(encoding="utf-8")).group(1)
MOST = int(re.search(r"const MOST_MEMORY: u64 = ([0-9_]+)", (ROOT / "app/apart.blood").read_text(encoding="utf-8")).group(1).replace("_", ""))


def check(ok, what):
    if not ok:
        raise SystemExit(f"FAIL: {what}")
    print(f"ok    {what}", flush=True)


def text(s):
    b = s.encode()
    return struct.pack("<Q", len(b)) + b


def job(number, html, known=b"", count=0):
    """The words that app/apart.blood reads. `known` is widths of words that were measured before."""
    b = text(VERSION) + struct.pack("<QQ", number, 1) + text(html) + b"\1" + struct.pack("<f", 600.0) + b"\0" + struct.pack("<QQ", 0, count) + known
    return struct.pack("<Q", len(b)) + b


def most_used(p):
    """How much memory the process has had at most, or nothing when it has gone. What it only has the right to is not in this."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak_set", "set", "a", "b", "c", "d", "file", "peak_file")]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        ask = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        ask.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        return c.peak_file if ask(int(p._handle), ctypes.byref(c), c.cb) else None
    try:
        return int(re.search(r"VmHWM:\s+(\d+) kB", pathlib.Path(f"/proc/{p.pid}/status").read_text()).group(1)) * 1024
    except (OSError, AttributeError):
        return None


def ask(asked, limit=None):
    """What one process says to these, one after the other, how it ended, the most memory it was seen with, and how long it took. `limit` is a lower
    one than its own, that it has from the start."""

    def lower():
        import resource

        resource.setrlimit(resource.RLIMIT_DATA, (limit, limit))

    p = subprocess.Popen([APP, "--place-messages"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=lower if limit else None)
    said, most, began = [], [0], time.monotonic()

    def talk():
        try:
            for a in asked:
                p.stdin.write(a)
                p.stdin.flush()
                head = p.stdout.read(8)
                if len(head) < 8:
                    break
                said.append(p.stdout.read(struct.unpack("<Q", head)[0]))
            p.stdin.close()
        except OSError:
            pass

    t = threading.Thread(target=talk, daemon=True)
    t.start()
    while p.poll() is None and time.monotonic() - began < 120:
        most[0] = max(most[0], most_used(p) or 0)
        time.sleep(0.005)
    hung = p.poll() is None
    if hung:
        p.kill()
    p.wait()
    t.join(5)
    return said, None if hung else p.returncode, most[0], time.monotonic() - began


SMALL = "<div><p>Hello</p></div>"


def greedy():
    """As much as can be handed over at once: millions of words, each with a width."""
    room, out, n = 134_000_000, bytearray(), 0
    letters = b"abcdefghijklmnopqrstuvwxyz0123456789"
    tail = struct.pack("<f", 9.0)
    head = struct.pack("<Q", 5)
    for a in letters:
        for b in letters:
            for c in letters:
                for d in letters:
                    for e in letters:
                        out += head + bytes((a, b, c, d, e)) + tail
                        n += 1
                        if len(out) > room:
                            return bytes(out), n


said, code, most, took = ask([job(5, SMALL), job(6, SMALL)])
check(len(said) == 2 and code == 0 and all(struct.unpack("<Q", s[:8])[0] == n and b"Hello" in s for s, n in zip(said, (5, 6))), f"a small message is placed, and the next one too: {most >> 20} MiB, {took:.1f} s")

row = "<tr><td style=\"color:#112233;padding:4px;border:1px solid #445566\"><b>Some</b> words <i>here</i></td></tr>"
rows = "<div><table>" + row * 1500 + "</table></div>"
page = "<div>" + "<p>%s</p>" % ("Some words that are here. " * 36) * 600 + "</div>"
for name, html in ("the longest table", rows), ("the longest text", page):
    said, code, most, took = ask([job(7, html)])
    check(len(said) == 1 and code == 0 and len(said[0]) > 100_000 and most < MOST // 2, f"{name} is placed with room to spare: {len(html)} bytes, {most >> 20} MiB, {took:.1f} s")

if sys.platform == "linux":
    said, code, most, took = ask([job(11, SMALL)], 200_000_000)
    check(len(said) == 1 and code == 0, "a message is placed where the system allows less than that")
    said, code, most, took = ask([job(12, SMALL, *greedy()), job(13, SMALL)], 200_000_000)
    check(said == [] and code not in (0, None) and most < 264_000_000, f"and one that wants more than the system allows ends: {most >> 20} MiB")
if MOST > 400_000_000:
    print("note: with this limit nothing can be asked for that is too much, so that was not tried")
    raise SystemExit(0)
known, count = greedy()
said, code, most, took = ask([job(8, SMALL, known, count), job(9, SMALL)])
print(f"      {count} words, ended with {code}, {most >> 20} MiB, {took:.1f} s", flush=True)
check(said == [] and code not in (0, None), "one that asks for more than it may have ends, and says nothing")
check(most < MOST + (64 << 20), "it never had more than that")
said, code, most, took = ask([job(10, SMALL)])
check(len(said) == 1 and code == 0, "the next process places the next message")
