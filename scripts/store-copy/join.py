# Writes what is run on the computer, from swap.py and copy.py as they are. It stops when one of them is not the one that this was made for.
#     python join.py same > same-joined.py           swap.py, with same.py in the place of its own `main`
#     python join.py newer > newer-joined.py         swap.py, with same.py and newer.py in the place of its own `main`
#     python join.py copy VERSION > copy-joined.py   copy.py for a program that was put there by hand, and with the room that this change needs
#                                                    VERSION is only a part of the name of the copy: 0.1.8, or format-21
import hashlib, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
SUMS = {"swap.py": "0b639c76ecd7a1782236e4aed2ca7e8c19627e48ebb48c3f7dd2977e025bb123", "copy.py": "8374d31effb770afaaea81fca1089c400d2204512f5c97d9bc5930cc3b94ef86"}


def text_of(name):
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SUMS[name]: sys.exit(f"{name} is not the one that was meant")
    return raw.decode("utf-8")


def change(text, *pairs):
    for a, b in pairs:
        if text.count(a) != 1: sys.exit("a line to change is not there once")
        text = text.replace(a, b)
    return text


def same(swap, *names, says="Puts another version"):
    at = swap.index("\ntry: code = main()\n")
    return f"# Made by join.py from swap.py and {' and '.join(names)}. What it does is said at `{says}` below.\n" + swap[:at] + "\n" + "".join((HERE / n).read_text("utf-8") for n in names) + swap[at:]


# A program that stays beside the clock has no window that can be seen, or goes on when that one is closed. It always has a hidden one that means
# "quit" when it is closed, with a class that begins with this. Older versions have none, and there it is as before.
HEARS = '''def hears(pids):
    found = []
    def one(h, _):
        pid, name = w.DWORD(), ctypes.create_unicode_buffer(200)
        U.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(pid))
        U.GetClassNameW(w.HWND(h), name, 200)
        if pid.value in pids and name.value.startswith("mail.window."): found.append(h)
        return True
    U.EnumWindows(CALL(one), 0)
    return found


'''


# A message in HTML is drawn in a second process of the same program, without a window. It ends by itself when the first one is gone, but one that is
# slow must not be taken for the program. So when there is one of ours and no window, it is waited for a little, and then the program is started.
OPENS = ('''        if not processes(folder)[0]: subprocess.Popen([os.path.join(folder, "mail-app.exe")], cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"windows": len(windows(processes(folder)[0])) if wait(lambda: windows(processes(folder)[0]), ask["most"]) else 0}
''', '''        began, last = time.monotonic(), None
        while time.monotonic() - began < ask["most"]:
            apps, now = processes(folder)[0], time.monotonic()
            if windows(apps): break
            if last is None and (not apps or hears(apps) or now - began > 15) or last is not None and not apps and now - last > 5:
                last = now
                subprocess.Popen([os.path.join(folder, "mail-app.exe")], cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(0.25)
        return {"windows": len(windows(processes(folder)[0]))}
''')


def newer():
    """While the store is changed the disk is looked at all the time, and the change is ended before it has too little room. And a program beside the
    clock can be closed. That one may first wait for mail that can still be taken back, and for a slow server."""
    line = "            least = min(least, shutil.disk_usage(STORE.parent).free)\n"
    return same(change(text_of("swap.py"), (line, line + '            if least < KEEP_FREE: raise Stop("there is too little room")\n'), ("CLOSING = 60  #", "CLOSING = 90  #"), OPENS, ("def idle():\n", HEARS + "def idle():\n"), ("        found = windows(apps)\n        for h in found", "        found = hears(apps) or windows(apps)\n        for h in found")), "same.py", "newer.py", says="Puts a version with a newer format")


def copy(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+|format-\d+", version): sys.exit("that is not a version")
    return "# Made by join.py from copy.py, for a change that only needs room for the copy.\n" + change(
        text_of("copy.py"),
        ("import datetime, hashlib, os,", "import datetime, hashlib, json, os,"),
        ('    try: lines = (VERSIONS / "state")', '''    if not (VERSIONS / "state").exists():
        # It was put there by hand, and has taken no version by itself.
        path = VERSIONS.parent / "mail.exe"
        try: r = subprocess.run([str(path), "version", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError): raise Stop("the program does not say which version it is") from None
        if r.returncode != 0: raise Stop("the program does not say which version it is")
        say("version", re.fullmatch(r"[0-9.]+", json.loads(r.stdout)["version"]).group())
        return path
    try: lines = (VERSIONS / "state")'''),
        ("SPARE = 17_000_000_000  # bytes that stay free, on top of what the next version asks for", "SPARE = 20 << 30  # bytes that stay free"),
        ("    # Two copies while it is tried, and then all that the next version asks for, and still room to spare.\n    needs = size * 2 + (size * 2 + size // 5 + 67_108_864) + SPARE", "    # Two copies while it is tried. The change itself does not write in the store.\n    needs = size * 2 + SPARE"),
        ("left, needs = shutil.disk_usage(STORE.parent).free, size * 2 + size // 5 + 67_108_864 + SPARE", "left, needs = shutil.disk_usage(STORE.parent).free, SPARE"),
        ("before-0.1.6-", f"before-{version}-"),
    )


def own(was, now):
    """The way back that the owner has in the Start menu: `newer`, with own.py in the place of its `main`."""
    if not all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in (was, now)): sys.exit("that is not a version")
    text = newer()
    at = text.index("\ntry: code = main()\n")
    return text[:at] + f'\n\nFROM, TO = "{was}", "{now}"\n' + (HERE / "own.py").read_text("utf-8") + text[at:]


made = own(*sys.argv[2:]) if sys.argv[1:2] == ["own"] and len(sys.argv) == 4 else same(text_of("swap.py"), "same.py") if sys.argv[1:] == ["same"] else newer() if sys.argv[1:] == ["newer"] else copy(sys.argv[2]) if sys.argv[1:2] == ["copy"] and len(sys.argv) == 3 else sys.exit("say same, newer, copy VERSION, or own FROM TO")
sys.stdout.buffer.write(made.encode("utf-8"))
