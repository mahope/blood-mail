# Puts a version with a newer format of the store in place on Windows, and takes it back. This is not a program: join.py puts it after the functions
# of swap.py and same.py, which it uses. What stood there can have come by swap.py, by same.py, or by hand.
#
#     python -I -X utf8 - see|count|close < JOINED               as swap.py does it, but a message that is planned for later may stay
#     python -I -X utf8 - in FILE SHA256 VERSION FORMAT INSTALLED COPY < JOINED
#     python -I -X utf8 - go-on < JOINED                         ends an `in` or a `back` that was cut off, the way it was going
#     python -I -X utf8 - lost < JOINED                          what the owner has done that a `back` would lose. It changes nothing
#     python -I -X utf8 - fetching < JOINED                      how many accounts have not fetched all their mail yet
#     python -I -X utf8 - format < JOINED                        the format of the installed program, when nothing is half done
#     python -I -X utf8 - back [anyway] < JOINED                 the program and the store from before. `anyway` is only for the owner to say
#     python -I -X utf8 - undo [VERSION] < JOINED                the same for a script: it does nothing when the new version has been used, or is not this one
#     python -I -X utf8 - open < JOINED                          opens the window again, when `close` closed it
#     python -I -X utf8 - folder|sum|clear|copies|room < JOINED  what is needed around it
#
# The new program changes a copy of the store itself, and puts it in the place of the store in one step. What is to be done is noted before it is
# done, in a file of its own. After a cut it is looked at what stands where, and the note only says which files belong to which program.
# FORMAT is the format that the new version is known to have, and it is never guessed: with another one nothing is put in place. When it is the format
# that is there already, nothing is written in the store, neither forward nor back, and both programs can use it.
# The rule for the way back: a store that still has the old format is never touched, because the old program can use it. One with the new format
# is put aside, never removed, and the copy takes its place, but only when nothing was done that is nowhere else.
# No message goes out twice. A change does not begin while one is on its way out, or leaves within the hour. One that is planned for later stays
# planned. In the copy it waits as it did before the change, also when it has left since. So the old program makes a draft of each of them in what is
# to be put back, before anything is moved, and how many is said.
NEWER = WORK / "new-format.json"
CHANGING = 20 * 60  # seconds that the new version may use for the store
KEEP_FREE = 20 << 30  # bytes that are free at any time
# What only reads or only asks a server, and has come since swap.py was made.
# `send-now` is asked by the window each time it closes. It writes no mail: what it hurries was written and sent by other actions, that are counted.
KEPT_ELSEWHERE = KEPT_ELSEWHERE | {"devices", "send-now"}
QUIET = {"status"}  # what `in` itself makes the new program write in its log
# Seconds that there have to be before a planned message leaves: when it is asked whether it can be closed, when it has been closed, and at `in`.
BEFORE_CLOSING, WHEN_CLOSED, BEFORE_CHANGING = 60 * 60, 55 * 60, 30 * 60


# The new version says nothing while it changes the store. Measured on Linux with 4.49 GB: 118 s. Windows can be much slower, so this is only a guess.
GUESS = 118 / 4.49e9
SAID = {"next": 0}


def say_progress(began):
    """How long it has taken, and how much of the copy and of the new store there is, twice a minute. So nobody takes the silence for a fault."""
    took = time.monotonic() - began
    if took < SAID["next"]: return
    size = lambda name: gb(p.stat().st_size) if (p := STORE.with_name(name)).exists() else "none"
    try: there = f"the copy that it makes {size('mail.db.original.new')}, the new store {size('mail.db.next')}, of {gb(STORE.stat().st_size)}"
    except OSError: there = "the files are being moved"
    say("the store is being changed", f"{took:.0f} s so far, about {STORE.stat().st_size * GUESS:.0f} s expected, {CHANGING} s at most; {there}" if STORE.exists() else f"{took:.0f} s so far, the files are being moved")
    SAID["next"] = took + 30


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


def waits_in(path):
    """What waits to leave: those that rest until a time that was chosen, as number, draft and time, and how many others there are. Nothing of the
    first is on a server, and nobody has begun with it."""
    c, rest, others = reading(path), [], 0
    try:
        for id, draft, stage, at, lost, remote in c.execute("SELECT id, draft, stage, at, lost, remote FROM posts ORDER BY id"):
            if draft and at and stage == "waiting" and not lost and not remote: rest.append([id, draft, at])
            else: others += 1
    finally: c.close()
    return rest, others


