"""Writes invented mail for a large store: letters.py FOLDER ORDINARY LARGE MEGABYTES. What is attached cannot be made smaller."""
import base64
import os
import random
import sys

folder, ordinary, large, size = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
os.makedirs(folder)
pick = random.Random(4)
words = ["".join(pick.choice("abdefgiklmnoprstuv") for _ in range(pick.randint(2, 10))) for _ in range(20000)]


def letter(n, attached):
    text = "\r\n".join(" ".join(pick.choices(words, k=11)) for _ in range(pick.randint(10, 120)))
    day = 1 + n % 28
    head = f"From: Person {n % 900} <p{n % 900}@example.org>\r\nTo: bulk@example.test\r\nSubject: {' '.join(pick.choices(words, k=4))} {n}\r\nDate: {day} Nov 2025 {n % 24:02}:{n % 60:02}:00 +0100\r\nMessage-ID: <n{n}.{attached}@example.org>\r\nMIME-Version: 1.0\r\n"
    if not attached:
        return (head + "Content-Type: text/plain; charset=utf-8\r\n\r\n" + text + "\r\n").encode()
    body = base64.encodebytes(os.urandom(attached << 20)).replace(b"\n", b"\r\n")
    parts = f'Content-Type: multipart/mixed; boundary="cut"\r\n\r\n--cut\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{text}\r\n--cut\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename="file{n}.bin"\r\nContent-Transfer-Encoding: base64\r\n\r\n'
    return (head + parts).encode() + body + b"--cut--\r\n"


for n in range(ordinary + large):
    with open(f"{folder}/{n:06}.eml", "wb") as f:
        f.write(letter(n, size if n >= ordinary else 0))
