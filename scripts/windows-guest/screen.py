"""Says of a picture of the screen only numbers, so that nobody can read what stands in it: screen.py PICTURE LAST

PICTURE is a PPM, as QEMU makes it. It says how wide and high it is, the average of red, green and blue, and how much of it has changed since the one
before, in percent. LAST is a file with one sum for each 16 dots of that one, and gets those of this one.
"""
import os
import re
import sys
import zlib

with open(sys.argv[1], "rb") as f:
    data = f.read()
wide, high = map(int, re.match(rb"P6\s+(\d{1,5})\s+(\d{1,5})\s+255\s", data).groups())
dots = memoryview(data)[len(data) - wide * high * 3:]
if not wide or not high or len(data) < wide * high * 3:
    raise ValueError
sums = b"".join(zlib.crc32(dots[at:at + 48]).to_bytes(4, "big") for at in range(0, len(dots), 48))
before = b""
if os.path.exists(sys.argv[2]):
    with open(sys.argv[2], "rb") as f:
        before = f.read()
with open(sys.argv[2], "wb") as f:
    f.write(sums)
said = "nothing to compare it with"
if len(before) == len(sums):
    other = sum(before[at:at + 4] != sums[at:at + 4] for at in range(0, len(sums), 4))
    # Up, so that 0 is only said when nothing at all has changed.
    said = f"{-(-other * 100 // (len(sums) // 4))} percent changed since the one before"
print(f"{wide} x {high}, average colour {' '.join(str(sum(dots[c::3]) // (wide * high)) for c in range(3))}, {said}")
