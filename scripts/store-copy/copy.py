# Makes a whole copy of the store on Windows for versions without `mail backup` (0.1.3 and older), and proves that it can be used.
#
#     python -I -X utf8 - MINUTES < copy.py
#
# The store itself is only read. Everything is made in a new folder: first in `trying` in it, and the copy gets its place only when all of it
# has been proved. `trying` is the only thing that is ever removed, and only when this run made it. It stops, and leaves nothing, when the
# program runs or starts meanwhile, when there is too little room, or when it takes more than MINUTES. Only this user can read the copy.
# Only numbers and fixed words are written.
import datetime, hashlib, os, pathlib, re, shutil, sqlite3, subprocess, sys, threading, time

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
STORE = HOME / "mail" / "mail.db"
VERSIONS = HOME / "Programs" / "Blood Mail" / "versions"
COPIES = HOME / "blood-mail-backup"
TABLES = ("accounts", "folders", "messages", "drafts", "posts")
PART = 4 << 20
SPARE = 17_000_000_000  # bytes that stay free, on top of what the next version asks for
START = time.monotonic()
if len(sys.argv) != 2 or not re.fullmatch(r"[1-9][0-9]?", sys.argv[1]): sys.exit("how many minutes may it take?")
LIMIT = int(sys.argv[1]) * 60  # seconds for all of it


class Stop(Exception): pass


def say(name, answer): print(f"{name}: {answer}", flush=True)
def since(): return f"{time.monotonic() - START:.0f} s"


def ask(tool, *words):
    """What a tool that comes with Windows answers, or None when it fails."""
    call = [str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / tool), *words]
    try: r = subprocess.run(call, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.SubprocessError): return None
    return r.stdout if r.returncode == 0 else None


