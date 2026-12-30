# Puts a new Blood Mail in the place of an older one, for the owner who sits at the computer and has double-clicked on a file.
#
# The work is done by swap.py and copy.py beside this file. They are not changed: their sums are checked, and what runs is their own text, with two
# things put in in memory and nowhere else. See CLOSE and LEAVE. This file asks them in the right order, reads their answers and says it in plain words.
# Nothing of the program is ever ended by force. What they answer goes to log.txt: numbers, times and fixed words.
import ctypes, datetime, hashlib, json, os, pathlib, re, shutil, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
NEW = "0.1.7"
ARCHIVE = "mail-0.1.7-windows-x64.tar.gz"
SUMS = {
    "swap.py": "0b639c76ecd7a1782236e4aed2ca7e8c19627e48ebb48c3f7dd2977e025bb123",
    "copy.py": "8374d31effb770afaaea81fca1089c400d2204512f5c97d9bc5930cc3b94ef86",
    ARCHIVE: "c95868d6c858806769526c5d59c03d3bbafc4f580f3c9a8fb4d3348b646432fb",
}
HOME = pathlib.Path(os.environ.get("LOCALAPPDATA", ""))
STORE = HOME / "mail" / "mail.db"
COPIES = HOME / "blood-mail-backup"
NOTE = HOME / "blood-mail-swap" / "swap.json"
LEFT = HOME / "blood-mail-swap" / "left.json"
MARK = HERE / "tilstand.json"  # the copies that were there before ours was begun
LOG = HERE / "log.txt"
COPY = re.compile(r"before-0\.1\.6-\d{8}-\d{6}")
SPARE = 20 << 30

# The owner is here and has just pressed a key in this window, so the computer need not have been unused for 15 minutes.
CLOSE = [(b"IDLE = 15 * 60", b"IDLE = 0")]
# When it was cut off before the new program was in place, and the old one has been used since, `back` rightly refuses. Then nothing has to go back:
# `let_be` is what swap.py itself does when it stops as early as that.
LEAVE = [(b"\ndef main():\n", b'''
def leave():
    j = read(NOTE)
    if j is None or j["step"] not in ("in: begun", "in: unpacked", "in: the old program is put aside"): raise Stop("this cannot be left as it is")
    must_be_closed(also_log=False)
    if names(j)[0].exists() and PROGRAM.exists() or format_of(STORE) != j["before"]["format"]: raise Stop("the new program was there already")
    let_be(j)
    say("left as it is", f"yes, with {used_program()[0]}")
    return 0


def main():
'''), (b'"count": (0, 0, count),', b'"count": (0, 0, count), "leave": (0, 0, leave),')]

files, console = {}, None
stage = "nothing"  # nothing, closed, changing, open


class End(Exception):
    """It is over, and this is what the owner reads."""


# ---- the window

def say(text=""): print("\n".join("  " + l if l else "" for l in text.split("\n")), flush=True)


def log(text):
    try:
        with open(LOG, "a", encoding="utf-8") as f: f.write("".join(f"{datetime.datetime.now():%d/%m %H:%M:%S} {l}\n" for l in text.splitlines()))
    except OSError: pass


def who():
    try: return (HERE / "hvem.txt").read_text("utf-8").strip() or "hjælpen"
    except (OSError, UnicodeError): return "hjælpen"


def key(only=None):
    import msvcrt
    while msvcrt.kbhit(): msvcrt.getwch()
    while (k := msvcrt.getwch()) != only and only: pass


def clock(s): return f"{int(s) // 60} min {int(s) % 60:02} sek" if s >= 60 else f"{int(s)} sek"


def while_it(text, work, good=lambda r: True):
    """Does the work, and shows that time goes. It says OK only when it went as it should."""
    answer, began = [], time.monotonic()
    def one():
        try: answer.append((True, work()))
        except BaseException as e: answer.append((False, e))
    t = threading.Thread(target=one, daemon=True)
    t.start()
    while t.is_alive():
        print(f"\r  ... {text} ({clock(time.monotonic() - began)})   ", end="", flush=True)
        t.join(1)
    well, what = answer[0]
    print(f"\r  {'OK ' if well and good(what) else '-  '} {text} ({clock(time.monotonic() - began)})   ", flush=True)
    if not well: raise what
    return what


