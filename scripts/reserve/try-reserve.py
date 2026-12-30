# Tries the file to double-click on in Windows, in a real console, with the released 0.1.3, the very archive that is to be used and invented mail.
# For a machine that is thrown away. Every line that begins with RED is a mistake, and then it ends with 1.
#     python -I -X utf8 try-reserve.py FOLDER ARCHIVE first|waiting|in|back|wrong|large GIGABYTES
# The computer and its programs are made by try-swap.py: the part of it before its own trials is run here.
import ctypes, sys
from ctypes import wintypes as w

if sys.argv[1] == "--console":
    # In a process of its own, because it leaves its console for the other one.
    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32")
    k.CreateFileW.restype = k.GetConsoleWindow.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p)
    out = sys.stdout.buffer
    k.FreeConsole()
    if not k.AttachConsole(int(sys.argv[2])): sys.exit(3)
    what = sys.argv[3]
    if what == "end": u.EndTask(ctypes.c_void_p(k.GetConsoleWindow()), False, False)
    elif what == "read":
        class Info(ctypes.Structure): _fields_ = [("wide", w.SHORT), ("high", w.SHORT), ("x", w.SHORT), ("y", w.SHORT), ("rest", w.SHORT * 7)]
        k.GetConsoleScreenBufferInfo.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        k.ReadConsoleOutputCharacterW.argtypes = (ctypes.c_void_p, w.LPWSTR, w.DWORD, w.DWORD, ctypes.c_void_p)
        h, i, n = k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None), Info(), w.DWORD()
        k.GetConsoleScreenBufferInfo(h, ctypes.byref(i))
        for y in range(i.y + 1):
            room = ctypes.create_unicode_buffer(i.wide + 1)
            k.ReadConsoleOutputCharacterW(h, room, i.wide, y << 16, ctypes.byref(n))
            out.write((room.value.rstrip() + "\n").encode())
    else:
        class Key(ctypes.Structure): _fields_ = [("kind", w.WORD), ("down", w.BOOL), ("times", w.WORD), ("code", w.WORD), ("scan", w.WORD), ("letter", w.WCHAR), ("state", w.DWORD)]
        k.WriteConsoleInputW.argtypes = (ctypes.c_void_p, ctypes.c_void_p, w.DWORD, ctypes.c_void_p)
        h, n = k.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None), w.DWORD()
        code, letter = (13, "\r") if what == "enter" else (65, "a")
        for down in 1, 0: k.WriteConsoleInputW(h, ctypes.byref(Key(1, down, 1, code, 0, letter, 0)), 1, ctypes.byref(n))
    sys.exit(0)

import pathlib
HERE = pathlib.Path(__file__).resolve().parent
text = (HERE / "try-swap.py").read_text("utf-8")
exec(compile(text[:text.index("\ndef steps():")], "try-swap", "exec"))
PACK = pathlib.Path("Blood Mail 0.1.7")
FOLDER = TOP / "Æbler på bordet" / PACK
FILES = FOLDER / "Filer"
START = FOLDER / "Installer Blood Mail.cmd"


def pack(change=None):
    """The folder as the owner gets it. With `change` swap.py is another one, that waits or fails at a chosen place, and its sum is changed with it."""
    old = (FILES / "log.txt").read_bytes() if (FILES / "log.txt").exists() else b""
    mark = (FILES / "tilstand.json").read_bytes() if (FILES / "tilstand.json").exists() else None
    if FOLDER.exists(): shutil.rmtree(FOLDER)
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "lav.py"), str(FOLDER), "hjælpen"], check=True)
    for n in "swap.py", "copy.py", "skift.py": shutil.copyfile(HERE / n, FILES / n)
    shutil.copyfile(NEW, FILES / "mail-0.1.7-windows-x64.tar.gz")
    if old: (FILES / "log.txt").write_bytes(old)
    if mark: (FILES / "tilstand.json").write_bytes(mark)
    if change:
        a = (FILES / "swap.py").read_bytes()
        b = a
        for x, y in change:
            assert b.count(x) == 1, x
            b = b.replace(x, y)
        (FILES / "swap.py").write_bytes(b)
        s = (FILES / "skift.py").read_bytes()
        x, y = (hashlib.sha256(z).hexdigest().encode() for z in (a, b))
        assert s.count(x) == 1
        (FILES / "skift.py").write_bytes(s.replace(x, y))


