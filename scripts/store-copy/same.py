# Puts another version in place on Windows when the store has the same format in both, and takes it back. Only the folder of the program is
# changed, and never the store. This is not a program: join.py puts it after the functions of swap.py, which it uses as they are.
#
#     python -I -X utf8 - see|count|close < JOINED               as swap.py does it
#     python -I -X utf8 - in FILE SHA256 VERSION INSTALLED COPY < JOINED
#     python -I -X utf8 - go-on < JOINED                         ends an `in` or a `back` that was cut off, the way it was going
#     python -I -X utf8 - back < JOINED                          the program from before, also when the new one has been used, or after a cut
#     python -I -X utf8 - undo < JOINED                          the same for a script: it does nothing when the store was used since the copy
#     python -I -X utf8 - open < JOINED                          opens the window again, when `close` closed it
#     python -I -X utf8 - folder|sum|clear|copies|room < JOINED  a folder for FILE, its sum, its end; the names of the copies; how much room there is
#
# What is to be done is noted before it is done, in a file of its own. After a cut nothing is taken from the note but the names and the sums: what
# stands in which folder is looked at. The note, the program and the copies that swap.py made are left as they are, so its way back is too.
SAME = WORK / "same-format.json"
CAME = pathlib.Path.home() / "blood-mail-new"
FILE = CAME / "mail.tar.gz"
AT_REST = ("done", "back: done")
LEAST = 5_000_000_000  # bytes that stay free. Only a program is written


def mark(j, step):
    pass  # the trial ends it before this is noted
    j["step"] = step
    write(SAME, j)
    pass  # the trial ends it after this is noted


def sums(folder, inside=False):
    """The sum of each file of a program, or of what it keeps itself of newer versions."""
    all = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    return {n: sum_of(p) for n, p in sorted(all.items()) if n.startswith("versions/") == inside}


def has(folder, files):
    """Whether every file of a version is there, as it was."""
    try: return bool(files) and all((folder / n).is_file() and sum_of(folder / n) == s for n, s in files.items())
    except OSError: raise Stop("a file of the program cannot be read now. Nothing was moved") from None


