# Makes one more copy, on Windows, of the copy that a new version made of the store before it changed it. The program removes its own after a week.
#
#     python -I -X utf8 - copy ID MINUTES < keep.py     ID is the 16 letters at the end of `mail.db.original-ID`
#     python -I -X utf8 - look ID < keep.py             whether that file is there, and how old the note is that its week is counted from
#     python -I -X utf8 - kept ID < keep.py             the copies that this has made
#
# The program can stay open. The file is only read, and nothing is ever moved, written over or removed, but for what this same run has made. The copy
# gets its name when the file was read before, the copy was read back, and the file was read once more, and the three sums are one. The ID is the
# beginning of that sum, so it is also seen that it is the right file. Only this user can read the copy. Only numbers and fixed words are written.
import contextlib, ctypes, datetime, hashlib, msvcrt, os, pathlib, re, shutil, subprocess, sys, time

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
FOLDER = HOME / "mail"
COPIES = HOME / "blood-mail-backup"
LOCK = HOME / "blood-mail-swap" / "lock"
PART = 4 << 20
SPARE = 20 << 30  # bytes of the disk that stay free
MEMORY = 4 << 30  # bytes of memory that are free when it begins
START = time.monotonic()


class Stop(Exception): pass


def say(name, answer):
    # When nobody listens any more, it still ends as it should.
    with contextlib.suppress(OSError, ValueError): print(f"{name}: {answer}", flush=True)


def since(): return f"{time.monotonic() - START:.0f} s"
def yes(x): return "yes" if x else "NO"


def ask(tool, *words):
    """What a tool that comes with Windows answers, or None when it fails. It shows no window."""
    call = [str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / tool), *words]
    try: r = subprocess.run(call, capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=0x08000000)
    except (OSError, subprocess.SubprocessError): return None
    return r.stdout if r.returncode == 0 else None


def only_mine(path):
    """Whether one user, and nobody else, is on the list of who can use it. Every one on the list is written as NAME:(what they may do)."""
    out = ask("icacls.exe", str(path))
    return out is not None and out.count(b":(") == 1


def close_to_others(folder):
    who = re.search(rb"S-1-[0-9-]+", ask("whoami.exe", "/user", "/fo", "csv", "/nh") or b"")
    if not who or ask("icacls.exe", str(folder), "/inheritance:r", "/grant:r", f"*{who.group().decode()}:(OI)(CI)F") is None or not only_mine(folder): raise Stop("the folder cannot be closed to others")


def free_memory():
    class Memory(ctypes.Structure): _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ("total", "free", "a", "b", "c", "d", "e")]
    m = Memory()
    m.size = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): raise Stop("the memory cannot be seen")
    return m.free


def free_disk(): return shutil.disk_usage(FOLDER).free


def step_back():
    """Everything else on the computer goes first, also at the disk."""
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x00100000))


def plain(path):
    """A file of its own, and no link to another place."""
    return path.is_file() and not path.is_symlink() and path.resolve() == path.absolute()


class Going:
    def __init__(self, minutes): self.limit, self.n = minutes * 60, 0

    def look(self):
        if time.monotonic() - START > self.limit: raise Stop("it takes too long")
        self.n += 1
        if self.n % 16 == 0 and free_disk() < SPARE: raise Stop("the disk has too little room now")


def read_all(f, going, to=None):
    h = hashlib.sha256()
    f.seek(0)
    while d := f.read(PART):
        h.update(d)
        if to: to.write(d)
        going.look()
    return h.hexdigest()


def finished(which): return [p for p in COPIES.glob(f"kept-{which}-*/mail.db") if p.is_file()]
def unfinished(which): return list(COPIES.glob(f"kept-{which}-*/unfinished"))


