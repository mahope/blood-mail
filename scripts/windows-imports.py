#!/usr/bin/env python3
"""Fails when a program for Windows needs a library that Windows does not come with. Such a program ends before its first line on a
computer where nobody has installed that library, and it runs well on the one where it was built.
Usage: scripts/windows-imports.py PROGRAM...   or   --test"""
import struct
import sys

# What our programs use, and Windows 10 and 11 have. A new name fails until somebody has looked it up and put it here.
WINDOWS = """advapi32 api-ms-win-core-synch-l1-2-0 api-ms-win-core-winrt-l1-1-0 api-ms-win-core-winrt-string-l1-1-0 bcrypt crypt32 d3d12 dbghelp dcomp dwmapi dwrite dxgi gdi32 imm32 kernel32 ntdll ole32 oleaut32
propsys shell32 uiautomationcore user32 winmm ws2_32""".split()
# The C library of Windows itself has many of these. Others with such names are looked up one by one: older versions do not have them all.
C_LIBRARY = "api-ms-win-crt-"


def imports(b):
    """The libraries a program names, also those it only loads when they are used."""
    try:
        pe, = struct.unpack_from("<I", b, 0x3C)
        if b[:2] != b"MZ" or b[pe:pe + 4] != b"PE\0\0":
            raise ValueError("it is not a program for Windows")
        count, = struct.unpack_from("<H", b, pe + 6)
        size, = struct.unpack_from("<H", b, pe + 20)
        head = pe + 24
        if struct.unpack_from("<H", b, head)[0] != 0x20B:
            raise ValueError("it is not a 64-bit program")
        tables, = struct.unpack_from("<I", b, head + 108)
        parts = [struct.unpack_from("<IIII", b, head + size + 40 * n + 8) for n in range(count)]

        def at(address):
            for _, start, length, place in parts:
                if start <= address < start + length:
                    return address - start + place
            raise ValueError("an address in it points at nothing")

        found = []
        # The number of the table, the length of a row, and where the name is in a row.
        for table, row, name in ((1, 20, 12), (13, 32, 4)):
            start = struct.unpack_from("<I", b, head + 112 + 8 * table)[0] if table < tables else 0
            place = at(start) if start else None
            while place is not None:
                if len(b) < place + row:
                    raise ValueError("a table in it has no end")
                if not any(b[place:place + row]):
                    break
                text = at(struct.unpack_from("<I", b, place + name)[0])
                found.append(b[text:b.index(b"\0", text)].decode("ascii"))
                place += row
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ValueError(f"it cannot be read: {e}")
    if not found:
        raise ValueError("it names no library at all, so it has not been read right")
    return found


def missing(names):
    def known(name):
        low = name.lower()
        return low.endswith(".dll") and (low[:-4] in WINDOWS or low.startswith(C_LIBRARY))
    return [n for n in names if not known(n)]


def program(direct, late=()):
    """The smallest file with these names in it."""
    start, place = 0x1000, 0x400
    size = 20 * (len(direct) + 1) + 32 * (len(late) + 1)
    rows, text = b"", b""
    for n in direct:
        rows += struct.pack("<IIIII", 1, 0, 0, start + size + len(text), 1)
        text += n.encode() + b"\0"
    rows += bytes(20)
    for n in late:
        rows += struct.pack("<IIIIIIII", 1, start + size + len(text), 1, 1, 1, 0, 0, 0)
        text += n.encode() + b"\0"
    rows += bytes(32)
    tables = [(0, 0)] * 16
    tables[1] = (start, 20)
    if late:
        tables[13] = (start + 20 * (len(direct) + 1), 32)
    head = struct.pack("<H", 0x20B) + bytes(106) + struct.pack("<I", 16) + b"".join(struct.pack("<II", *t) for t in tables)
    b = b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, len(head), 0) + head
    data = rows + text
    b += b".rdata\0\0" + struct.pack("<IIII", len(data), start, len(data), place) + bytes(16)
    return b.ljust(place, b"\0") + data


def test():
    good = ["KERNEL32.dll", "api-ms-win-crt-heap-l1-1-0.dll", "WS2_32.dll"]
    assert missing(imports(program(good))) == []
    assert imports(program(good, ["dcomp.dll"])) == good + ["dcomp.dll"]
    assert missing(imports(program(["KERNEL32.dll", "VCRUNTIME140.dll"]))) == ["VCRUNTIME140.dll"]
    assert missing(imports(program(good, ["MSVCP140.dll"]))) == ["MSVCP140.dll"], "one that is only loaded when it is used"
    others = ["api-ms-win-core-synch-l1-2-1.dll", "kernel32.dll.exe", "kernel32", "ucrtbased.dll", "vcruntime140_1.dll"]
    assert missing(others) == others
    whole = program(good)
    for wrong in (b"", b"\x7fELF" + bytes(200), program([]), whole[:0x410], whole[:-3], whole.replace(b"PE\0\0", b"PX\0\0")):
        try:
            imports(wrong)
        except ValueError:
            continue
        raise AssertionError(f"{len(wrong)} bytes that are wrong were taken")
    print("ok    windows-imports")


def main():
    if sys.argv[1:] == ["--test"]:
        return test()
    if not sys.argv[1:]:
        sys.exit("windows-imports: name the programs")
    for path in sys.argv[1:]:
        try:
            with open(path, "rb") as f:
                names = imports(f.read())
        except (OSError, ValueError) as e:
            sys.exit(f"windows-imports: {path}: {e}")
        if missing(names):
            sys.exit(f"windows-imports: {path} needs what Windows does not come with: {' '.join(missing(names))}")
        print(f"ok    {path}: Windows has all {len(names)} libraries it needs")


main()
