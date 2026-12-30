# Reads how an installed Blood Mail is doing on Windows, before and after a new version. It only reads.
#
#     python -I -X utf8 - before < read.py
#     python -I -X utf8 - after < read.py
#
# Only numbers, times, versions and fixed words are written: no mail, subjects, addresses, names or paths. The store is opened only when the
# program is closed and its log is gone, and then without a lock and without being able to write. While the program runs, nothing is counted.
import datetime, os, pathlib, re, shutil, sqlite3, subprocess, sys, threading

HOME = pathlib.Path(os.environ["LOCALAPPDATA"])
STORE = HOME / "mail" / "mail.db"
KEPT = HOME / "mail" / "mail.db.kept"
PROGRAM = HOME / "Programs" / "Blood Mail"
COPIES = HOME / "blood-mail-backup"
TABLES = ("accounts", "folders", "messages", "drafts", "posts")
VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")
LIMIT = 15  # seconds to count in. Nobody else can give the file another name meanwhile, and an update has to


def say(name, answer): print(f"{name}: {answer}", flush=True)
def gb(n): return f"{n / 1e9:.2f} GB"
def when(s): return datetime.datetime.fromtimestamp(s.st_mtime).strftime("%d/%m %H:%M")


def stat(path):
    try: return path.stat()
    except OSError: return None


def count(name):
    call = [str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tasklist.exe"), "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {name}"]
    try: r = subprocess.run(call, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.SubprocessError): return None
    return r.stdout.lower().count(f'"{name}"'.encode()) if r.returncode == 0 else None


def running(name):
    """How many there are. None when the list cannot even find this program itself."""
    return count(name) if count(os.path.basename(sys.executable).lower()) else None


def is_closed(): return running("mail.exe") == 0 and running("mail-app.exe") == 0 and not any((STORE.parent / ("mail.db" + e)).exists() for e in ("-wal", "-journal"))


def numbers(name, path):
    try:
        c = sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
        clock = threading.Timer(LIMIT, c.interrupt)
        clock.daemon = True
        try:
            clock.start()
            out = {"format": c.execute("PRAGMA user_version").fetchone()[0]}
            for t in TABLES: out[t] = c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            out["read-only accounts"] = c.execute("SELECT count(*) FROM servers WHERE read_only <> 0").fetchone()[0]
        finally:
            clock.cancel()
            c.close()
    except sqlite3.Error as e:
        say(name, f"not counted ({type(e).__name__})")
        return None
    say(name, ", ".join(f"{k} {v}" for k, v in out.items()))
    return out


def main(what):
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    f = stat(STORE)
    if not f:
        say("store", "not where it is expected")
        return 2
    log = stat(STORE.parent / "mail.db-wal")
    size = f.st_size + (log.st_size if log else 0)
    free = shutil.disk_usage(STORE.parent).free
    needs = size * 2 + size // 5 + 67_108_864
    say("store", f"{gb(f.st_size)} and a log of {gb(log.st_size if log else 0)}, changed {when(f)}")
    say("free", gb(free))
    say("asked for by the next version", f"{gb(needs)}, enough: {'yes' if free >= needs else 'NO'}")
    say("at least 17 GB free", "yes" if free >= 17e9 else "NO")
    try: lines = (PROGRAM / "versions" / "state").read_text("utf-8").split("\n")
    except (OSError, UnicodeError): lines = []
    known = lines[:1] == ["mail versions 1"] and lines[-2:] == ["end", ""]
    begun = not known or any(l.split(" ")[0] in ("trial", "copy", "restore") for l in lines)

    def versions(word): return [m.group() for l in lines if l.startswith(word + " ") and (m := VERSION.search(l))]

    say("version in use", (versions("now") or ["not known"])[0])
    say("version before it", (versions("before") or ["none" if known else "not known"])[0])
    say("an update has begun and not ended", "not known" if not known else "yes" if begun else "no")
    say("versions that are not used again", ", ".join(versions("bad")) or ("none" if known else "not known"))
    for n in ("mail.exe", "mail-app.exe"):
        a = running(n)
        say(f"{n} running", "not known" if a is None else a)
    kinds = {"mail.db.kept": "copy from before (kept)", "mail.db.before": "copy while on trial (before)", "mail.db.next": "half a copy (next)"}
    for file in sorted(STORE.parent.iterdir()):
        kind = "second copy (original)" if re.fullmatch(r"mail\.db\.original-[0-9a-f]{16}", file.name) else "store that was put aside" if re.fullmatch(r"mail\.db\.(replaced-\d+|damaged)", file.name) else kinds.get(file.name)
        if kind and (k := stat(file)): say(kind, f"{gb(k.st_size)}, {when(k)}")
    copies = [k for p in (sorted(COPIES.rglob("*.db")) if COPIES.is_dir() else []) if (k := stat(p))]
    say("copies in a folder of their own", len(copies))
    for k in copies: say("  copy", f"{gb(k.st_size)}, {when(k)}")
    before = None
    if what == "after":
        if begun or not stat(KEPT): say("the copy from before", "not counted: an update has not ended, or there is none")
        else: before = numbers("the copy from before", KEPT)
    if begun or not is_closed():
        say("the store now", "not counted: the program runs, an update has not ended, or the log is there")
        return 0
    f = stat(STORE)
    now = numbers("the store now", STORE)
    g = stat(STORE)
    if not is_closed() or not g or (f.st_size, f.st_mtime_ns) != (g.st_size, g.st_mtime_ns): say("warning", "the store came in use meanwhile. The numbers do not count")
    elif before and now:
        for k in (*TABLES, "read-only accounts"): say(f"  {k}", "the same number" if before[k] == now[k] else f"{before[k]} before, {now[k]} now")
    return 0


if sys.argv[1:] not in (["before"], ["after"]): sys.exit("before or after?")
try: code = main(sys.argv[1])
except Exception as e:  # never the text, because it can have a path in it
    say("error", type(e).__name__)
    code = 1
say("done", datetime.datetime.now().strftime("%H:%M:%S"))
sys.exit(code)