def says(path):
    """Only the version that a program says it is, also one that is too old to say a format. None when it cannot be started."""
    try: r = subprocess.run([str(path), "version"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError): return None
    m = VERSION.search(r.stdout.decode("utf-8", "replace"))
    return m.group() if m and r.returncode == 0 else None


def in_place(j):
    """Which of the two stands where the program belongs: `old`, `new`, `damaged` when it is the new one or cannot say, or None."""
    if not os.path.lexists(PROGRAM): return None
    if has(PROGRAM, j["old files"]): return "old"
    if has(PROGRAM, j["new files"]):
        if used_program()[0] != j["version"]: raise Stop("the program has taken another version by itself since. Nothing was moved")
        return "new"
    if says(PROGRAM / "mail.exe") not in (None, j["version"]): raise Stop("another program is in place than the two. Nothing was moved")
    return "damaged"


def store_format():
    """The format of the store, also when the program did not end well and the newest of it is in the log."""
    journal = pathlib.Path(str(STORE) + "-journal")
    if not STORE.is_file(): raise Stop("the store is not there. Nothing was moved")
    if journal.exists() and journal.stat().st_size: raise Stop("the store was left in the middle of a change. Open and close the program once. Nothing was moved")
    seen, path = {format_of(STORE)}, pathlib.Path(str(STORE) + "-wal")
    if path.exists() and path.stat().st_size > 32:
        with open(path, "rb") as f:
            head = f.read(32)
            size, at = int.from_bytes(head[8:12], "big"), 32
            if not 512 <= size <= 65536: raise Stop("the log of the store cannot be read. Nothing was moved")
            while len(frame := f.read(24)) == 24:
                if frame[8:16] == head[16:24] and frame[:4] == b"\0\0\0\1": seen.add(int.from_bytes(f.read(64)[60:], "big"))
                at += 24 + size
                f.seek(at)
    if len(seen) != 1: raise Stop("the format of the store has changed in its log. Nothing was moved")
    return seen.pop()


def beside(): return {p.name: [p.stat().st_size, p.stat().st_mtime_ns] for p in STORE.parent.iterdir() if p.is_file()}


def swap_is_at_rest():
    j = read(NOTE)
    if j is not None and j["step"] != "done": raise Stop("swap.py has begun a change and not ended it. Use its `back` first")


def compare(j):
    """The store is byte for byte what it was, and so is all that is beside it."""
    now = look(STORE)
    show("in the store after", now["counts"])
    say("the format of the store", f"{j['before']['format']} before and {now['format']} now")
    if now != j["before"] or sum_of(STORE) != j["sum"]: raise Stop("the store is not as it was")
    if beside() != j["beside"]: raise Stop("what is beside the store is not as it was")
    say("the store is byte for byte as it was", f"yes, {since()}")


def forward(j, compares=True):
    """From any point after the new program was unpacked."""
    old, new = names(j)
    must_be_closed()
    if in_place(j) == "old":
        if not has(new, j["new files"]): raise Stop("the new program is not whole")
        mark(j, "in: the old program is to be put aside")
        move(PROGRAM, old)
    if in_place(j) is None:
        # From here nobody can open the old one. What it did while the files were read is not in the copy.
        must_be_closed()
        if not is_same(j): raise Stop("the store has changed since the copy. Make a new copy")
        if not has(new, j["new files"]): raise Stop("the new program is not whole")
        mark(j, "in: the new program is to be put in its place")
        move(new, PROGRAM)
    mark(j, "in: the store is to be compared")
    must_be_closed()
    if in_place(j) != "new": raise Stop("the new program is not whole")
    if compares: compare(j)
    elif store_format() != j["before"]["format"]: raise Stop("the store has another format")
    else: say("the store is byte for byte as it was", "not looked at, because it has been used since")
    mark(j, "done")
    say("in place", f"{j['version']}, {since()}")


def put_back(j, by_itself=False):
    """Only the program. All of it can be done again after any step of itself or of `in`, and it is seen that it can be done before anything is moved."""
    old, new = names(j)
    must_be_closed(also_log=False)
    here = in_place(j)
    # Its owner may have begun with the new one, and then only somebody who looked at it takes it away.
    if by_itself and here not in ("old", None) and not is_same(j): raise Stop("the new program has been used since the copy. Nothing was moved")
    if here != "old":
        if not has(old, j["old files"]): raise Stop("the old program is not whole. Nothing was moved")
        version, path = used_program(old)
        if version != j["old"]: raise Stop("the old program is another version. Nothing was moved")
        if told(path)["store"] != store_format(): raise Stop("the store has another format than the old program uses. Nothing was moved")
        if here:
            mark(j, "back: the new program is to be put aside")
            move(PROGRAM, free_name(PROGRAMS / f"Blood Mail {j['version']} put aside"))
        mark(j, "back: the old program is to be put in its place")
        must_be_closed(also_log=False)
        move(old, PROGRAM)
    # Only what `unpack` made is ever there, because `in` begins only when the name is free.
    drop(new)
    if used_program()[0] != j["old"]: raise Stop("the old program is not there")
    say("what it keeps of newer versions is as it was", yes(sums(PROGRAM, True) == j["old versions"]))
    mark(j, "back: done")
    say("in place", f"{j['old']}, {since()}")


def install_same(archive, want, version, installed, copy_name):
    if not all(VERSION.fullmatch(v) for v in (version, installed)) or not re.fullmatch(r"[0-9a-f]{64}", want): raise Stop("the sum or a version is not one")
    archive = pathlib.Path.home() / archive
    if not archive.is_file(): raise Stop("the file is not there")
    swap_is_at_rest()
    was = read(SAME)
    if was is not None and was["step"] not in AT_REST: raise Stop("a change has begun and not ended. Use `go-on` or `back` first")
    must_be_closed()
    if from_shop(sys.executable) or from_shop(sys.base_prefix): raise Stop("this Python cannot make files where they belong")
    now, path = used_program()
    say("version", now)
    if now == version: raise Stop("this version is in place already")
    if now != installed: raise Stop("another version is installed than the one that was meant")
    if sum_of(archive) != want: raise Stop("the file is not the one that was meant")
    with tarfile.open(archive, "r:gz") as t: files = {m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
    copy, s = copy_of(copy_name), STORE.stat()
    j = {"old": now, "version": version, "copy": copy_name, "size": s.st_size, "changed": s.st_mtime_ns, "old files": sums(PROGRAM), "old versions": sums(PROGRAM, True), "new files": files}
    if any(os.path.lexists(p) for p in names(j)): raise Stop("something is left of an earlier change")
    free, needs = shutil.disk_usage(PROGRAMS).free, archive.stat().st_size * 10 + LEAST
    say("free", f"{gb(free)}, asked for {gb(needs)}")
    if free < needs: raise Stop("there is too little room")
    j["sum"] = sum_of(copy)
    if sum_of(STORE) != j["sum"]: raise Stop("the store has changed since the copy. Make a new copy")
    say("the copy is the same as the store", f"yes, {since()}")
    j["before"], j["beside"] = look(STORE), beside()
    show("in the store before", j["before"]["counts"])
    if j["before"]["counts"]["to send"]: raise Stop("something waits to be sent")
    if j["before"]["counts"]["changes the server has not got"]: raise Stop("the server has not got all changes yet. Open the program, let it finish, and close it")
    if told(path)["store"] != j["before"]["format"]: raise Stop("the installed program uses another format than the store has")
    try:
        mark(j, "in: the new program is to be unpacked")
        new = names(j)[1]
        unpack(archive, want, new)
        if says(new / "mail.exe") != version: raise Stop("the file has another version in it")
        about = told(new / "mail.exe")
        if about["store"] != j["before"]["format"]: raise Stop("the new version uses another format than the store has")
        forward(j)
    except BaseException as e:
        say("it went wrong", str(e) if isinstance(e, Stop) else type(e).__name__)
        try: put_back(j, True)
        except Stop as x: raise Stop(f"the old program is not back yet: {x}. Use `back`") from None
        raise Stop("nothing was changed") from None
    return 0


def begun():
    j = read(SAME)
    if j is None: raise Stop("nothing was put in place by this")
    say("where it was", j["step"])
    return j


def go_on():
    j = begun()
    if j["step"] in AT_REST:
        say("in place", used_program()[0])
        return 0
    if j["step"].startswith("back"):
        put_back(j)
        return 0
    swap_is_at_rest()
    must_be_closed()
    if in_place(j) != "new" and not has(names(j)[1], j["new files"]):
        put_back(j)
        raise Stop("the new program was not whole yet, so the old one stays. Begin again with `in`")
    same = is_same(j)
    if not same and in_place(j) != "new":
        put_back(j)
        raise Stop("the store has been used since the copy, so the old program stays. Make a new copy, and begin again with `in`")
    forward(j, same)
    return 0


def take_back(by_itself=False):
    j = begun()
    if j["step"] == "back: done" and in_place(j) == "old":
        say("in place", f"{used_program()[0]}, since before")
        return 0
    swap_is_at_rest()
    put_back(j, by_itself)
    return 0


def open_same():
    j = read(SAME)
    if j is not None and j["step"] not in AT_REST: raise Stop("a change has begun and not ended. Use `go-on` or `back` first")
    return open_again()


def handle(what):
    """What is needed around it. Of files, only the one that came is ever removed, and its folder when that is empty."""
    if what == "folder":
        CAME.mkdir(exist_ok=True)
        say("folder", "ready")
    if what == "sum": say("sum", sum_of(FILE) if FILE.is_file() else "none")
    if what == "clear":
        FILE.unlink(missing_ok=True)
        if CAME.exists(): CAME.rmdir()
        say("clear", "yes")
    if what == "copies": say("copies", " ".join(sorted(p.parent.name for p in COPIES.glob("before-*/mail.db"))))
    if what == "room": say("room", f"{shutil.disk_usage(STORE.parent).free} {sum(p.stat().st_size for e in ('', '-wal') if (p := pathlib.Path(str(STORE) + e)).exists())}")
    return 0


def main():
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    what, words = (sys.argv[1:] or [""])[0], sys.argv[2:]
    does = {"see": (0, lambda: see() and 0), "close": (0, close), "count": (0, count), "open": (0, open_same), "in": (5, install_same), "go-on": (0, go_on), "back": (0, take_back), "undo": (0, lambda: take_back(True)), **{x: (0, lambda x=x: handle(x)) for x in ("folder", "sum", "clear", "copies", "room")}}
    if what not in does or len(words) != does[what][0]: raise Stop("say see, count, close, in FILE SHA256 VERSION INSTALLED COPY, go-on, back, undo, open, folder, sum, clear, copies or room")
    WORK.mkdir(exist_ok=True)
    with open(WORK / "lock", "a+b") as f:
        # The same lock as swap.py has. Windows lets go of it when this ends, however it ends.
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("another one of these runs") from None
        return does[what][1](*words)