def count(name):
    out = ask("tasklist.exe", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {name}")
    return None if out is None else out.lower().count(f'"{name}"'.encode())


def only_mine(path):
    """Whether one user, and nobody else, is on the list of who can use it. Every one on the list is written as NAME:(what they may do)."""
    out = ask("icacls.exe", str(path))
    return out is not None and out.count(b":(") == 1


def close_to_others(folder):
    who = re.search(rb"S-1-[0-9-]+", ask("whoami.exe", "/user", "/fo", "csv", "/nh") or b"")
    if not who or ask("icacls.exe", str(folder), "/inheritance:r", "/grant:r", f"*{who.group().decode()}:(OI)(CI)F") is None or not only_mine(folder): raise Stop("the folder cannot be closed to others")


def running(name):
    """How many there are. None when the list cannot even find this program itself."""
    return count(name) if count(os.path.basename(sys.executable).lower()) else None


def program():
    """The version in use, by its own path. The program beside `versions` first ends what an update has begun, and that can put a copy in the
    place of the real store. One that is started by its own path looks at none of it."""
    try: lines = (VERSIONS / "state").read_text("utf-8").split("\n")
    except (OSError, UnicodeError): raise Stop("it cannot be seen which version is used") from None
    now = [l[4:] for l in lines if l.startswith("now ")]
    if lines[0] != "mail versions 1" or lines[-2:] != ["end", ""] or len(now) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", now[0]): raise Stop("it cannot be seen which version is used")
    if any(l.split(" ")[0] in ("trial", "stopped", "unable", "copy", "restore") for l in lines): raise Stop("an update has begun and not ended")
    path = VERSIONS / now[0] / "mail.exe"
    if not path.is_file(): raise Stop("the version in use is not there")
    say("version", now[0])
    return path


def beside(): return [e for e in ("-wal", "-journal") if (STORE.parent / (STORE.name + e)).exists()]


class Watch:
    """Looks whether the store is as it was. The log is looked for each time, the programs every five seconds."""

    def __init__(self):
        self.at = 0.0
        self.was = self.now()

    def now(self):
        s = STORE.stat()
        return s.st_size, s.st_mtime_ns

    def look(self, all=False):
        if time.monotonic() - START > LIMIT: raise Stop("it takes too long")
        if beside(): raise Stop("the store is in use")
        if all or time.monotonic() - self.at > 5:
            if running("mail.exe") != 0 or running("mail-app.exe") != 0: raise Stop("the program runs, or it cannot be seen whether it does")
            if self.now() != self.was: raise Stop("the store has changed")
            self.at = time.monotonic()


def copy(source, target, watch):
    """Copies to a new file, and gives the sum of what was read."""
    h = hashlib.sha256()
    with open(source, "rb") as a, open(target, "xb") as b:
        while d := a.read(PART):
            h.update(d)
            b.write(d)
            watch.look()
        b.flush()
        os.fsync(b.fileno())
    return h.hexdigest()


def sum_of(path, watch):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while d := f.read(PART):
            h.update(d)
            watch.look()
    return h.hexdigest()


def numbers(path):
    """Reads all of a copy, and counts what is in it. Nobody else has it, so no lock is taken and nothing can be written."""
    c = sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
    clock = threading.Timer(max(1, LIMIT - (time.monotonic() - START)), c.interrupt)
    clock.daemon = True
    try:
        clock.start()
        if c.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok": raise Stop("the copy is not whole")
        return [c.execute("PRAGMA user_version").fetchone()[0]] + [c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES]
    finally:
        clock.cancel()
        c.close()


def main():
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    # Windows puts what the Python from its shop writes here somewhere else, and says nothing.
    if any("windowsapps" in str(p).lower() for p in (sys.executable, sys.base_prefix, os.path.realpath(sys.executable))): raise Stop("this Python cannot make files where they belong")
    if os.path.lexists(COPIES) and (COPIES.is_symlink() or COPIES.resolve() != COPIES.absolute()): raise Stop("the folder for copies is somewhere else")
    watch = Watch()
    watch.look(all=True)
    installed = program()
    size = watch.was[0]
    free = shutil.disk_usage(STORE.parent).free
    # Two copies while it is tried, and then all that the next version asks for, and still room to spare.
    needs = size * 2 + (size * 2 + size // 5 + 67_108_864) + SPARE
    say("store", f"{size / 1e9:.2f} GB")
    say("free", f"{free / 1e9:.2f} GB, asked for {needs / 1e9:.2f} GB")
    if free < needs: raise Stop("there is too little room")
    folder = COPIES / datetime.datetime.now().strftime("before-0.1.6-%Y%m%d-%H%M%S")
    COPIES.mkdir(exist_ok=True)
    folder.mkdir()
    trying = folder / "trying"
    try:
        close_to_others(folder)
        trying.mkdir()
        first, again = trying / "copy.db", trying / "mail.db"
        want = copy(STORE, first, watch)
        watch.look(all=True)
        say("copied", since())
        if sum_of(first, watch) != want: raise Stop("the copy is not the same as the store")
        say("the same as the store", since())
        n = numbers(first)
        say("whole", ", ".join(f"{t} {v}" for t, v in zip(("format", *TABLES), n)) + f", {since()}")
        # Going back: the copy is put in an empty folder as `mail.db`, and the installed program opens it there. It gets no passwords.
        if copy(first, again, watch) != want or sum_of(again, watch) != want: raise Stop("what was put back is not the same as the copy")
        say("put back in another folder, and the same", since())
        watch.look(all=True)
        r = subprocess.run([str(installed), "--store", str(again), "status"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if r.returncode != 0: raise Stop("the installed program cannot use what was put back")
        say("the installed program can use it", since())
        # The last word is that the copy and the store are still what they were.
        if sum_of(first, watch) != want: raise Stop("the copy has changed")
        watch.look(all=True)
        if not only_mine(first): raise Stop("others can read the copy")
        os.rename(first, folder / "mail.db")
    finally:
        # Only the folder that was made above, by its whole name.
        for _ in range(10):
            if not trying.exists(): break
            shutil.rmtree(trying, ignore_errors=True)
            if trying.exists(): time.sleep(1)
        say("the folder for trying is removed", "NO" if trying.exists() else "yes")
        if not (folder / "mail.db").exists():
            try: folder.rmdir()
            except OSError: say("an empty folder is left", "yes")
    if (folder / "mail.db").stat().st_size != size: raise Stop("the copy is not there")
    if trying.exists(): raise Stop("the copy is good, but the folder for trying is left")
    left, needs = shutil.disk_usage(STORE.parent).free, size * 2 + size // 5 + 67_108_864 + SPARE
    say("only this user can read it", "yes" if only_mine(folder / "mail.db") else "NO")
    say("free after", f"{left / 1e9:.2f} GB, asked for {needs / 1e9:.2f} GB")
    if left < needs: raise Stop("the copy is good, but there is too little room for the next version")
    say("all of it", f"GREEN, {since()}")
    return 0


try: code = main()
except Stop as e:
    say("STOP", e)
    code = 2
except Exception as e:  # never the text, because it can have a path in it
    say("error", type(e).__name__)
    code = 1
sys.stdout.flush()
sys.exit(code)
