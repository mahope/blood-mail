"""Cuts the machine off when the guest asks for it, as when the power is gone: cutter.py SERIAL PID LOG

The guest writes `CUT CASE STEP` on its first serial port, which is the file SERIAL. PID is the machine, and leads a group of its own.
"""
import os
import re
import signal
import sys
import time

serial, pid, log = sys.argv[1], int(sys.argv[2]), sys.argv[3]
seen = b""
with open(serial, "rb") as f:
    while True:
        seen = seen[-4096:] + f.read()
        found = re.search(rb"\d\d:\d\d:\d\d CUT (cut-[01][0-9]-v01[0-3]) (changed|swapped|named|noted)\r?\n", seen)
        if found:
            os.killpg(pid, signal.SIGKILL)
            case, step = found[1].decode("ascii", "replace"), found[2].decode("ascii", "replace")
            open(f"cut-{pid}", "w").close()
            with open(log, "a") as out:
                out.write(f"{time.strftime('%H:%M:%S')} PASS {case} landed, the machine was cut off when it was at the step {step}\n")
            break
        time.sleep(0.002)