def copy(which, minutes):
    if not re.fullmatch(r"[1-9][0-9]?", minutes): raise Stop("how many minutes may it take?")
    going, source = Going(int(minutes)), FOLDER / f"mail.db.original-{which}"
    # Windows puts what the Python from its shop writes here somewhere else, and says nothing.
    if any("windowsapps" in str(p).lower() for p in (sys.executable, sys.base_prefix, os.path.realpath(sys.executable))): raise Stop("this Python cannot make files where they belong")
    there = plain(source)
    say("the file is there", yes(there))
    if not there: raise Stop("there is nothing to copy. Nothing was made")
    if os.path.lexists(COPIES) and (COPIES.is_symlink() or COPIES.resolve() != COPIES.absolute()): raise Stop("the folder for copies is somewhere else. Nothing was made")
    was = source.stat()
    disk, memory = free_disk(), free_memory()
    say("size", f"{was.st_size} bytes, {was.st_size / 1e9:.2f} GB")
    say("disk free", f"{disk / 1e9:.2f} GB, asked for {(was.st_size + SPARE) / 1e9:.2f} GB")
    say("memory free", f"{memory / 2**30:.1f} GB, asked for {MEMORY / 2**30:.1f} GB")
    if unfinished(which): say("left by an earlier run, and not touched", len(unfinished(which)))
    if finished(which): raise Stop("there is a copy already. Nothing was made")
    if disk < was.st_size + SPARE: raise Stop("the disk has too little room. Nothing was made")
    if memory < MEMORY: raise Stop("there is too little free memory. Nothing was made")
    say("everything else goes first", yes(step_back()))
    folder = COPIES / datetime.datetime.now().strftime(f"kept-{which}-%Y%m%d-%H%M%S")
    half, whole = folder / "unfinished", folder / "mail.db"
    COPIES.mkdir(exist_ok=True)
    folder.mkdir()
    made = done = False
    try:
        close_to_others(folder)
        # While this has the file open, Windows lets nobody remove it.
        with open(source, "rb") as f:
            first = read_all(f, going)
            say("the file, before", f"{first}, {since()}")
            if not first.startswith(which): raise Stop("the file is not the one that its name says")
            with open(half, "xb") as b:
                made = True
                read = read_all(f, going, b)
                b.flush()
                os.fsync(b.fileno())
            with open(half, "rb") as b: second = read_all(b, going)
            say("the copy", f"{second}, {since()}")
            third = read_all(f, going)
            say("the file, after", f"{third}, {since()}")
        now = source.stat()
        if not first == read == second == third or (now.st_size, now.st_mtime_ns) != (was.st_size, was.st_mtime_ns): raise Stop("the sums are not the same")
        if not only_mine(half): raise Stop("others can read the copy")
        # Windows gives no file a name that is taken.
        os.rename(half, whole)
        done = True
    finally:
        if not done:
            # Only what was made above, by its whole name.
            for _ in range(10):
                if not made or not half.exists(): break
                with contextlib.suppress(OSError): half.unlink()
                if half.exists(): time.sleep(1)
            with contextlib.suppress(OSError): folder.rmdir()
            say("what this run had made is removed", yes(not folder.exists()))
    say("all three sums are the same", "yes")
    say("the copy is there, and has the right size", yes(whole.stat().st_size == was.st_size))
    say("only this user can read it", yes(only_mine(whole) and only_mine(folder)))
    say("the file is still there", yes(plain(source)))
    say("disk free after", f"{free_disk() / 1e9:.2f} GB")
    say("all of it", f"GREEN, {since()}")


def look(which):
    source = FOLDER / f"mail.db.original-{which}"
    say("the file is there", yes(source.is_file()))
    seen = FOLDER / f"mail.db.original-{which}.seen"
    say("days since its week began", f"{(time.time() - seen.stat().st_mtime) / 86400:.1f}" if seen.is_file() else "it has not begun")


def kept(which):
    for p in finished(which): say("a copy", f"{p.stat().st_size} bytes")
    say("copies", len(finished(which)))
    say("unfinished", len(unfinished(which)))


def main():
    what, words = (sys.argv[1:] or [""])[0], sys.argv[2:]
    does = {"copy": (2, copy), "look": (1, look), "kept": (1, kept)}
    if what not in does or len(words) != does[what][0] or not re.fullmatch(r"[0-9a-f]{16}", words[0]): raise Stop("say copy ID MINUTES, look ID or kept ID")
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    if what != "copy" or not LOCK.is_file():
        does[what][1](*words)
        return 0
    # The same lock as a change of the program takes, so the two never run at once, also when the other end is gone.
    with open(LOCK, "a+b") as f:
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("the program is being changed now. Nothing was made") from None
        copy(*words)
    return 0


try: code = main()
except Stop as e:
    say("STOP", e)
    code = 2
except BaseException as e:  # never the text, because it can have a path in it
    say("error", type(e).__name__)
    code = 1
with contextlib.suppress(OSError, ValueError): sys.stdout.flush()
os._exit(code)
