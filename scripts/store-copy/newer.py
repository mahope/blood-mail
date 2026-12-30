# Puts a version with a newer format of the store in place on Windows, and takes it back. This is not a program: join.py puts it after the functions
# of swap.py and same.py, which it uses. What stood there can have come by swap.py, by same.py, or by hand.
#
#     python -I -X utf8 - see|count|close < JOINED               as swap.py does it. `close` also wants that nothing is on its way out
#     python -I -X utf8 - in FILE SHA256 VERSION FORMAT INSTALLED COPY < JOINED
#     python -I -X utf8 - go-on < JOINED                         ends an `in` or a `back` that was cut off, the way it was going
#     python -I -X utf8 - lost < JOINED                          what the owner has done that a `back` would lose. It changes nothing
#     python -I -X utf8 - fetching < JOINED                      how many accounts have not fetched all their mail yet
#     python -I -X utf8 - format < JOINED                        the format of the installed program, when nothing is half done
#     python -I -X utf8 - back [anyway] < JOINED                 the program and the store from before. `anyway` is only for the owner to say
#     python -I -X utf8 - undo < JOINED                          the same for a script: it does nothing when the new version has been used
#     python -I -X utf8 - open < JOINED                          opens the window again, when `close` closed it
#     python -I -X utf8 - folder|sum|clear|copies|room < JOINED  what is needed around it
#
# The new program changes a copy of the store itself, and puts it in the place of the store in one step. What is to be done is noted before it is
# done, in a file of its own. After a cut it is looked at what stands where, and the note only says which files belong to which program.
# FORMAT is the format that the new version is known to have, and it is never guessed: with another one nothing is put in place. When it is the format
# that is there already, nothing is written in the store, neither forward nor back, and both programs can use it.
# The rule for the way back: a store that still has the old format is never touched, because the old program can use it. One with the new format
# is put aside, never removed, and the copy takes its place, but only when nothing was done that is nowhere else.
NEWER = WORK / "new-format.json"
CHANGING = 20 * 60  # seconds that the new version may use for the store
KEEP_FREE = 20 << 30  # bytes that are free at any time
# What only reads or only asks a server, and has come since swap.py was made.
KEPT_ELSEWHERE = KEPT_ELSEWHERE | {"devices"}
QUIET = {"status"}  # what `in` itself makes the new program write in its log


def names(j): return PROGRAMS / f"Blood Mail {j['old']} before format {j['format']}", PROGRAMS / f"Blood Mail format {j['format']} new"


def mark_newer(j, step):
    pass  # the trial ends it before this is noted
    j["step"] = step
    write(NEWER, j)
    pass  # the trial ends it after this is noted


def others_are_at_rest():
    swap_is_at_rest()
    j = read(SAME)
    if j is not None and j["step"] not in AT_REST: raise Stop("a change without a new format has begun and not ended. End that first")


def reading(path): return sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)