def prepare():
    """One at a time, no sleep by itself meanwhile, and a click in the window does not stop it. All of it is gone with this process."""
    global console
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    mutex = k.CreateMutexW(None, False, "Local\\blood-mail-installer")
    if not mutex or ctypes.get_last_error() == 183: raise End("Installationen kører allerede i et andet vindue.\n\nLad det vindue blive færdigt. Dette kan du roligt lukke.")
    k.SetThreadExecutionState(0x80000001)
    k.GetStdHandle.restype = ctypes.c_void_p
    k.GetConsoleMode.argtypes, k.SetConsoleMode.argtypes = (ctypes.c_void_p, ctypes.c_void_p), (ctypes.c_void_p, ctypes.c_uint)
    h, mode = k.GetStdHandle(-10), ctypes.c_uint()
    # Without marking with the mouse, which holds all that is written, and without Ctrl+C.
    if k.GetConsoleMode(h, ctypes.byref(mode)): k.SetConsoleMode(h, mode.value & ~0x41 | 0x80)
    console = mutex


# ---- swap.py and copy.py

class Limits(ctypes.Structure):
    _fields_ = [("times", ctypes.c_int64 * 2), ("flags", ctypes.c_uint), ("sizes", ctypes.c_size_t * 2), ("active", ctypes.c_uint), ("affinity", ctypes.c_size_t), ("classes", ctypes.c_uint * 2), ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


def ends_with_us(p):
    """What we start ends when this window is closed. Otherwise it would go on alone, and nobody would open the program again."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.SetInformationJobObject.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint)
    k.AssignProcessToJobObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    k.CloseHandle.argtypes = (ctypes.c_void_p,)
    job, limits = k.CreateJobObjectW(None, None), Limits(flags=0x2000)
    if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)) or not k.AssignProcessToJobObject(job, int(p._handle)): raise OSError("no job")
    return lambda: k.CloseHandle(job)


def run(name, *words, change=()):
    """Runs the text of one of them as it was tried: from stdin, alone. It reads all of it first, so it does nothing before it is tied to us."""
    text = files[name]
    for a, b in change:
        if text.count(a) != 1: raise OSError("the text is another one")
        text = text.replace(a, b)
    log(f"> {name} {words[0]}{' (asked by the owner)' if change else ''}")
    p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000)
    try: free = ends_with_us(p)
    except BaseException:
        p.kill()  # it has not been told anything yet
        raise
    try: out = p.communicate(text)[0].decode("utf-8", "replace").replace("\r", "")
    finally: free()
    log(out + f"= {p.returncode}")
    return p.returncode, out


def swap(*words, change=()): return run("swap.py", *words, change=change)


def line(name, out):
    found = re.findall(rf"^{re.escape(name)}: (.*)$", out, re.M)
    return found[-1] if found else ""


def number(name, counts):
    m = re.search(rf"(?:^|, ){re.escape(name)} (\d+)(?:,|$)", counts)
    return int(m[1]) if m else None


def note():
    try: return json.loads(NOTE.read_text("utf-8"))
    except FileNotFoundError: return None


def at_least(version): return bool(re.fullmatch(r"\d+\.\d+\.\d+", version)) and [*map(int, version.split("."))] >= [*map(int, NEW.split("."))]
def runs(out): return line("the window runs", out) == "yes"


def write(path, what):
    half = path.with_suffix(".half")
    with open(half, "w", encoding="utf-8") as f:
        json.dump(what, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(half, path)


# ---- the steps

UNTOUCHED = "Intet er ændret, og Blood Mail virker, som den plejer."
AGAIN = "Du kan dobbeltklikke på filen igen, når det passer dig."
SAFE = "Din post er ikke slettet, og der ligger en hel kopi af den på pc'en.\n\nDu skal ikke gøre mere nu. Skriv til {who}: \"Installationen stoppede\"."


def read_files():
    for name, want in SUMS.items():
        try: files[name] = (HERE / name).read_bytes()
        except OSError: files[name] = b""
        if hashlib.sha256(files[name]).hexdigest() != want: raise End(f"En af filerne i mappen er ikke, som den skal være, så jeg går ikke i gang.\n{UNTOUCHED}\n\nSkriv til {{who}}: \"Filen er forkert\".")


def copies(): return sorted(p.parent.name for p in COPIES.glob("before-*/mail.db"))


def tidy():
    """A copy of ours that was cut off leaves a half one of many GB. Only what came after ours was begun, and only what copy.py calls `trying`."""
    if not MARK.exists(): return
    had = json.loads(MARK.read_text("utf-8"))["folders"]
    for folder in COPIES.iterdir() if COPIES.is_dir() else []:
        if folder.name in had or not COPY.fullmatch(folder.name) or folder.is_symlink() or not folder.is_dir(): continue
        if (folder / "trying").is_dir(): shutil.rmtree(folder / "trying", ignore_errors=True)
        if not any(folder.iterdir()): folder.rmdir()
        log("what was left of a copy is removed")
    MARK.unlink()


def opened():
    """Opens the window, also when it was closed before, because the owner sits here and waits for it."""
    global stage
    for n in range(3):
        if n: time.sleep(10)
        LEFT.parent.mkdir(exist_ok=True)
        write(LEFT, {"window": True, "daemon": False})
        code, out = swap("open")
        if code == 0:
            stage = "open"
            return True
    return False


def no_change(why, then=AGAIN):
    """Nothing was put in place. The program is opened again."""
    if not while_it("Åbner Blood Mail igen", opened, bool): raise End(f"{why}\nIntet er ændret, og din post er, som den var.\n\nBlood Mail kom ikke frem igen af sig selv. Åbn den, som du plejer.\nKommer den ikke frem, så skriv til {{who}}.")
    raise End(f"{why}\nIntet er ændret, og Blood Mail er åben igen.\n\n{then}")


def back():
    """The old program and the store as it was. Never with `anyway`. "" when it is so, or why not."""
    why = ""
    for n in range(12):
        if n: time.sleep(5)
        j = note()
        if j is None: return ""
        code, out = swap("back", j["copy"])
        if code == 0 or "STOP: nothing was put in place by this" in out: return ""
        why = line("STOP", out)
        if "the program runs" in why: swap("close", change=CLOSE)
        elif "Say `anyway`" in why or "has a log" in why:
            return "" if swap("leave", change=LEAVE)[0] == 0 else "used" if "Say `anyway`" in why else "log"
        elif "the copy is not what it was" in why or "no such copy" in why: return "copy"
    return "runs" if "the program runs" in why else "other"


def old_one(why):
    r = while_it("Sætter den gamle udgave tilbage", back, lambda r: r == "")
    if r: raise End(f"{why}\nDen gamle udgave kom heller ikke helt på plads.\n\n{SAFE}")
    if not while_it("Åbner Blood Mail igen", opened, bool): raise End(f"{why}\nDen gamle udgave er på plads igen med al din post.\n\nBlood Mail kom ikke frem af sig selv. Åbn den, som du plejer.\nKommer den ikke frem, så skriv til {{who}}.")
    raise End(f"{why}\nDen gamle udgave er på plads igen med al din post, og den er åben.\n\nDu kan bruge Blood Mail, som du plejer.\nSkriv til {{who}}: \"Den nye udgave kom ikke på plads\".")


def finish_last_time():
    """The change was cut off the last time: the window was closed, or the computer was turned off."""
    if swap("see")[1].find("the window runs: yes") >= 0: swap("close", change=CLOSE)
    r = back()
    if r == "used": raise End("Sidst blev skiftet afbrudt, og du har brugt Blood Mail siden.\nJeg ændrer ikke noget, for så kunne noget af det nye gå tabt.\n\nÅbn Blood Mail, og brug den, som du plejer.\nSkriv til {who}: \"Skiftet er halvt\".")
    if r == "log": raise End("Blood Mail blev ikke lukket ordentligt sidst.\n\nÅbn Blood Mail, som du plejer, vent et øjeblik, og luk den igen.\nDobbeltklik så på denne fil igen. Kan den ikke åbne, så skriv til {who}.")
    if r == "runs": raise End("Blood Mail er åben og ville ikke lukke.\n\nLuk den selv, og dobbeltklik så på denne fil igen.\nHjælper det ikke, så skriv til {who}.")
    if r: raise End(f"Sidst blev skiftet afbrudt, og jeg kunne ikke rydde op efter det.\n\n{SAFE}")


def look():
    """What `see` answers. A store that was not closed well is opened once, and then the program puts it right itself."""
    global stage
    code, out = swap("see")
    if "the store has a log beside it" in out and opened():
        stage = "nothing"
        code, out = swap("see")
    if re.search("and [1-9][0-9]* with the same name", line("other programs of ours that run", out)): raise End(f"Blood Mail kører også fra et andet sted på pc'en.\n{UNTOUCHED}\n\nLuk den, og dobbeltklik på filen igen. Hjælper det ikke, så skriv til {{who}}.")
    return code, out


def unsure(out):
    if "the program does not answer" in out: raise End(f"Blood Mail svarer ikke lige nu.\n{UNTOUCHED}\n\nVent et par minutter, og dobbeltklik på filen igen.\nSker det igen, så skriv til {{who}}.")
    raise End("Der er noget ved Blood Mail på denne pc, som jeg ikke kunne se sikkert.\nIntet er ændret.\n\nSkriv til {who}: \"Kunne ikke se Blood Mail\".")


def nothing_waits():
    """Until nothing is on its way to the server. What `see` found, when that is so."""
    end = time.monotonic() + 120
    while True:
        code, out = look()
        if code: unsure(out)
        now = line("in the store", out)
        if at_least(line("version", out)): return out
        if number("at a chosen time", now) or number("of them at a chosen time", now): raise End(f"Du har en mail, der er planlagt til at blive sendt senere.\nJeg skifter ikke udgave, mens den venter.\n{UNTOUCHED}\n\nDobbeltklik på filen igen, når mailen er sendt.")
        if runs(out) or number("on the way", now) is not None:
            if number("on the way", now) == 0: return out
        elif number("to send", now) == 0 and number("changes the server has not got", now) == 0: return out
        else: raise End(f"Der ligger noget i Blood Mail, som ikke er sendt endnu.\n{UNTOUCHED}\n\nÅbn Blood Mail, vent til det er sendt, og dobbeltklik på filen igen.")
        if time.monotonic() > end: raise End(f"Der ligger noget i Blood Mail, som ikke er sendt endnu.\n{UNTOUCHED}\n\nSe i Blood Mail, om en mail sidder fast. Dobbeltklik på filen igen, når\nden er sendt.")
        time.sleep(10)


def room():
    free, size = shutil.disk_usage(STORE.parent).free, sum(p.stat().st_size for p in (STORE, STORE.with_name("mail.db-wal")) if p.exists())
    needs = size * 9 // 2 + SPARE
    log(f"free {free / 1e9:.1f} GB, asked for {needs / 1e9:.1f} GB, the store is {size / 1e9:.2f} GB")
    if free < needs: raise End(f"Der er for lidt plads på pc'en. Der mangler cirka {(needs - free) // 1_000_000_000 + 1} GB.\n{UNTOUCHED}\n\nGør plads, og dobbeltklik på filen igen.")


def closed():
    global stage
    time.sleep(3)  # a letter is saved 0.9 seconds after it was written
    stage = "closed"
    return swap("close", change=CLOSE)


def copied():
    """The name of the copy that was made, or "" and why not."""
    had = copies()
    write(MARK, {"folders": sorted(p.name for p in COPIES.iterdir()) if COPIES.is_dir() else []})
    code, out = run("copy.py", "40")
    new = [n for n in copies() if n not in had]
    if code == 0 and len(new) == 1 and COPY.fullmatch(new[0]):
        MARK.unlink()
        return new[0], ""
    tidy()
    return "", out


def same(before, after): return bool(before) and before == after


def fits(before, now):
    """New mail can have come since, and a mail can have been removed somewhere else."""
    a, b = (number("messages", x) for x in (before, now))
    c, d = (number("drafts", x) for x in (before, now))
    return None not in (a, b, c, d) and number("accounts", before) == number("accounts", now) and b >= a - max(50, a // 100) and d >= c


def change():
    global stage
    see = while_it("Ser efter, om der er noget på vej ud", nothing_waits)
    if at_least(line("version", see)): return already(see)
    room()

    say("\nLuk ikke dette vindue, og lad Blood Mail være, til jeg er færdig.\n")
    code, out = while_it("Lukker Blood Mail", closed, lambda r: r[0] == 0)
    before = line("in the store after", out) or line("in the store", out)
    if code or not before or "all are there: NO" in out:
        if "waits to be sent" in out: no_change("Der kom noget i udbakken, lige da jeg skulle til at lukke Blood Mail.")
        no_change("Blood Mail ville ikke lukke på den normale måde.", "Luk Blood Mail selv, og dobbeltklik så på filen igen.")

    copy, why = while_it("Laver en ekstra kopi af al din post, cirka 5 minutter", copied, lambda r: bool(r[0]))
    if not copy:
        if "too little room" in why: no_change("Der er for lidt plads på pc'en til en kopi af din post.")
        if re.search("the program runs|store is in use|store has changed", why): no_change("Blood Mail blev åbnet, mens jeg lavede kopien.")
        no_change("Kopien af din post blev ikke færdig.")

    stage = "changing"
    code, out = while_it("Sætter den nye udgave ind, cirka 3 minutter", lambda: swap("in", str(HERE / ARCHIVE), SUMS[ARCHIVE], NEW, copy), lambda r: r[0] == 0)
    if code or not line("in place", out).startswith(NEW): old_one("Den nye udgave kom ikke på plads.")
    code, out = while_it("Tæller din post efter", lambda: swap("count"), lambda r: r[0] == 0 and same(before, line("in the store", r[1])))
    if not same(before, line("in the store", out)): old_one("Tallene passede ikke, da jeg talte efter.")

    if not while_it("Åbner Blood Mail", opened, bool):
        swap("close", change=CLOSE)
        old_one("Den nye udgave ville ikke åbne.")
    for n in range(6):
        if n: time.sleep(5)
        code, out = swap("count")
        now = line("in the store, as the program says", out)
        if code == 0 and fits(before, now) and number("on the way", now) == 0: break
    if code or not fits(before, now):
        stage = "changing"
        swap("close", change=CLOSE)
        old_one("Tallene passede ikke, da Blood Mail var åbnet.")
    stage = "open"
    dots = lambda n: f"{n:,}".replace(",", ".")
    row = lambda what, a, b: f"{what:<12}{dots(a):>10}{dots(b):>10}\n"
    raise End(f"FÆRDIG! Blood Mail {NEW} er på plads og åben.\n\n" + f"{'':<12}{'Før':>10}{'Nu':>10}\n" + "".join(row(d, number(e, before), number(e, now)) for d, e in (("Konti", "accounts"), ("Mails", "messages"), ("Kladder", "drafts")))
              + row("I udbakken", number("to send", before), number("on the way", now) + number("at a chosen time", now)) + "\nAlt er med. Er der flere mails nu, er det ny post.\nDu skal ikke gøre mere, og du kan bruge Blood Mail, som du plejer.")


def already(see):
    v = line("version", see)
    if runs(see): raise End(f"Blood Mail {v} er allerede på plads og åben.\n\nDu skal ikke gøre mere.")
    if while_it("Åbner Blood Mail", opened, bool): raise End(f"Blood Mail {v} er allerede på plads, og nu er den åben.\n\nDu skal ikke gøre mere.")
    raise End(f"Blood Mail {v} er allerede på plads, men vinduet kom ikke frem.\n\nÅbn Blood Mail, som du plejer. Kommer den ikke frem, så skriv til {{who}}.")


def main():
    say(f"\nBlood Mail {NEW}\n")
    prepare()
    read_files()
    log(f"---- Python {sys.version.split()[0]}")
    j = note()
    half = j is not None and j["step"] != "done"
    if half: say("Sidst blev skiftet afbrudt. Jeg rydder op efter det og begynder forfra.\nDin post er ikke slettet.\n")
    else:
        code, see = while_it("Ser, hvilken udgave du har", look)
        if code: unsure(see)
        v = line("version", see)
        if at_least(v): already(see)
        say(f"\nDu har Blood Mail {v}. Jeg skifter den ud med {NEW} sådan her:\n")
    say("  1. Blood Mail lukker.\n  2. Jeg laver en ekstra kopi af al din post.\n  3. Den nye udgave bliver sat ind.\n  4. Blood Mail åbner igen, og jeg tæller efter, at alt er med.\n")
    say("Det tager cirka 10 minutter. Går noget galt, sætter jeg den gamle tilbage.\n")
    say("Er du ved at skrive en mail, så se først i Blood Mail, at der står \"Saved\".\nStår der \"Not saved\", så luk dette vindue, og skriv til {who}.\n".replace("{who}", who()))
    say("Tryk Enter for at begynde. Vil du vente, så luk bare vinduet.\n")
    key("\r")
    if half: while_it("Rydder op efter sidste gang", finish_last_time)
    tidy()
    change()


def guarded():
    """What the owner reads at the end, also after something that nobody thought of."""
    try: main()
    except End as e: return str(e)
    except Exception as e:
        at = e.__traceback__
        while at.tb_next: at = at.tb_next
        log(f"unexpected: {type(e).__name__} in line {at.tb_lineno}, {stage}")
    try:
        if stage == "nothing": raise End(f"Der skete noget uventet, så jeg stoppede.\n{SAFE}" if note() else "Der skete noget uventet, så jeg gik ikke i gang. Intet er ændret.\n\nSkriv til {who}: \"Installationen stoppede\".")
        if stage == "closed": no_change("Der skete noget uventet, så jeg stoppede.")
        if stage == "changing": old_one("Der skete noget uventet, så jeg stoppede.")
        raise End("Blood Mail er åben, men jeg kunne ikke tælle efter.\nDu kan bruge den, som du plejer.\n\nSkriv til {who}: \"Der blev ikke talt efter\".")
    except End as e: return str(e)
    except Exception as e:
        log(f"unexpected again: {type(e).__name__}")
        return f"Der skete noget uventet, så jeg stoppede.\n{SAFE}"


if __name__ == "__main__":
    text = guarded().replace("{who}", who())
    log("said: " + text.split("\n")[0])
    say("\n" + "-" * 74 + "\n" + text + "\n" + "-" * 74 + "\n\nTryk en tast for at lukke dette vindue.")
    key()
