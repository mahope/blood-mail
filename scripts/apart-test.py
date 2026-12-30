#!/usr/bin/env python3
"""Asks the process that draws messages for large ones, and for more than it may have.

Usage: scripts/apart-test.py PATH-TO-MAIL-APP. It takes some seconds, uses invented mail, opens no window and leaves nothing behind.
"""
import os
import pathlib
import re
import struct
import subprocess
import sys
import threading
import time
import zlib

APP = os.path.abspath(sys.argv[1])
ROOT = pathlib.Path(__file__).resolve().parent.parent
MOST = int(re.search(r"const MOST_MEMORY: u64 = ([0-9_]+)", (ROOT / "app/apart.blood").read_text(encoding="utf-8")).group(1).replace("_", ""))


def check(ok, what):
    if not ok:
        raise SystemExit(f"FAIL: {what}")
    print(f"ok    {what}", flush=True)


def text(s):
    b = s.encode()
    return struct.pack("<Q", len(b)) + b


def picture(wide, high):
    """A small file with a picture of so many dots, all alike."""
    row = zlib.compressobj(9)
    line = b"\0" + b"\x40\x80\xc0" * wide
    data = b"".join(row.compress(line) for _ in range(high)) + row.flush()
    part = lambda kind, b: struct.pack(">I", len(b)) + kind + b + struct.pack(">I", zlib.crc32(kind + b))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0)) + part(b"IDAT", data) + part(b"IEND", b"")


def framed(b):
    return struct.pack("<Q", len(b)) + b


def job(number, html, given=()):
    """The words that drawn/desk.blood reads: lay this out, 600 points wide on a screen with one dot to a point."""
    b = struct.pack("<QBQ", 1, 1, number) + text(html) + struct.pack("<fffB", 600.0, 40.0, 1.0, 0) + text("") + b"\0" + struct.pack("<Q", len(given))
    for name, file in given:
        b += text(name) + struct.pack("<Q", len(file)) + file
    return framed(b)


def piece(number, top):
    return framed(struct.pack("<QBQQQfBQQ", 1, 2, number, top, 512, 1.0, 1, 0, 0))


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
            # It has looked for the fonts when it says so.
            if p.stdout.read(8 + 5)[8:] != b"ready":
                return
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


def is_laid_out(said, number):
    return said[:1] == b"\1" and struct.unpack("<Q", said[1:9])[0] == number


said, code, most, took = ask([job(5, SMALL), piece(5, 0), job(6, SMALL), piece(7, 0)])
check(len(said) == 4 and code == 0 and is_laid_out(said[0], 5) and b"Hello" in said[0] and len(said[1]) == 33 + 600 * 40 * 4 or len(said) == 4 and is_laid_out(said[1], 5), f"a small message is laid out and drawn: {most >> 20} MiB, {took:.1f} s")
check(is_laid_out(said[2], 6) and said[3] == b"\0" + struct.pack("<Q", 7), "and the next one too, and one that is not there is said to be gone")

row = "<tr><td style=\"color:#112233;padding:4px;border:1px solid #445566\"><b>Some</b> words <i>here</i></td></tr>"
rows = "<div><table>" + row * 1500 + "</table></div>"
page = "<div>" + "<p>%s</p>" % ("Some words that are here. " * 36) * 600 + "</div>"
for name, html in ("a long table", rows), ("a long text", page):
    said, code, most, took = ask([job(7, html), piece(7, 20480)])
    check(len(said) == 2 and code == 0 and is_laid_out(said[0], 7) and is_laid_out(said[1], 7) and most < MOST // 2, f"{name} is laid out and drawn with room to spare: {len(html)} bytes, {most >> 20} MiB, {took:.1f} s")

deep = "<table><tr><td>" * 24 + "Hello" + "</td></tr></table>" * 24
said, code, most, took = ask([job(8, deep)])
check(len(said) == 1 and is_laid_out(said[0], 8) and b"Hello" in said[0], f"24 tables in each other are laid out: {most >> 20} MiB, {took:.1f} s")

# The window never hands over pictures as large as these. What draws has its own end all the same. macOS has no such limit.
if sys.platform != "darwin":
    large = [(f"cid:{n}", picture(11000, 11000)) for n in range(4)]
    said, code, most, took = ask([job(9, "".join(f'<img src="{name}" width="50" height="50">' for name, _ in large), large), job(10, SMALL)])
    print(f"      four pictures of 121 million dots: ended with {code}, {most >> 20} MiB, {took:.1f} s, said {[len(s) for s in said]}", flush=True)
    check(most < MOST + (64 << 20), "it never had more memory than it may")
    check(code not in (0, None) or len(said) == 2, "and one that wants more than that ends, or leaves the pictures out")
said, code, most, took = ask([job(11, SMALL)])
check(len(said) == 1 and code == 0, "the next process draws the next message")