def all_of(path, before=None):
    """The number of rows and a sum of everything in each table, whatever order the rows have. With `before`, only of the tables and the columns that
    were there then, so that what a new format adds is not looked at. Of the log only what was there then counts, because it only grows."""
    c, out = reading(path), {}
    try:
        there = {n: [r[1] for r in c.execute(f'PRAGMA table_info("{n}")')] for n, sql in c.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table'").fetchall() if sql and not sql.upper().startswith("CREATE VIRTUAL") and not n.startswith("sqlite_")}
        last = before["last"] if before else c.execute("SELECT coalesce(max(id), 0) FROM audit").fetchone()[0]
        for n in sorted(before["tables"] if before else there):
            columns = before["tables"][n]["columns"] if before else there[n]
            if not set(columns) <= set(there.get(n, [])):
                out[n] = None
                continue
            rows, total = 0, 0
            for r in c.execute(f"SELECT {', '.join(chr(34) + x + chr(34) for x in columns)} FROM \"{n}\"" + (f" WHERE id <= {int(last)}" if n == "audit" else "")):
                h = hashlib.sha256()
                for v in r:
                    b = v if isinstance(v, bytes) else repr(v).encode()
                    h.update(f"{type(v).__name__} {len(b)} ".encode())
                    h.update(b)
                rows, total = rows + 1, (total + int.from_bytes(h.digest(), "big")) % (1 << 256)
            out[n] = {"columns": columns, "rows": rows, "sum": f"{total:064x}"}
    finally: c.close()
    return {"last": last, "tables": out}


def here_only(path):
    """The marks on messages that the server is never told about."""
    c = reading(path)
    try: rows = sorted(repr(r) for r in c.execute("SELECT id, account, message, wanted, state FROM changes WHERE state LIKE 'local%'"))
    finally: c.close()
    return {"rows": len(rows), "sum": hashlib.sha256("\n".join(rows).encode()).hexdigest()}


def on_its_way(path):
    c = reading(path)
    try: return c.execute("SELECT count(*) FROM posts").fetchone()[0]
    finally: c.close()


def none_waits_in(copy):
    """Mail that waits in the copy would wait again when the copy is put back, also when it has been sent since, and then it goes out twice. So there
    may be none, before the change and before the way back. It is counted in the copy itself. The owner cannot say `anyway` to this."""
    n = on_its_way(copy)
    say("mail that waits to be sent in the copy", n)
    if n: raise Stop(f"{n} waits to be sent in the copy, and could be sent twice. Nothing was moved")


def say_new_drafts(j):
    """How many drafts a way back takes out of sight. They stay in the store that is put aside."""
    try: n = "not known, because the store has a log" if log() else "none, because there is no store" if not STORE.exists() else len(set(look(STORE)["ids"]) - set(j["before"]["ids"]))
    except sqlite3.DatabaseError: n = "not known, because the store cannot be read"
    say("drafts that are only in the new version", n)


def stands(j):
    """Which of the two stands where the program belongs: `old`, `new`, `damaged` when it is what is left of the new one, or None."""
    if not os.path.lexists(PROGRAM): return None
    if has(PROGRAM, j["old files"]): return "old"
    if has(PROGRAM, j["new files"]):
        if used_program()[1] != PROGRAM / "mail.exe": raise Stop("the program has taken another version by itself since. Nothing was moved")
        return "new"
    exe = PROGRAM / "mail.exe"
    if says(exe) is None or sum_of(exe) == j["new files"]["mail.exe"]: return "damaged"
    raise Stop("another program is in place than the two. Nothing was moved")


def lost(j):
    """What the owner has done that is only in this store. Empty when the old program can use the store as it is, or nothing is lost."""
    if not STORE.exists() or store_format() == j["before"]["format"]: return {}
    if log(): raise Stop("the store has a log, so it cannot be seen what was done since. Open and close the program once, or let the owner say `anyway`. Nothing was moved")
    try:
        c = reading(STORE)
        try: since_then = {r[0] for r in c.execute("SELECT DISTINCT action FROM audit WHERE id > ?", (j["before"]["log"],))}
        finally: c.close()
        # Before the owner has opened it, what is not as it was is a mistake, and no work of theirs.
        if j["step"].startswith("in") and since_then <= QUIET: return {}
        out = what_was_done(j)
        if here_only(STORE) != j["here only"]: out["marks that are only here and not as before"] = 1
        if on_its_way(STORE): out["mail that is on its way"] = on_its_way(STORE)
        return out
    except sqlite3.DatabaseError: raise Stop("the store cannot be read, so it cannot be seen what would be lost. Let the owner say `anyway`. Nothing was moved") from None


def none_used(j):
    """For a way back that nobody asked for. Its owner may have begun with the new version, also only to read in it, and then only somebody who looked
    at it takes it away. The log of the store says what was done. When `in` came to its end, the file has to be as it was then too."""
    says = "the new version has been used since the copy. Nothing was moved"
    if not STORE.exists() or log(): raise Stop(says)
    if store_format() == j["before"]["format"]:
        if not is_same(j): raise Stop(says)
        return
    try:
        c = reading(STORE)
        try: done = {r[0] for r in c.execute("SELECT DISTINCT action FROM audit WHERE id > ?", (j["before"]["log"],))}
        finally: c.close()
    except sqlite3.DatabaseError: raise Stop("the store cannot be read, so it cannot be seen whether it was used. Nothing was moved") from None
    if done - QUIET or "after" in j and j["after"] != stamp(): raise Stop(says)


def stamp(): return [(s := STORE.stat()).st_size, s.st_mtime_ns]


def none_lost(j):
    done = lost(j)
    if done:
        show("only in the new version", done)
        raise Stop("that would be lost. Only the owner can say `anyway`. Nothing was moved")


def compare_newer(j):
    was, now = j["before"], look(STORE)
    show("in the store after", now["counts"])
    say("format", f"{was['format']} before, {now['format']} now")
    if now["format"] != j["format"]: raise Stop("the store does not have the new format")
    if any(now[k] != was[k] for k in ("counts", "mail", "texts", "drafts", "accounts", "servers")): raise Stop("not all that was in the store is there")
    all = all_of(STORE, j["all"])
    differs = [n for n, t in j["all"]["tables"].items() if all["tables"][n] != t]
    if differs: raise Stop(f"what was in these tables is not as it was: {' '.join(differs)}")
    say("tables that were there, all with the same rows", len(all["tables"]))
    if here_only(STORE) != j["here only"]: raise Stop("the marks that are only here are not as they were")
    say("marks that are only here, all there", j["here only"]["rows"])
    if not whole(STORE): raise Stop("the new store is not whole")
    left_alone(j)
    say("all that was in the store is there, and it is whole", f"yes, {since()}")


def left_alone(j):
    """The files that were beside the store, such as copies from before, are as they were. The store itself and its lock are not."""
    now = beside()
    # The copy that the new program makes of this same store has a name from its sum. When it was there from an earlier try, it is written once more.
    own = f"mail.db.original-{j['sum'][:16]}"
    if any(now.get(n) != x for n, x in j["files beside"].items() if n != own): raise Stop("a file beside the store is not as it was")
    if own in j["files beside"] and (own not in now or sum_of(STORE.with_name(own)) != j["sum"]): raise Stop("a file beside the store is not as it was")


def go_forward(j):
    """From any point after the new program was unpacked."""
    level = j["format"] == j["before"]["format"]
    old, new = names(j)
    must_be_closed()
    here = stands(j)
    if here in ("old", None) and not has(new, j["new files"]): raise Stop("the new program is not whole")
    if here == "old":
        mark_newer(j, "in: the old program is to be put aside")
        move(PROGRAM, old)
        here = None
    must_be_closed()
    if here is None:
        # From here nobody can open the old one. What it did while the files were read is not in the copy.
        if not is_same(j): raise Stop("the store has changed since the copy. Make a new copy")
        mark_newer(j, "in: the new program is to be put in its place")
        move(new, PROGRAM)
    if stands(j) != "new": raise Stop("the new program is not whole")
    if not level and store_format() == j["before"]["format"]:
        if not is_same(j): raise Stop("the store has changed since the copy. Make a new copy")
        mark_newer(j, "in: the store is to be changed")
        if shutil.disk_usage(STORE.parent).free < room_to_change(j["size"]): raise Stop("there is too little room")
        change(PROGRAM / "mail.exe")
    mark_newer(j, "in: the store is to be compared")
    must_be_closed()
    if level: used = not is_same(j)
    else:
        c = reading(STORE)
        try: used = {r[0] for r in c.execute("SELECT DISTINCT action FROM audit WHERE id > ?", (j["before"]["log"],))} - QUIET
        finally: c.close()
    j.pop("after", None)
    if not used:
        j["after"] = stamp()
        if level and sum_of(STORE) != j["sum"]: raise Stop("the store is not byte for byte as it was")
        compare_newer(j)
    else:
        if store_format() != j["format"] or not whole(STORE): raise Stop("the store is not whole, or does not have the new format")
        say("all that was in the store is there", "not looked at, because the new version has been used since. The store is whole")
    mark_newer(j, "done")
    say("in place", f"{j['version']} with format {j['format']}, {since()}")


def room_to_change(size): return size * 2 + size // 5 + 67_108_864 + KEEP_FREE


def go_backward(j, anyway=False, by_itself=False):
    """The program from before, and the store too when it has the new format. All of it can be done again after any step of itself or of `in`, and it is
    seen that it can be done before anything is moved."""
    old, new = names(j)
    must_be_closed(also_log=False)
    here = stands(j)
    if by_itself and here not in ("old", None): none_used(j)
    copy = copy_of(j["copy"])
    try: keeps = STORE.exists() and store_format() == j["before"]["format"]
    except Stop:
        if not anyway: raise
        keeps = False
    if not keeps:
        say_new_drafts(j)
        if copy.stat().st_size != j["size"] or sum_of(copy) != j["sum"]: raise Stop("the copy is not what it was. Nothing was moved")
        none_waits_in(copy)
        if not anyway: none_lost(j)
        if not BACK.exists() and STORE.exists() and shutil.disk_usage(STORE.parent).free < j["size"] + KEEP_FREE: raise Stop("there is too little room to put the copy back. Nothing was moved")
    if here != "old":
        if not has(old, j["old files"]): raise Stop("the old program is not whole. Nothing was moved")
        version, path = used_program(old)
        if version != j["old"] or told(path)["store"] != j["before"]["format"]: raise Stop("the old program is another version. Nothing was moved")
        if here:
            mark_newer(j, "back: the new program is to be put aside")
            move(PROGRAM, free_name(PROGRAMS / f"Blood Mail format {j['format']} put aside"))
        mark_newer(j, "back: the old program is to be put in its place")
        move(old, PROGRAM)
    drop(new)
    if used_program()[0] != j["old"]: raise Stop("the old program is not there")
    say("the store is left as it is", "yes, because the old program can use it" if keeps else "no, the copy takes its place")
    if not keeps:
        # The old program does not touch a store that is too new for it, so nothing happens when it is opened now.
        mark_newer(j, "back: the copy is to be put beside the store")
        BACK.unlink(missing_ok=True)
        with open(BACK, "xb") as b, open(copy, "rb") as a:
            # Nobody else can read it, and that before there is anything in it.
            if tool("icacls.exe", str(BACK), "/inheritance:r", "/grant:r", f"*{sid()}:F") is None: raise Stop("the copy cannot be closed to others")
            while d := a.read(PART): b.write(d)
            b.flush()
            os.fsync(b.fileno())
        if sum_of(BACK) != j["sum"]: raise Stop("the copy is not what it was")
        must_be_closed(also_log=False)
        if "aside" not in j: j["aside"] = free_name(STORE.with_name(f"mail.db.of-format-{j['format']}")).name
        mark_newer(j, "back: the new store is to be put aside")
        aside = STORE.with_name(j["aside"])
        # The log first: beside another store it would be read as a part of that one.
        for e in ("-wal", "-journal", "-shm", ""):
            if pathlib.Path(str(STORE) + e).exists(): move(pathlib.Path(str(STORE) + e), pathlib.Path(str(aside) + e))
        mark_newer(j, "back: the copy is to be put in the place of the store")
        move(BACK, STORE)
    else: BACK.unlink(missing_ok=True)
    # What the new version had half made. It removes them itself too, when it starts.
    for n in ("mail.db.next", "mail.db.next-wal", "mail.db.next-shm", "mail.db.next-journal", "mail.db.next.lock", "mail.db.original.new", "mail.db.original.sum"):
        if n not in j["beside"]: (STORE.parent / n).unlink(missing_ok=True)
    if store_format() != j["before"]["format"]: raise Stop("the store does not have the old format")
    if not keeps and sum_of(STORE) != j["sum"]: raise Stop("the store is not as it was")
    mark_newer(j, "back: done")
    say("in place", f"{j['old']} with format {j['before']['format']}, {since()}")


def install_newer(archive, want, version, number, installed, copy_name):
    if not all(VERSION.fullmatch(v) for v in (version, installed)) or not re.fullmatch(r"[0-9a-f]{64}", want) or not re.fullmatch(r"[1-9]\d?", number): raise Stop("the sum, the format or a version is not one")
    archive, number = pathlib.Path.home() / archive, int(number)
    if not archive.is_file(): raise Stop("the file is not there")
    others_are_at_rest()
    was = read(NEWER)
    if was is not None and was["step"] not in AT_REST: raise Stop("a change has begun and not ended. Use `go-on` or `back` first")
    must_be_closed()
    if from_shop(sys.executable) or from_shop(sys.base_prefix): raise Stop("this Python cannot make files where they belong")
    now, path = used_program()
    say("version", now)
    has_format = told(path)["store"]
    if sum_of(archive) != want: raise Stop("the file is not the one that was meant")
    with tarfile.open(archive, "r:gz") as t: files = {m.name: hashlib.sha256(t.extractfile(m).read()).hexdigest() for m in t.getmembers() if m.isfile()}
    if "mail.exe" not in files: raise Stop("the file has something else in it than a program")
    if has(PROGRAM, files): raise Stop("this version is in place already")
    if now != installed: raise Stop("another version is installed than the one that was meant")
    if has_format != store_format() or has_format > number: raise Stop("the installed program uses another format than the store has, or a newer one than was meant")
    copy, s = copy_of(copy_name), STORE.stat()
    j = {"old": now, "version": version, "format": number, "copy": copy_name, "size": s.st_size, "changed": s.st_mtime_ns, "old files": sums(PROGRAM), "new files": files,
         "beside": sorted(p.name for p in STORE.parent.iterdir()), "files beside": {n: x for n, x in beside().items() if n.startswith("mail.db.") and not n.endswith(".lock")}}
    if any(os.path.lexists(p) for p in (*names(j), BACK)): raise Stop("something is left of an earlier change")
    free, needs = shutil.disk_usage(STORE.parent).free, room_to_change(s.st_size) + s.st_size + archive.stat().st_size * 10  # and for the way back afterwards
    say("free", f"{gb(free)}, asked for {gb(needs)}")
    if free < needs: raise Stop("there is too little room")
    j["sum"] = sum_of(copy)
    if sum_of(STORE) != j["sum"]: raise Stop("the store has changed since the copy. Make a new copy")
    say("the copy is the same as the store", f"yes, {since()}")
    none_waits_in(copy)
    j["before"] = look(STORE)
    show("in the store before", j["before"]["counts"])
    if on_its_way(STORE): raise Stop("something waits to be sent, or is on its way")
    if j["before"]["counts"]["changes the server has not got"]: raise Stop("the server has not got all changes yet. Open the program, let it finish, and close it")
    j["all"], j["here only"] = all_of(STORE), here_only(STORE)
    say("everything in the store has been read", since())
    try:
        mark_newer(j, "in: the new program is to be unpacked")
        new = names(j)[1]
        unpack(archive, want, new)
        if says(new / "mail.exe") != version: raise Stop("the file has another version in it")
        if told(new / "mail.exe")["store"] != number: raise Stop("the new version uses another format than was meant")
        go_forward(j)
    except BaseException as e:
        say("it went wrong", str(e) if isinstance(e, Stop) else type(e).__name__)
        try: go_backward(j, by_itself=True)
        except Stop as x: raise Stop(f"the old program is not back yet: {x}. Use `back`") from None
        raise Stop("nothing was changed") from None
    return 0


def begun_newer():
    j = read(NEWER)
    if j is None: raise Stop("nothing was put in place by this")
    say("where it was", j["step"])
    return j


def go_on_newer():
    j = begun_newer()
    if j["step"] in AT_REST:
        say("in place", used_program()[0])
        return 0
    others_are_at_rest()
    if j["step"].startswith("back"):
        go_backward(j)
        return 0
    must_be_closed()
    here = stands(j)
    if here in ("old", None) and not has(names(j)[1], j["new files"]):
        go_backward(j)
        raise Stop("the new program was not whole yet, so the old one stays. Begin again with `in`")
    if store_format() == j["before"]["format"] and not is_same(j) and not (here == "new" and j["format"] == j["before"]["format"]):
        go_backward(j)
        raise Stop("the store has been used since the copy, so the old program stays. Make a new copy, and begin again with `in`")
    go_forward(j)
    return 0


def take_back_newer(word="", by_itself=False):
    j = begun_newer()
    if j["step"] == "back: done" and stands(j) == "old":
        say("in place", f"{used_program()[0]}, since before")
        return 0
    others_are_at_rest()
    go_backward(j, word == "anyway", by_itself)
    return 0


def say_lost():
    j = begun_newer()
    if j["step"] == "back: done": raise Stop("the old program is in place, so nothing is lost")
    must_be_closed(also_log=False)
    if store_format() != j["before"]["format"]: say_new_drafts(j)
    done = lost(j)
    if done: show("only in the new version", done)
    say("`back` can be used without losing anything", "NO" if done else "yes")
    return 0


def say_format():
    """Whether an `in` could begin, and the format of the installed program. It works also while the program runs."""
    others_are_at_rest()
    j = read(NEWER)
    if j is not None and j["step"] not in AT_REST: raise Stop("a change has begun and not ended. Use `go-on` or `back` first")
    say("format", told(used_program()[1])["store"])
    return 0


def say_fetching():
    """Accounts that have never been fetched to the end, or have messages that are still to come. A change would stop them in the middle."""
    if any(processes(PROGRAM)[:2]):
        r = subprocess.run([str(used_program()[1]), "--store", str(STORE), "status", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        if r.returncode: raise Stop("the program does not answer")
        n = sum(a["url"] != "" and (a["synced"] <= 0 or a["wanted"] > 0) for a in json.loads(r.stdout)["status"])
    else:
        if log(): raise Stop("the store has a log beside it, so nothing is counted")
        c = reading(STORE)
        try: n = c.execute("SELECT count(*) FROM servers WHERE synced <= 0 OR account IN (SELECT account FROM wanted)").fetchone()[0]
        finally: c.close()
    say("accounts that have not fetched all", n)
    return 0


def open_newer():
    j = read(NEWER)
    if j is not None and j["step"] not in AT_REST: raise Stop("a change has begun and not ended. Use `go-on` or `back` first")
    return open_same()


def close_newer():
    code = close()
    if code == 0 and on_its_way(STORE): raise Stop("something is on its way out. It is closed, and `open` opens it again")
    return code


def main():
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    what, words = (sys.argv[1:] or [""])[0], sys.argv[2:]
    does = {"see": (0, lambda: see() and 0), "close": (0, close_newer), "count": (0, count), "open": (0, open_newer), "in": (6, install_newer), "go-on": (0, go_on_newer), "lost": (0, say_lost), "format": (0, say_format), "fetching": (0, say_fetching), "back": (len(words) if words in ([], ["anyway"]) else -1, take_back_newer), "undo": (0, lambda: take_back_newer(by_itself=True)),
            **{x: (0, lambda x=x: handle(x)) for x in ("folder", "sum", "clear", "copies", "room")}}
    if what not in does or len(words) != does[what][0]: raise Stop("say see, count, close, in FILE SHA256 VERSION FORMAT INSTALLED COPY, go-on, lost, fetching, format, back [anyway], undo, open, folder, sum, clear, copies or room")
    WORK.mkdir(exist_ok=True)
    with open(WORK / "lock", "a+b") as f:
        # The same lock as swap.py has. Windows lets go of it when this ends, however it ends.
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("another one of these runs") from None
        return does[what][1](*words)

