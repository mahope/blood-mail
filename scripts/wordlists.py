#!/usr/bin/env python3
"""Builds the word lists of the spelling check in spell/.

    python3 -I scripts/wordlists.py FOLDER

FOLDER holds the two sources, which are not in the repository:

    cor1.5.1.0.tsv          https://ordregister.dk/files/cor1.5.1.0.tsv
    scowl-2020.12.07.tar.gz http://downloads.sourceforge.net/wordlist/scowl-2020.12.07.tar.gz

The licences of both are in spell/LICENSES.md. The lists are written as Blood source, so that the
program carries them and needs no file beside it.
"""

import hashlib
import sys
import tarfile
import unicodedata
from pathlib import Path

SOURCES = {
    "cor1.5.1.0.tsv": "1c4d1c06bd676e66be8e8c0af68615c8a892472a05af3b261ba8a9d1f2d2b82b",
    "scowl-2020.12.07.tar.gz": "5587667caa20c4891390c2d42dbb4d5c4c3f41bee77af1457ece3ba23fb859cc",
}
# The English lists of SCOWL up to this size, as its own dictionaries use them.
LARGEST = 60
ENGLISH = ("english-words", "american-words", "british-words", "british_z-words", "english-proper-names",
           "english-upper", "american-upper", "british-upper", "english-contractions", "english-abbreviations")
CODES = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
EVERY = 32
PIECE = 60_000


def plain(word):
    """A word the check can meet: letters, with a hyphen, a full stop or an apostrophe inside."""
    if not 0 < len(word.encode()) <= 60 or not word[0].isalpha():
        return False
    return all(c.isalpha() or c in "-'." for c in word)


def danish(folder):
    words = set()
    for line in (folder / "cor1.5.1.0.tsv").read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        # N is standard Danish and K is correct but not standardised. U is made by a machine.
        if len(fields) < 6 or fields[5] not in ("N", "K"):
            continue
        words.update(w for w in fields[4].split(" ") if plain(w))
    return words


def english(folder):
    words = set()
    with tarfile.open(folder / "scowl-2020.12.07.tar.gz") as tar:
        for member in tar.getmembers():
            parts = member.name.split("/")
            if len(parts) != 3 or parts[1] != "final" or not member.isfile():
                continue
            kind, _, size = parts[2].rpartition(".")
            if kind not in ENGLISH or not size.isdigit() or int(size) > LARGEST:
                continue
            text = tar.extractfile(member).read().decode("latin-1")
            words.update(w for w in text.splitlines() if plain(w))
    return words


def front_coded(words):
    """Sorted by their bytes. A word says how many bytes it shares with the one before it, and every
    32nd shares none, so that a reader can start there."""
    out, before = [], b""
    for i, word in enumerate(sorted(w.encode() for w in words)):
        same = 0
        if i % EVERY:
            while same < min(len(before), len(word), len(CODES) - 1) and before[same] == word[same]:
                same += 1
            # Never in the middle of a letter.
            while same and (word[same:same + 1] or b"\0")[0] & 0xC0 == 0x80:
                same -= 1
        out.append(CODES[same] + word[same:].decode() + "\n")
        before = word
    return out


def pieces(lines):
    piece, size = [], 0
    for i, line in enumerate(lines):
        piece.append(line)
        size += len(line.encode())
        # A reader starts at every 32nd word, so a piece ends just before one.
        if size >= PIECE and (i + 1) % EVERY == 0:
            yield "".join(piece)
            piece, size = [], 0
    if piece:
        yield "".join(piece)


def write(path, name, what, words):
    lines = front_coded(words)
    parts = [p.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$").replace("\n", "\\n") for p in pieces(lines)]
    body = "".join(f'const {name}_{i}: str = "{p}"\n' for i, p in enumerate(parts))
    listed = ", ".join(f"{name}_{i}" for i in range(len(parts)))
    path.write_text(
        f"namespace spell\n\n// Made by scripts/wordlists.py. Do not edit. {what} See LICENSES.md.\n\n{body}"
        f"\nconst {name}_COUNT: u64 = {len(lines)}\nfn {name.lower()}_pieces() -> [str; {len(parts)}] {{ [{listed}] }}\n",
        encoding="utf-8",
    )
    print(f"{path}: {len(lines)} words, {path.stat().st_size} bytes")


def main():
    folder = Path(sys.argv[1])
    for name, sha in SOURCES.items():
        got = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if got != sha:
            sys.exit(f"{name} is not the file the lists were made from: {got}")
    out = Path(__file__).resolve().parent.parent / "spell"
    out.mkdir(exist_ok=True)
    assert unicodedata.normalize("NFC", "å") == "å"
    write(out / "words_da.blood", "DANISH", "The forms of Det Centrale Ordregister, COR 1.5.1.0.", danish(folder))
    write(out / "words_en.blood", "ENGLISH", "SCOWL 2020.12.07 up to size 60.", english(folder))


if __name__ == "__main__":
    main()
