"""Writes invented mail for a large store. What is attached cannot be made smaller.

letters.py many FOLDER ORDINARY LARGE MEGABYTES
letters.py one FILE SUBJECT MEGABYTES
"""
import base64
import os
import random
import sys

pick = random.Random(4)
words = ["".join(pick.choice("abdefgiklmnoprstuv") for _ in range(pick.randint(2, 10))) for _ in range(20000)]


def letter(n, attached, subject=""):
    text = "\r\n".join(" ".join(pick.choices(words, k=11)) for _ in range(pick.randint(10, 120)))
    day = 1 + n % 28
    head = f"From: Person {n % 900} <p{n % 900}@example.org>\r\nTo: bulk@example.test\r\nSubject: {subject or ' '.join(pick.choices(words, k=4)) + f' {n}'}\r\nDate: {day} Nov 2025 {n % 24:02}:{n % 60:02}:00 +0100\r\nMessage-ID: <{subject}n{n}.{attached}@example.org>\r\nMIME-Version: 1.0\r\n"
    if not attached:
        return (head + "Content-Type: text/plain; charset=utf-8\r\n\r\n" + text + "\r\n").encode()
    body = base64.encodebytes(os.urandom(attached << 20)).replace(b"\n", b"\r\n")
    parts = f'Content-Type: multipart/mixed; boundary="cut"\r\n\r\n--cut\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{text}\r\n--cut\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename="file{n}.bin"\r\nContent-Transfer-Encoding: base64\r\n\r\n'
    return (head + parts).encode() + body + b"--cut--\r\n"


if sys.argv[1] == "one":
    with open(sys.argv[2], "wb") as f:
        f.write(letter(0, int(sys.argv[4]), sys.argv[3]))
else:
    folder, ordinary, large, size = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    os.makedirs(folder)
    for n in range(ordinary + large):
        with open(f"{folder}/{n:06}.eml", "wb") as f:
            f.write(letter(n, size if n >= ordinary else 0))
