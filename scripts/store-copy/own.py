
# The way back that the owner can take without anybody's help, for one change: from TO back to FROM, both with the same format of the store. It is
# started by a shortcut in the Start menu, asks once, and does nothing when the answer is not yes. The store is not moved, so mail, drafts and
# settings stay. What it does is `close`, `back` and `open` as above, in that order, without waiting until nobody uses the computer.
#
#     python -I -X utf8 FILE put                 puts this file and the shortcut in their places. Only after a change that went well
#     python -I -X utf8 FILE take                removes both again. Nothing else
#     pythonw -I -X utf8 FILE                    what the shortcut does
OWN = WORK / f"back to {FROM}.pyw"
LINK = pathlib.Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs" / f"Gå tilbage til Blood Mail {FROM}.lnk"
NAME = "Blood Mail"
ASK = f"Vil du gå tilbage til Blood Mail {FROM}?\n\nDine mails, kladder og indstillinger bliver, som de er. Blood Mail lukkes, og den gamle udgave åbnes. Det tager omkring et minut."
DONE = f"Du har nu Blood Mail {FROM} igen.\n\nDine mails, kladder og indstillinger er, som de var."
WAITS = "Der er en mail, som er ved at blive sendt. Intet er ændret.\n\nVent, til den er sendt, eller fortryd den, og prøv så igen."
NOT_ME = f"Blood Mail {TO} er ikke den udgave, der bruges nu. Intet er ændret."
NOT_NOW = "Det lykkedes ikke. Blood Mail er, som den var.\n\nSkriv til os, så hjælper vi."
LOOK = "Det lykkedes ikke helt. Dine mails er der stadig.\n\nLad Blood Mail være lukket, og skriv til os, så hjælper vi."


def box(text, ask=False):
    """The only thing that is seen. No is chosen beforehand, and closing it is a no."""
    f = U.MessageBoxW
    f.argtypes = (w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT)
    # Yes and no with a question mark and no as the default, or OK with a sign. In front of other windows.
    return f(None, text, NAME, (0x4 | 0x20 | 0x100 if ask else 0x40) | 0x10000 | 0x40000) == 6


def is_mine(j):
    """Whether the change was this one, and came to its end or was on its way back. The note can be of a later one, and that is not for this."""
    return j is not None and j["version"] == TO and j["old"] == FROM and j["format"] == j["before"]["format"] and (j["step"] == "done" or j["step"].startswith("back") and j["step"] not in AT_REST)


def on_the_way():
    """Mail that has not been sent yet, but may leave at any moment. What waits for a time that was chosen stays in the store, and the program from
    before sends it. What has been sent, and only has to be tidied up, has no draft any more. Both programs do that in the same way."""
    c = reading(STORE)
    try: return c.execute("SELECT count(*) FROM posts WHERE draft <> 0 AND NOT (stage = 'waiting' AND at > ? AND lost = 0 AND remote = '')", (time.time() + 600,)).fetchone()[0]
    finally: c.close()


def shut():
    """Asks the program to end, as its owner does, and waits. Nothing is forced."""
    if any(processes(PROGRAM)[:2]):
        write(LEFT, {"window": True, "daemon": False})
        in_session("close", CLOSING, idle=0)
        apps, mails, _ = processes(PROGRAM)
        if apps or mails: raise Stop("the program did not end in time. Nothing was forced")
        for _ in range(20):
            if not log(): break
            time.sleep(0.5)
    must_be_closed()


def go_back():
    """Gives what is said to the owner. Whatever happens, one of the two programs is whole and open, or it is said that it is not."""
    others_are_at_rest()
    j = read(NEWER)
    if not is_mine(j) or j["step"] == "done" and stands(j) != "new": return NOT_ME
    # The one from before has to be there, before anything is closed.
    if stands(j) != "old" and not has(names(j)[0], j["old files"]): return NOT_NOW
    said = NOT_NOW
    try:
        shut()
        if on_the_way(): said = WAITS
        else:
            go_backward(j)
            said = DONE
    except (Stop, OSError, ValueError, sqlite3.Error) as e: say("it went wrong", str(e) if isinstance(e, Stop) else type(e).__name__)
    j = read(NEWER)
    if j["step"] not in AT_REST: return LOOK
    write(LEFT, {"window": True, "daemon": False})
    try: open_newer()
    except (Stop, OSError, ValueError) as e:
        say("it did not open", str(e) if isinstance(e, Stop) else type(e).__name__)
        # It is shut, and which one it is has been settled. The Start menu opens it.
        if said is DONE: return DONE + "\n\nÅbn den fra Startmenuen."
        return LOOK
    return said


def put_link():
    j = read(NEWER)
    if not is_mine(j) or j["step"] != "done" or stands(j) != "new": raise Stop("the change that this goes back from is not in place")
    if not has(names(j)[0], j["old files"]): raise Stop("the old program is not whole")
    quiet = pathlib.Path(getattr(sys, "_base_executable", None) or sys.executable).with_name("pythonw.exe")
    if from_shop(quiet) or from_shop(sys.base_prefix) or not quiet.is_file(): raise Stop("this Python cannot be started by a shortcut")
    OWN.write_bytes(pathlib.Path(__file__).read_bytes())
    LINK.parent.mkdir(parents=True, exist_ok=True)
    # The words go in the environment, so that nothing of them is read as a command.
    env = {**os.environ, "L_LINK": str(LINK), "L_PROGRAM": str(quiet), "L_WORDS": f'-I -X utf8 "{OWN}"', "L_ICON": str(PROGRAM / "mail-app.exe")}
    make = "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:L_LINK); $s.TargetPath = $env:L_PROGRAM; $s.Arguments = $env:L_WORDS; $s.IconLocation = $env:L_ICON; $s.Save()"
    r = subprocess.run([str(pathlib.Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-Command", make], env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if r.returncode or not LINK.is_file():
        take_link()
        raise Stop("the shortcut could not be made. The file is removed again")
    say("the shortcut is there", "yes")
    return 0


def take_link():
    for p in (LINK, OWN): p.unlink(missing_ok=True)
    say("the shortcut is there", yes(LINK.exists()).replace("NO", "no"))
    return 0


def main_own():
    """What the shortcut does. Only fixed words are written in the log."""
    nowhere = sys.stdout = open(os.devnull, "w")  # A program without a console has none.
    if not box(ASK, True): return 0
    WORK.mkdir(exist_ok=True)
    with open(WORK / "own.log", "a", encoding="utf-8") as sys.stdout, open(WORK / "lock", "a+b") as f:
        say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: said = "Der arbejdes med Blood Mail lige nu. Intet er ændret.\n\nPrøv igen om lidt."
        else:
            try: said = go_back()
            except Stop as e:
                say("STOP", e)
                said = NOT_NOW
            except Exception as e:  # never the text, because it can have a path in it
                say("error", type(e).__name__)
                said = LOOK
        say("told", {DONE: "done", WAITS: "waits", NOT_ME: "not me", NOT_NOW: "not now", LOOK: "look"}.get(said, "other"))
        sys.stdout.flush()
    sys.stdout = nowhere
    box(said)
    if said.startswith(DONE): take_link()
    return 0


def main():
    if len(sys.argv) == 1: return main_own()
    if sys.argv[1:] not in (["put"], ["take"]): raise Stop("say put or take")
    WORK.mkdir(exist_ok=True)
    return put_link() if sys.argv[1] == "put" else take_link()