def why_it_leaves(times, others, within):
    """In words for its owner, or nothing when all there is can wait."""
    if others: return f"{others} on the way out. Wait until it has left"
    if times and min(times) <= time.time() + within: return f"a planned message leaves at {time.strftime('%H:%M', time.localtime(min(times)))}, and that is too soon. Wait until it has left, or choose a later time for it"


def none_leaves(path, within):
    rest, others = waits_in(path)
    say("planned messages that stay planned", len(rest))
    if why := why_it_leaves([x[2] for x in rest], others, within): raise Stop(why)
    return rest


asked_in_swap = asked


def asked(path):
    now = asked_in_swap(path)
    try: r = subprocess.run([str(path), "--store", str(STORE), "scheduled", "--json"], stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError): raise Stop("the program does not answer") from None
    if r.returncode: raise Stop("the program does not answer")
    return {**now, "leaves": [x["leaves"] for x in json.loads(r.stdout)["scheduled"]]}


def see(full=True):
    """As in swap.py, but a message that is planned for later does not stop it, and it says why it is not ready."""
    apps, mails, others = processes(PROGRAM)
    say("the window runs", yes(apps) if apps else "no")
    say("other programs of ours that run", f"{len(mails)}, and {others} with the same name from elsewhere")
    if apps or mails:
        version, path = used_program()
        now = asked(path)
        # What the server has not got yet is not counted by the program that runs. It is seen when it has been closed.
        leaves = why_it_leaves(now["leaves"], now["counts"]["on the way"], BEFORE_CLOSING)
    else:
        version, _ = used_program()
        if log(): raise Stop("the store has a log beside it, so nothing is counted")
        now = look(STORE)
        rest, going = waits_in(STORE)
        leaves = why_it_leaves([x[2] for x in rest], going, BEFORE_CLOSING) or ("the server has not got all changes" if now["counts"]["changes the server has not got"] else None)
    say("version", version)
    show("in the store", now["counts"])
    quiet = in_session("idle", 20)
    say("minutes since the computer was used", int(quiet["idle"] // 60))
    say("windows of ours", quiet["windows"])
    # The window saves a draft 0.9 seconds after the last letter. That one could not be saved is only seen in the window.
    say("a draft that is open had time to be saved", yes(quiet["idle"] >= 60))
    why = [w for w in (leaves, "the computer is in use" if quiet["idle"] < IDLE else None, "a program with the same name runs from another folder" if others else None) if w]
    say("ready to close", yes(not why))
    if why: say("why not", "; ".join(why))
    if full: links()
    return not why, now, bool(apps), bool(mails)


def say_new_drafts_from(j):
    """What its owner has to hear after the way back."""
    say("planned messages that are drafts now", j.get("drafts of planned", 0))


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


def is_joined(path):
    """Whether this store knows an account for several devices. An older format has no table for it."""
    c = reading(path)
    try: return bool(c.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'devices'").fetchone()[0] and c.execute("SELECT count(*) FROM devices").fetchone()[0])
    finally: c.close()


def lost(j):
    """What the owner has done that is only in this store. Empty when the old program can use the store as it is, or nothing is lost."""
    if not STORE.exists() or store_format() == j["before"]["format"]: return {}
    if log(): raise Stop("the store has a log, so it cannot be seen what was done since. Open and close the program once, or let the owner say `anyway`. Nothing was moved")
    try:
        c = reading(STORE)
        try:
            done = c.execute("SELECT actor = 'program', action, count(*) FROM audit WHERE id > ? GROUP BY 1, 2 ORDER BY 1, 2", (j["before"]["log"],)).fetchall()
            since_then = {r[1] for r in done}
        finally: c.close()
        # The names are fixed words of the program. Nothing that its owner wrote is in them.
        say("done since that is not only reading", ", ".join(f"{a} {n}{' by the program itself' if own else ''}" for own, a, n in done if a not in KEPT_ELSEWHERE and not a.startswith("list-")) or "nothing")
        # Before the owner has opened it, what is not as it was is a mistake, and no work of theirs.
        if j["step"].startswith("in") and since_then <= QUIET: return {}
        out = what_was_done(j)
        if here_only(STORE) != j["here only"]: out["marks that are only here and not as before"] = 1
        # What was planned before the change is in the copy too, and is a draft after the way back.
        out.pop("mail to send", None)
        if is_joined(STORE): out["accounts for several devices"] = 1
        rest, others = waits_in(STORE)
        if n := others + sum(x not in j.get("planned", []) for x in rest): out["mail that is on its way"] = n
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
    if done - QUIET or is_joined(STORE) or "after" in j and j["after"] != stamp(): raise Stop(says)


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


def drop_ready():
    """Only what is made of the copy, by its whole names."""
    for e in ("", "-wal", "-shm", "-journal", ".lock"): pathlib.Path(str(BACK) + e).unlink(missing_ok=True)


def make_ready(j, copy, path):
    """What is to take the place of the store: the copy, where every planned message is a draft. It lies beside the store under a name that no program
    opens, so nothing can leave from it. The program from before makes the drafts itself, and it sends nothing when it is asked for that."""
    drop_ready()
    with open(BACK, "xb") as b, open(copy, "rb") as a:
        # Nobody else can read it, and that before there is anything in it.
        if tool("icacls.exe", str(BACK), "/inheritance:r", "/grant:r", f"*{sid()}:F") is None: raise Stop("the copy cannot be closed to others")
        while d := a.read(PART): b.write(d)
        b.flush()
        os.fsync(b.fileno())
    if sum_of(BACK) != j["sum"]: raise Stop("the copy is not what it was")
    j["ready"], j["drafts of planned"] = j["sum"], 0
    if sum(map(bool, waits_in(BACK))) == 0: return
    rest, others = waits_in(BACK)
    if others: raise Stop(f"{others} on the way out in the copy, and could be sent twice")

    def ask(*words):
        try: r = subprocess.run([str(path), "--store", str(BACK), *words], stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        except (OSError, subprocess.SubprocessError): raise Stop("the program from before does not answer") from None
        if r.returncode: raise Stop("the program from before could not make a draft of a planned message")
        return r.stdout
    for x in json.loads(ask("scheduled", "--json"))["scheduled"]: ask("undo", str(x["undo"]))
    if any((p := pathlib.Path(str(BACK) + e)).exists() and p.stat().st_size for e in ("-wal", "-journal")): raise Stop("the program from before did not end well with the copy")
    if waits_in(BACK) != ([], 0): raise Stop("a planned message still waits in the copy, and could be sent twice")
    now, was = look(BACK), j["before"]
    if any(now[k] != was[k] for k in ("format", "mail", "texts", "accounts", "servers")) or now["ids"] != sorted({*was["ids"], *(x[1] for x in rest)}) or not whole(BACK): raise Stop("the copy is not as it was, apart from the planned messages")
    for e in ("-wal", "-shm", "-journal", ".lock"): pathlib.Path(str(BACK) + e).unlink(missing_ok=True)
    j["ready"], j["drafts of planned"] = sum_of(BACK), len(rest)


def index_aside(j):
    """The second index of the new version, that belongs to the store that is put aside. The program from before has no use for it."""
    there = [e for e in ("-wal", "-journal", "-shm", "") if STORE.with_name("mail.db.search" + e).exists()]
    if not there: return
    if "index aside" not in j:
        j["index aside"] = free_name(STORE.with_name(f"mail.db.search.of-format-{j['format']}")).name
        write(NEWER, j)
    for e in there: move(STORE.with_name("mail.db.search" + e), free_name(STORE.with_name(j["index aside"] + e)))
    say("files of the second index that were put aside", len(there))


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
        if not anyway: none_lost(j)
        if not BACK.exists() and shutil.disk_usage(STORE.parent).free < j["size"] + KEEP_FREE: raise Stop("there is too little room to put the copy back. Nothing was moved")
    if here != "old" and not has(old, j["old files"]): raise Stop("the old program is not whole. Nothing was moved")
    version, path = used_program(PROGRAM if here == "old" else old)
    if version != j["old"] or told(path)["store"] != j["before"]["format"]: raise Stop("the old program is another version. Nothing was moved")
    if not keeps:
        # When it was cut off here before, nothing has been moved either, and what counts is the step before that.
        if j["step"] != "back: the copy is to be made ready": j["step before"] = j["step"]
        was, there = j["step before"], stamp() if STORE.exists() else None
        mark_newer(j, "back: the copy is to be made ready")
        try:
            make_ready(j, copy, path)
            must_be_closed(also_log=False)
            if there != (stamp() if STORE.exists() else None): raise Stop("the program has been used meanwhile")
        except (Stop, OSError, ValueError, sqlite3.Error) as e:
            drop_ready()
            mark_newer(j, was)
            raise Stop(f"{e if isinstance(e, Stop) else type(e).__name__}. Nothing was moved") from None
    if here != "old":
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
        must_be_closed(also_log=False)
        if "aside" not in j: j["aside"] = free_name(STORE.with_name(f"mail.db.of-format-{j['format']}")).name
        mark_newer(j, "back: the new store is to be put aside")
        aside = STORE.with_name(j["aside"])
        # The log first: beside another store it would be read as a part of that one.
        for e in ("-wal", "-journal", "-shm", ""):
            if pathlib.Path(str(STORE) + e).exists(): move(pathlib.Path(str(STORE) + e), pathlib.Path(str(aside) + e))
        index_aside(j)
        mark_newer(j, "back: the copy is to be put in the place of the store")
        move(BACK, STORE)
    else:
        if j["format"] != j["before"]["format"]: index_aside(j)
        drop_ready()
    # What the new version had half made. It removes them itself too, when it starts.
    for n in ("mail.db.next", "mail.db.next-wal", "mail.db.next-shm", "mail.db.next-journal", "mail.db.next.lock", "mail.db.original.new", "mail.db.original.sum"):
        if n not in j["beside"]: (STORE.parent / n).unlink(missing_ok=True)
    if store_format() != j["before"]["format"]: raise Stop("the store does not have the old format")
    if not keeps and (sum_of(STORE) != j["ready"] or waits_in(STORE)[0]): raise Stop("the store is not as it was")
    mark_newer(j, "back: done")
    say_new_drafts_from(j)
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
    j["planned"] = none_leaves(copy, BEFORE_CHANGING)
    j["before"] = look(STORE)
    show("in the store before", j["before"]["counts"])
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


def take_back_newer(word="", by_itself=False, version=None):
    # There can be a note of an earlier change that came to its end.
    if version and (j := read(NEWER)) and j["version"] != version: raise Stop("nothing was put in place by this for that version. Nothing was moved")
    j = begun_newer()
    if j["step"] == "back: done" and stands(j) == "old":
        say_new_drafts_from(j)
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
    say("planned messages that would be drafts after it", len(j.get("planned", [])) if store_format() != j["before"]["format"] else 0)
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
    """As `close` in swap.py, but what is planned for later stays planned."""
    if not any(processes(PROGRAM)[:2]):
        must_be_closed()
        if not LEFT.exists(): write(LEFT, {"window": False, "daemon": False})
        say("closed", "it was closed already")
        count()
    else:
        ready, was, window, daemon = see(False)
        if not ready: raise Stop("it is in use, or something is about to be sent. Nothing was closed")
        if window or not LEFT.exists(): write(LEFT, {"window": window, "daemon": daemon and not window})
        r = in_session("close", CLOSING, idle=IDLE)
        if r["used"]: raise Stop("somebody uses the computer now. Nothing was closed")
        apps, mails, _ = processes(PROGRAM)
        if apps: raise Stop("the window did not close in time. Nothing was forced")
        if mails: raise Stop(f"{len(mails)} of our other programs still run. Nothing was forced" + (", because other programs use the same console" if r["shared"] else ""))
        for _ in range(20):
            if not log(): break
            time.sleep(0.5)
        must_be_closed()
        now = look(STORE)
        show("in the store after", now["counts"])
        say("drafts before and after", f"{len(was['ids'])} and {len(now['ids'])}, all are there: {yes(set(was['ids']) <= set(now['ids']))}")
        say("closed", since())
    try: none_leaves(STORE, WHEN_CLOSED)
    except Stop as e: raise Stop(f"{e}. It is closed, and `open` opens it again") from None
    return 0


def main():
    say("time", datetime.datetime.now().strftime("%d/%m-%Y %H:%M:%S"))
    what, words = (sys.argv[1:] or [""])[0], sys.argv[2:]
    does = {"see": (0, lambda: see() and 0), "close": (0, close_newer), "count": (0, count), "open": (0, open_newer), "in": (6, install_newer), "go-on": (0, go_on_newer), "lost": (0, say_lost), "format": (0, say_format), "fetching": (0, say_fetching), "back": (len(words) if words in ([], ["anyway"]) else -1, take_back_newer), "undo": (min(len(words), 1), lambda version=None: take_back_newer(by_itself=True, version=version)),
            **{x: (0, lambda x=x: handle(x)) for x in ("folder", "sum", "clear", "copies", "room")}}
    if what not in does or len(words) != does[what][0]: raise Stop("say see, count, close, in FILE SHA256 VERSION FORMAT INSTALLED COPY, go-on, lost, fetching, format, back [anyway], undo [VERSION], open, folder, sum, clear, copies or room")
    WORK.mkdir(exist_ok=True)
    with open(WORK / "lock", "a+b") as f:
        # The same lock as swap.py has. Windows lets go of it when this ends, however it ends.
        f.seek(0)
        try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise Stop("another one of these runs") from None
        return does[what][1](*words)