def pids(word):
    """The numbers of the Python programs with this word on their command line."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='cmd.exe'\" | ForEach-Object { \"$($_.ProcessId)|$($_.Name)|$($_.CommandLine)\" }"], capture_output=True)
    return {int(l.split("|")[0]) for l in r.stdout.decode("utf-8", "replace").splitlines() if word in l and l.split("|")[0].strip().isdigit()}


def other(pid, what): return subprocess.run([sys.executable, "-I", "-X", "utf8", __file__, "--console", str(pid), what], capture_output=True)


def crosses():
    """The newer windows of Windows with a cross. The console that is in one does not have it. The one that this trial runs in is one too."""
    u, found = ctypes.WinDLL("user32"), set()
    def one(h, _):
        name = ctypes.create_unicode_buffer(99)
        u.GetClassNameW(w.HWND(h), name, 99)
        if name.value == "CASCADIA_HOSTING_WINDOW_CLASS" and u.IsWindowVisible(w.HWND(h)): found.add(h)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(one), 0)
    return found


class Window:
    """What the owner sees after he has double-clicked."""
    def __init__(self, home, how="start"):
        had, crossed, self.others = pids("skift.py"), crosses(), pids("Installer Blood Mail")
        if how == "start": subprocess.run(["cmd", "/c", "start", "", str(START)], env=home.env, check=True)
        else:
            # What Explorer does with a file that is double-clicked. It is here that Windows would ask about a file from the internet.
            was = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "APPDATA")}
            os.environ.update({k: home.env[k] for k in was})
            try: os.startfile(str(START))
            finally: os.environ.update({k: v for k, v in was.items() if v})
        self.pid, self.last = None, ""
        for _ in range(40):
            new = pids("skift.py") - had
            if new:
                self.pid = max(new)
                break
            time.sleep(0.25)
        self.crosses = crosses() - crossed
        ok("a window came", self.pid is not None)
        if self.pid is None: raise SystemExit("RED   no window, so there is nothing more to try")

    def screen(self):
        r = other(self.pid, "read")
        if r.returncode == 0: self.last = r.stdout.decode("utf-8", "replace").replace("\r", "")
        return self.last

    def until(self, words, most=900):
        end = time.monotonic() + most
        while words not in self.screen():
            if time.monotonic() > end or "Tryk en tast for at lukke" in self.last:
                ok(f"it says: {words}", False, self.last)
                return False
            time.sleep(0.5)
        ok(f"it says: {words}", True)
        return True

    def begin(self): return self.until("Tryk Enter for at begynde", 120) and other(self.pid, "enter").returncode == 0

    def ends(self, words, show=False):
        self.until("Tryk en tast for at lukke", 2400)
        ok(f"at the end: {words}", words in self.last, self.last)
        if show: print("\n".join("    | " + l for l in self.last.splitlines()), flush=True)
        ok("it is still there until a key is pressed", self.pid in pids("skift.py"))
        other(self.pid, "key")
        ok("and then it goes", self.gone())

    def gone(self):
        for _ in range(60):
            if self.pid not in pids("skift.py") and not pids("Installer Blood Mail") - self.others: return True
            time.sleep(0.25)
        return False

    def close(self):
        """The cross in the corner."""
        if len(self.crosses) == 1: ctypes.WinDLL("user32").PostMessageW(w.HWND(*self.crosses), 0x10, 0, 0)
        time.sleep(2)
        by = "the cross" if self.pid not in pids("skift.py") else "Windows, as a task that is ended"
        if by != "the cross": other(self.pid, "end")
        ok(f"the window, and all of it, was closed with {by} ({len(self.crosses)} new windows)", self.gone())
        for _ in range(40):
            if not mails(): break
            time.sleep(0.25)
        ok("nothing that it began goes on alone", not working() and not mails(), (working(), mails()))


def mails(): return subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq mail.exe"], capture_output=True, text=True).stdout.count('"mail.exe"')
def working(): return pids("-I -X utf8 - ")


def step(h):
    try: return json.loads((h.top / "blood-mail-swap" / "swap.json").read_text("utf-8"))["step"]
    except (OSError, ValueError): return ""


def there(h, what, messages=3, drafts=1):
    """0.1.7 is in place and open, and all is in the store. Then it is closed."""
    ok(f"{what}: {VERSION} is open", ours() > 0 and json.loads(h.mail("version", "--json", exe=h.program / "mail.exe").stdout)["version"] == VERSION)
    r = json.loads(h.mail("status", "--json", exe=h.program / "mail.exe").stdout)
    ok(f"{what}: all mail is there", sum(a["messages"] for a in r["status"]) == messages, r)
    ok(f"{what}: all drafts are there", len(json.loads(h.mail("drafts", "--json", exe=h.program / "mail.exe").stdout)["drafts"]) == drafts)
    ok(f"{what}: nothing is left half done", step(h) == "done" and not (FILES / "tilstand.json").exists() and not list(h.copies.glob("*/trying")) and not list(h.program.parent.glob("*new")) and not working())
    h.quit()
    ok(f"{what}: the store has the new format and is whole", h.number("PRAGMA user_version") == FORMAT and h.number("PRAGMA quick_check(1)") == "ok")


def old_there(h, what):
    ok(f"{what}: the old program is in its place and open", ours() > 0 and sum_of(h.old) == OLD_SUM and sum_of(h.program / "mail.exe") == OLD_SUM)
    ok(f"{what}: nothing is left half done", step(h) == "" and not list(h.copies.glob("*/trying")) and not list(h.program.parent.glob("*new")))
    h.quit()
    ok(f"{what}: the store is the old one and is whole", h.number("PRAGMA user_version") == 17 and h.number("PRAGMA quick_check(1)") == "ok" and h.number("SELECT count(*) FROM messages") == 3 and h.number("SELECT count(*) FROM drafts WHERE gone = 0") == 1)


def again(h):
    """The computer as it was before, for the next trial."""
    code, out = h.swap("back", json.loads((h.top / "blood-mail-swap" / "swap.json").read_text("utf-8"))["copy"], show=False)
    ok("ready for the next one", code == 0, out)
    for p in h.copies.iterdir(): shutil.rmtree(p)
    for p in h.store.parent.iterdir():
        if p.name.startswith(("mail.db.original", "mail.db.of-")): p.unlink()
    for p in h.program.parent.glob("*put aside*"): shutil.rmtree(p)


def first():
    pack()
    title("a store with nothing in it")
    h = Home("empty")
    with contextlib.closing(sqlite3.connect(h.store)) as db: db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for p in h.store.parent.glob("mail.db*"): shutil.rmtree(p) if p.is_dir() else p.unlink()
    h.mail("status")
    ok("it is empty", h.number("SELECT count(*) FROM accounts") == 0 and not h.wal())
    ok("the file has no mark from the internet", not any(os.path.exists(f"{p}:Zone.Identifier") for p in (START, FILES / "skift.py")))
    x = Window(h, "double-click")
    x.until("Du har Blood Mail 0.1.3")
    print("\n".join("    | " + l for l in x.last.splitlines()), flush=True)
    ok("the Danish letters are right", "Går noget galt, sætter jeg" in x.screen(), x.last)
    x.begin()
    x.ends("FÆRDIG!", True)
    there(h, "empty", 0, 0)
    title("it is in place already")
    x = Window(h)
    x.ends("nu er den åben", True)
    x = Window(h)
    x.ends("allerede på plads og åben", True)
    there(h, "already", 0, 0)

    title("the window is open, there is a draft, and it is started twice")
    h = Home("draft", SIZE)
    secrets = h.secrets()
    h.window()
    x = Window(h, "double-click")
    x.begin()
    x.until("Lukker Blood Mail")
    y = Window(h)
    y.ends("kører allerede", True)
    x.ends("FÆRDIG!", True)
    ok("it signs in with the password that is there", signs_in(90))
    there(h, "draft")
    ok("the passwords and their key are as they were", h.secrets() == secrets)
    ok("no mail was marked as read", h.number("SELECT count(*) FROM messages WHERE seen = 0") == 2)
    again(h)

    title("the window is closed before anything is begun")
    h.window()
    x = Window(h)
    x.until("Tryk Enter for at begynde")
    x.close()
    ok("Blood Mail is still open, and nothing was made", ours() > 0 and not list(h.copies.glob("*")) and step(h) == "")

    title("the window is closed in the middle of the copy")
    x = Window(h)
    x.begin()
    for _ in range(3000):
        if list(h.copies.glob("*/trying/copy.db")): break
        time.sleep(0.02)
    ok("it is in the middle", bool(list(h.copies.glob("*/trying"))) and not list(h.copies.glob("*/mail.db")))
    x.close()
    ok("the store is as it was", h.number("PRAGMA user_version") == 17 and h.number("PRAGMA quick_check(1)") == "ok" and ours() == 0)
    print(f"      left of the copy: {len(list(h.copies.glob('*/trying')))} folder", flush=True)
    x = Window(h)
    x.begin()
    x.ends("FÆRDIG!")
    there(h, "after the copy that was cut off")
    ok("only the whole copy is left", len(list(h.copies.iterdir())) == 1)
    again(h)

    title("all of it stands still for a while in the middle, as when the computer sleeps")
    h.window()
    x = Window(h)
    x.begin()
    for _ in range(3000):
        if list(h.copies.glob("*/trying/copy.db")): break
        time.sleep(0.02)
    n, k = ctypes.WinDLL("ntdll"), ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    held = [ctypes.c_void_p(k.OpenProcess(0x800, False, p)) for p in {x.pid, *working()}]
    for p in held: n.NtSuspendProcess(p)
    a = x.screen()
    time.sleep(30)
    ok(f"{len(held)} programs stood still", len(held) > 1 and x.screen() == a)
    for p in held: n.NtResumeProcess(p)
    x.ends("FÆRDIG!")
    there(h, "after it stood still")
    again(h)

    title("Blood Mail was not closed well, as when the computer is turned off")
    h.window()
    subprocess.run(["taskkill", "/F", "/IM", "mail-app.exe"], capture_output=True)
    time.sleep(2)
    print(f"      there is a log beside the store: {h.wal()}", flush=True)
    x = Window(h)
    x.begin()
    x.ends("FÆRDIG!")
    there(h, "after a bad end")

    title("there is no Python")
    env = {**h.env, "PATH": r"C:\Windows\System32;C:\Windows", "ProgramFiles": r"C:\nothing"}
    p = subprocess.Popen(["cmd", "/c", str(START)], env=env, creationflags=0x10)
    time.sleep(4)
    out = other(p.pid, "read").stdout.decode("utf-8", "replace")
    print("\n".join("    | " + l for l in out.splitlines()), flush=True)
    ok("it says so, with the right letters", "Der mangler et hjælpeprogram på denne pc" in out and "Tryk en tast" in out, out)
    other(p.pid, "key")
    try: p.wait(10)
    except subprocess.TimeoutExpired: p.kill()
    ok("and goes when a key is pressed", p.returncode == 1, p.returncode)


def waiting():
    pack()
    h = Home("waiting", SIZE, waits=True)
    title("a mail is to be sent at a chosen time")
    for opens in False, True:
        if opens: h.window()
        x = Window(h)
        x.begin()
        x.ends("planlagt til at blive sendt senere", opens)
        ok("nothing was closed or made", (ours() > 0) == opens and not h.copies.exists() and step(h) == "")
    h.quit()
    title("a mail cannot get away")
    with contextlib.closing(sqlite3.connect(h.store)) as db:
        db.execute("UPDATE posts SET at = 0, due = ?", (int(time.time()) + 3600,))
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    h.mail("status")
    x = Window(h)
    x.begin()
    x.ends("Åbn Blood Mail, vent til det er sendt", True)
    ok("nothing was opened or made", ours() == 0 and not h.copies.exists())
    h.window()
    x = Window(h)
    x.begin()
    x.ends("som ikke er sendt endnu", True)
    ok("nothing was closed or made", ours() > 0 and not h.copies.exists())


WAITS = b"    pass  # the trial ends it here\n"
def stops_at(name): return (WAITS, f"    if step == {name!r}: time.sleep(600)\n".encode())


def cut(change, most=300):
    """The window is closed at each step, and then the file is double-clicked again."""
    h = Home("cut", SIZE)
    names = re.findall(r'note\(j, "((?:in|back): [^"]+)"\)', (HERE / "swap.py").read_text("utf-8")) + ["done"]
    for name in [n for n in names if n.startswith("back") == (change != [])]:
        title(f"the window is closed at: {name}")
        h.window()
        pack([stops_at(name), *change])
        x = Window(h)
        x.begin()
        for _ in range(most * 10):
            if step(h) == name: break
            time.sleep(0.1)
        ok("it is there", step(h) == name, step(h))
        x.close()
        pack()
        x = Window(h)
        if name == "done": x.ends("nu er den åben")
        else:
            x.until("Sidst blev skiftet afbrudt", 60)
            x.begin()
            x.ends("FÆRDIG!", name == "in: the store is changed")
        there(h, name)
        again(h)


def ins(): cut([])
def backs(): cut([(b'        note(j, "in: the store is changed")\n', b'        note(j, "in: the store is changed")\n        raise Stop("for the trial")\n')])


def wrong():
    h = Home("wrong", SIZE)
    for what, change, words in (
        ("the new version cannot change the store", [(b"MEMORY = 1_500_000_000", b"MEMORY = 6_000_000")], "Den nye udgave kom ikke på plads."),
        ("it goes wrong after the change", [(b'        note(j, "in: the store is changed")\n', b'        note(j, "in: the store is changed")\n        raise Stop("for the trial")\n')], "Den nye udgave kom ikke på plads."),
        ("swap.py itself dies in the middle", [(WAITS, b"    if step == 'in: the store is changed': os._exit(9)\n")], "Den nye udgave kom ikke på plads."),
        ("the numbers are not the same", [(b'        show("in the store", now["counts"])\n    return 0\n', b'        now["counts"]["messages"] -= now["format"] == 19\n        show("in the store", now["counts"])\n    return 0\n')], "Tallene passede ikke, da jeg talte efter."),
    ):
        title(what)
        pack(change)
        h.window()
        x = Window(h)
        x.begin()
        x.ends(words, True)
        old_there(h, what)
        for p in h.copies.iterdir(): shutil.rmtree(p)
    title("the change was cut off early, and the old program has been used since")
    h.window()
    pack([stops_at("in: unpacked")])
    x = Window(h)
    x.begin()
    for _ in range(1200):
        if step(h) == "in: unpacked": break
        time.sleep(0.1)
    x.close()
    h.window()
    h.mail("write", "--account", "1", "--subject", "Secretlater", "--body", "x")
    pack()
    x = Window(h)
    x.begin()
    x.ends("FÆRDIG!")
    there(h, "used since", drafts=2)
    title("it was cut off with the new program in its place, and the owner opened that himself")
    h = Home("opened", SIZE)
    pack([stops_at("in: the new program is in its place")])
    x = Window(h)
    x.begin()
    for _ in range(1200):
        if step(h) == "in: the new program is in its place": break
        time.sleep(0.1)
    x.close()
    h.window()
    ok("the new program has changed the store by itself", h.number("PRAGMA user_version") == FORMAT and ours() > 0)
    pack()
    x = Window(h)
    x.begin()
    x.ends("FÆRDIG!", True)
    there(h, "opened")
    title("a file in the folder is not the right one")
    with open(FILES / "copy.py", "ab") as f: f.write(b"\n")
    x = Window(h)
    x.ends("ikke, som den skal være", True)


def large():
    pack()
    h = Home("large", SIZE, bulk=40_000)
    h.window()
    began = time.monotonic()
    x = Window(h)
    x.begin()
    x.until("Laver en ekstra kopi")
    time.sleep(20)
    x.close()
    print(f"      left by the copy that was cut off: {sum(p.stat().st_size for p in h.copies.rglob('*') if p.is_file()) / 1e9:.2f} GB", flush=True)
    began = time.monotonic()
    x = Window(h)
    x.begin()
    half = pathlib.Path(str(h.store) + ".next")
    while not (half.exists() and half.stat().st_size > SIZE // 2) and time.monotonic() - began < 1500: time.sleep(0.05)
    ok("it is in the middle of the change", half.exists())
    x.close()
    ok("the store can still be read, in the old format", h.number("PRAGMA user_version") == 17)
    began = time.monotonic()
    x = Window(h)
    x.begin()
    x.ends("FÆRDIG!", True)
    print(f"      all of it, with the tidying first, took {time.monotonic() - began:.0f} s", flush=True)
    there(h, "large", 40_003)


tail = text[text.index("TOP.mkdir(parents=True)"):text.index("try: {\"steps\"")]
exec(compile(tail, "try-swap", "exec"))
FOLDER.parent.mkdir()
try: {"first": first, "waiting": waiting, "in": ins, "back": backs, "wrong": wrong, "large": large}[WHAT]()
finally:
    notes = (FILES / "log.txt").read_text("utf-8") if (FILES / "log.txt").exists() else ""
    if red or WHAT == "large": print("LOG\n" + "\n".join("    " + l for l in notes.splitlines()[-400:]), flush=True)
left = subprocess.run(["schtasks", "/Query", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
ok("no hidden task is left", "blood-mail-swap" not in left)
hidden = [w for w in ("secret", "example.test", str(TOP).lower(), os.environ["USERNAME"].lower()) if w in notes.lower()]
ok("no mail, address, name or path is in the log", bool(notes) and not hidden, len(hidden))
print("ALL GREEN" if not red else f"RED: {red}")
sys.exit(1 if red else 0)
