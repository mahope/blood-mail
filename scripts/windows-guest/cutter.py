"""Cuts the machine off when the guest asks for it, as when the power is gone: cutter.py SERIAL PID

The guest writes `CUT CASE STEP` on its first serial port, which is the file SERIAL. PID is the machine, and leads a group of its own. The file cut-PID gets the case and
the step right before that, so that run.sh waits for this. It says only that the machine is about to be cut off. This ends with 0 when it has done it, and with 1 when there was
no machine any more. `was_cut` in run.sh is what says that a cut has landed.
"""
import os
import re
import signal
import sys
import time

serial, pid = sys.argv[1], int(sys.argv[2])


def cut():
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        sys.exit(1)
    sys.exit(0)


seen = b""
with open(serial, "rb") as f:
    while True:
        seen = seen[-4096:] + f.read()
        found = re.search(rb"\d\d:\d\d:\d\d CUT (cut-[01][0-9]-v01[0-3]) (changed|swapped|named|noted)\r?\n", seen)
        if found:
            with open(f"cut-{pid}", "wb") as out:
                out.write(found[1] + b" " + found[2] + b"\n")
            cut()
        time.sleep(0.002)
