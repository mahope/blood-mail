"""Compares ALL that is in two stores, field by field: mail, folders, flags, drafts, what waits, attachments, settings, the search words and the log of
what was done. count.py asks it. The file as a whole cannot be compared where a version has had the store open, because each command writes a line in
`audit`. Where no version had it open, the sum of the file is what counts, and the guest compares that.

What may be another than before is written down here, and nothing else may:
  a command of the trial       a new line at the end of `audit` for each, of the kind that it writes, with its account, and from the time of the trial.
                               calls:list=3 is exactly three, and list=2-3 is that one of them was ended, or did not end well. since:A-B is that time
  +draft:SUBJECT=TEXT          one new draft with its two lines for undoing, and the number of the last draft
  +message:SUBJECT             one new message in an account of its own. Then the lists of the search words are not compared, but how long each message is there
                               is, and all other tables are
  back                         what store/kept.blood does to a copy before it is used again
  a newer format               exactly what STEPS says, word for word. A new column has its first value in each old row

In the first 100 bytes of the file nothing may be another, but for the numbers that go with a page that was added for what is above.
"""
import hashlib
import re

# Each step of store/schema.blood that a store of this trial can take, word for word: rehearse/content.py sees that they are the same. So a column with
# another type or another first value is another schema, and not only one with another name.
STEPS = {
    15: """
        CREATE TABLE draft_files(id INTEGER PRIMARY KEY, draft INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, size INTEGER NOT NULL, data BLOB NOT NULL);
        CREATE INDEX draft_files_draft ON draft_files(draft);
        ALTER TABLE drafts ADD COLUMN files TEXT NOT NULL DEFAULT '';
        ALTER TABLE draft_undos ADD COLUMN files TEXT NOT NULL DEFAULT '';
        ALTER TABLE servers ADD COLUMN largest INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE outlets ADD COLUMN largest INTEGER NOT NULL DEFAULT 0;
        CREATE TABLE files(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, sort INTEGER NOT NULL, size INTEGER NOT NULL, layout INTEGER NOT NULL, hash INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL);
        CREATE INDEX files_hash ON files(hash);
        CREATE INDEX files_sort ON files(sort, layout);
        CREATE INDEX files_size ON files(size);
    """,
    16: """
        CREATE TABLE snoozes(thread INTEGER PRIMARY KEY, account INTEGER NOT NULL, until INTEGER NOT NULL, why TEXT NOT NULL, place INTEGER NOT NULL, at INTEGER NOT NULL);
        CREATE TABLE snooze_undos(id INTEGER PRIMARY KEY, undo INTEGER NOT NULL, thread INTEGER NOT NULL, account INTEGER NOT NULL, before TEXT NOT NULL, after TEXT NOT NULL);
        CREATE INDEX snooze_undos_undo ON snooze_undos(undo);
        CREATE INDEX snooze_undos_thread ON snooze_undos(thread);
        ALTER TABLE posts ADD COLUMN at INTEGER NOT NULL DEFAULT 0;
        CREATE TABLE letters(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, turn TEXT NOT NULL, done INTEGER NOT NULL, whom TEXT NOT NULL, told INTEGER NOT NULL);
        CREATE TABLE letter_undos(id INTEGER PRIMARY KEY, undo INTEGER NOT NULL, message INTEGER NOT NULL, thread INTEGER NOT NULL, account INTEGER NOT NULL, was INTEGER NOT NULL);
        CREATE INDEX letter_undos_undo ON letter_undos(undo);
        CREATE TABLE watches(id INTEGER PRIMARY KEY, account INTEGER NOT NULL, message_id TEXT NOT NULL, since INTEGER NOT NULL, due INTEGER NOT NULL);
        ALTER TABLE drafts ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE draft_undos ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE posts ADD COLUMN remind INTEGER NOT NULL DEFAULT 0;
    """,
    17: "",
    18: """
        CREATE TABLE sign_pictures(id INTEGER PRIMARY KEY, address TEXT NOT NULL, state TEXT NOT NULL, begun INTEGER NOT NULL, came INTEGER NOT NULL, data BLOB NOT NULL);
        CREATE TABLE sign_count(id INTEGER PRIMARY KEY, last INTEGER NOT NULL);
        INSERT INTO sign_count(id, last) SELECT 1, coalesce(max(id), 0) FROM signs;
        ALTER TABLE signs ADD COLUMN name TEXT NOT NULL DEFAULT '';
        ALTER TABLE sign_uses ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE drafts ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE draft_undos ADD COLUMN sign INTEGER NOT NULL DEFAULT 0;
    """,
}
# These are made from the mail by the step. The same mail is in the store of 0.1.3 that was made with this one, and 0.1.3 made the same from it, so they are
# compared with that. Not the numbers, because what is attached is not the same bytes in both. All other new tables are empty, but for `sign_count`.
FILLED = {"files": ("id", "hash"), "letters": ("id",)}
# The step to 17 writes the beginning of each message again, and changes no table. It has to be what 0.1.3 made of it.
AGAIN = {("messages", "preview"): 17}

COMMANDS = {"list": "list-threads", "drafts": "list-drafts", "scheduled": "list-scheduled", "search": "search", "write": "write-draft", "import": "import"}
SEARCH = re.compile(r"(?:words|marks)_(?:data|idx|docsize|config|content)")
# How many rows come with a message in these is not known here, only that nothing that was there is another. verdict.py says so.
WITH_MESSAGE = {"folders", "tallies", "thread_links", "people"}

HEAD = [("name", 0, 16), ("page-size", 16, 2), ("write-format", 18, 1), ("read-format", 19, 1), ("reserved", 20, 1), ("fractions", 21, 3), ("changes", 24, 4), ("pages", 28, 4),
        ("first-free", 32, 4), ("free", 36, 4), ("schema-changes", 40, 4), ("schema-format", 44, 4), ("cache", 48, 4), ("vacuum", 52, 4), ("letters", 56, 4), ("format", 60, 4),
        ("vacuum-steps", 64, 4), ("application", 68, 4), ("rest", 72, 20), ("changes-of-pages", 92, 4), ("engine", 96, 4)]
WITH_PAGES = {"changes", "pages", "first-free", "free", "changes-of-pages", "engine"}


class Mistake(Exception):
    """Something that this trial has to give and did not. It says nothing about the store."""


class Text(bytes):
    """Text as it is in the file, so that it is not taken for bytes."""


def field(v):
    """A field, so that two that are not the same never look the same."""
    if v is None or isinstance(v, (int, float)):
        return repr(v)
    return ("t" if isinstance(v, Text) else "b") + hashlib.sha256(bytes(v)).hexdigest()


def take(db, path):
    """All that is in the store, with a sum for each text. The log of the store has to be in it."""
    db.text_factory = Text
    schema = {f"{kind.decode()} {name.decode()}": (sql or b"").decode("utf-8", "replace") for kind, name, sql in db.execute("SELECT type, name, sql FROM sqlite_master")}
    columns, rows = {}, {}
    for thing, sql in sorted(schema.items()):
        kind, _, name = thing.partition(" ")
        # What a virtual table shows is in the tables beside it, and those are here too.
        if kind != "table" or sql.upper().startswith("CREATE VIRTUAL"):
            continue
        info = db.execute(f'PRAGMA table_info("{name}")').fetchall()
        columns[name] = [[n.decode(), t.decode(), need, None if first is None else first.decode(), key] for _, n, t, need, first, key in info]
        key = [i for _, i in sorted((c[4], i) for i, c in enumerate(columns[name]) if c[4])]
        plain = not key or not re.search(r"WITHOUT\s+ROWID\s*$", sql, re.I)
        rows[name] = {}
        for r in db.execute(f'SELECT {"rowid, " if plain else ""}* FROM "{name}"'):
            fields = [field(v) for v in (r[1:] if plain else r)]
            rows[name][str(r[0]) if plain else " ".join(fields[i] for i in key)] = fields
    try:
        ((pages,),) = db.execute("SELECT count(*) FROM dbstat WHERE name = 'audit'").fetchall()
    except Exception:
        pages = None
    # What the engine for this has in its own memory is not in the file yet.
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    with open(path, "rb") as f:
        head = f.read(100).hex()
    return {"schema": schema, "columns": columns, "rows": rows, "head": head, "audit": pages}


def number(head, at, n):
    return int(head[2 * at:2 * (at + n)] or "0", 16)


def first_value(text):
    """The first value of a column that was added, as `field` says it."""
    if text is None:
        return "None"
    return field(Text(text[1:-1].encode())) if text.startswith("'") else text


def words(rule):
    """The rule of a store: how it begins, and then what is added, how often each command was given at least and at most, and when."""
    first, *more = rule.split(" ")
    drafts = sum(x.startswith("+draft:") for x in more)
    messages = sum(x.startswith("+message:") for x in more)
    calls, since = {}, None
    for x in more:
        if x.startswith("calls:"):
            for name, n in (y.split("=") for y in x.removeprefix("calls:").split(",")):
                least, _, most = n.partition("-")
                calls[name] = (int(least), int(most or least))
        if x.startswith("since:"):
            since = tuple(int(n) for n in x.removeprefix("since:").split("-"))
    if (calls or first == "back") and since is None:
        raise Mistake("nobody says when the commands were given")
    return first, drafts, messages, calls, since


def tokens(sql):
    """The words of a statement, without the spaces between them."""
    return re.findall(r"'(?:[^']|\'\')*'|\w+|[^\s\w]", sql)


def after(schema, old, new):
    """The schema that it has to have in the newer format, and the tables that are new. SQLite puts a new column at the end of the statement of its table."""
    schema, tables, columns = {k: tokens(v) for k, v in schema.items()}, set(), {}
    for step in range(old + 1, new + 1):
        for sql in STEPS[step].split(";\n"):
            if made := re.match(r"\s*CREATE (TABLE|INDEX) (\w+)", sql):
                schema[f"{made[1].lower()} {made[2]}"] = tokens(sql)
                if made[1] == "TABLE":
                    tables.add(made[2])
            elif more := re.match(r"\s*ALTER TABLE (\w+) ADD COLUMN ((\w+) .*)", sql, re.S):
                was = schema.get("table " + more[1], [])
                at = len(was) - was[::-1].index(")") - 1 if ")" in was else len(was)
                schema["table " + more[1]] = was[:at] + [","] + tokens(more[2]) + was[at:]
                columns.setdefault(more[1], []).append(more[3])
    return schema, tables, columns


def compare(was, now, rule, like=None):
    """All that is another and may not be, as text. Empty when all of it is as it has to be. `like` is the store of 0.1.3 with the same mail, which a store from
    before 0.1.3 needs."""
    wrong = []
    first, drafts, messages, calls, since = words(rule)
    old, new = number(was["head"], 60, 4), number(now["head"], 60, 4)
    if new < old or new > max(old, max(STEPS)):
        return [f"FORMAT {new}, and it was {old}"]
    schema, tables, columns = after(was["schema"], old, new)
    if old < 17 <= new and like is None:
        raise Mistake("there is nothing to compare what the steps made with")

    # ---- the schema
    for thing in sorted(set(schema) | set(now["schema"])):
        if thing not in now["schema"]:
            wrong.append(f"SCHEMA {thing} is gone" if thing in was["schema"] else f"SCHEMA {thing} was not made")
        elif thing not in schema:
            wrong.append(f"SCHEMA {thing} is new")
        elif tokens(now["schema"][thing]) != schema[thing]:
            wrong.append(f"SCHEMA {thing} is another")

    # ---- the rows
    posts = {k: r for k, r in named_rows(was, "posts").items() if r["draft"] != "0"}
    waited, waited_undo = {r["draft"] for r in posts.values()}, {r["undo"] for r in posts.values()}
    begins = {r["subject"]: r["preview"] for r in named_rows(like, "messages").values()} if like else {}
    for table in sorted(set(was["rows"]) & set(now["rows"])):
        if messages and SEARCH.fullmatch(table) and not table.endswith(("_config", "_docsize", "_content")):
            continue
        a, b = named_rows(was, table), named_rows(now, table)
        gone, more, other = [k for k in a if k not in b], [k for k in b if k not in a], {}
        for (made, c), step in AGAIN.items():
            if table == made and old < step <= new:
                a = {k: r | {c: begins.get(r["subject"])} for k, r in a.items()}
        for k in a:
            if k in b and a[k] != b[k]:
                for c, v in a[k].items():
                    if b[k].get(c) != v:
                        other.setdefault(c, []).append(k)
        # A column that was added has its first value in each row that was there.
        for c in columns.get(table, []):
            start = next((first_value(x[3]) for x in now["columns"][table] if x[0] == c), None)
            if any(b[k].get(c) != start for k in a if k in b):
                other.setdefault(c, []).append("added")
        if table == "audit":
            wrong += log_of(a, b, gone, more, other, calls, first == "back", since, accounts_of(was, now, drafts, messages))
            continue
        may = 0
        if table in ("drafts", "undos", "draft_undos"):
            may = drafts
        if messages:
            # The message itself, one place for it, how long it is for the search, and the one account that they all come to. Whether it is a letter that somebody
            # waits for is the same as for the first of all, which has the same words. None of them has a file.
            if table in ("messages", "raw", "placed") or re.fullmatch(r"(?:words|marks)_(?:docsize|content)", table):
                may = messages
            if table == "accounts":
                may = 1
            if table == "letters":
                may = messages * sum(r["subject"] == field(Text(b"first")) and k in a for k, r in named_rows(was, "messages").items())
            if table in WITH_MESSAGE:
                may = len(more)
        if table == "draft_count" and drafts and set(other) == {"last"}:
            k = other.pop("last")
            if len(k) != 1 or int(b[k[0]]["last"]) != int(a[k[0]]["last"]) + drafts:
                wrong.append("OTHER draft_count: it does not go with the drafts")
        if first == "back":
            # store/kept.blood, hold_all. The drafts that waited are there again, and what waited is gone.
            if table == "posts":
                gone = [k for k in gone if k not in posts]
            if table == "drafts":
                for c, right in ("gone", lambda k: b[k]["gone"] == "0"), ("version", lambda k: int(b[k]["version"]) == int(a[k]["version"]) + 1):
                    other[c] = [k for k in other.get(c, []) if not (k in waited and right(k))]
            if table == "undos":
                other["done"] = [k for k in other.get("done", []) if not (k in waited_undo and b[k]["done"] == "1")]
            if table == "notices":
                may = len(waited)
            if table == "updates":
                may, other = (0 if a else 1), {}
            other = {c: k for c, k in other.items() if k}
        if len(more) != may:
            wrong.append(f"OTHER {table}: {len(more)} rows are new, and it has to be {may}")
        if gone:
            wrong.append(f"OTHER {table}: {len(gone)} rows are gone")
        for c in sorted(other):
            wrong.append(f"OTHER {table}: {len(other[c])} rows have another {c}")
    for table in sorted(tables & set(now["rows"])):
        rows = named_rows(now, table)
        if table == "sign_count":
            last = max([int(k) for k in now["rows"].get("signs", {})] or [0])
            if list(rows.values()) != [{"id": "1", "last": str(last)}]:
                wrong.append("OTHER sign_count: it is not the number of the last signature")
        elif table in FILLED:
            a, b = (sorted(str({c: v for c, v in r.items() if c not in FILLED[table]}) for r in x.values()) for x in (named_rows(like, table), rows))
            if a != b:
                wrong.append(f"OTHER {table}: {len(rows)} rows were made, and they are not those that 0.1.3 made of the same mail")
        elif rows:
            wrong.append(f"OTHER {table}: {len(rows)} rows are new, and it has to be 0")

    # ---- the first 100 bytes
    pages = {n: number(now["head"], at, 4) - number(was["head"], at, 4) for n, at in (("all", 28), ("free", 36))}
    log = None if was["audit"] is None or now["audit"] is None else now["audit"] - was["audit"]
    grown = new > old or drafts or messages or first == "back" or (log and pages["all"] - pages["free"] == log)
    for name, at, n in HEAD:
        a, b = number(was["head"], at, n), number(now["head"], at, n)
        if a != b and not (grown and name in WITH_PAGES) and not (new > old and name in ("format", "schema-changes")):
            wrong.append(f"HEADER {name} is another")
    return wrong


def named_rows(store, table):
    names = [c[0] for c in store["columns"].get(table, [])]
    return {k: dict(zip(names, r)) for k, r in store["rows"].get(table, {}).items()}


def accounts_of(was, now, drafts, messages):
    """The account that each kind of command has in the log. 0 is for one that is about more than one, and for an account that was not there yet."""
    a, b = named_rows(was, "accounts"), named_rows(now, "accounts")
    reads = {next(iter(a))} | ({"0"} if messages else set()) if len(a) == 1 else {"0"}
    wrote = {r.get("account", "1") for k, r in named_rows(now, "drafts").items() if k not in named_rows(was, "drafts")} if drafts else {"1"}
    return {"write": wrote, "import": {"0"} | (set(b) - set(a)), "undo-update": {"0"}} | {x: reads for x in ("list", "drafts", "scheduled", "search")}


def log_of(a, b, gone, more, other, calls, back, since, accounts):
    """`audit`: what was there is as it was, and what is new stands last: one line for each command that the trial gave, from the time when it gave them."""
    wrong, seen = [], {}
    if gone:
        wrong.append(f"OTHER audit: {len(gone)} rows are gone")
    for c in sorted(other):
        wrong.append(f"OTHER audit: {len(other[c])} rows have another {c}")
    last = max([int(k) for k in a] or [0])
    if any(int(k) <= last for k in more):
        wrong.append("OTHER audit: a new row does not stand last")
    kinds = {tuple(field(Text(x.encode())) for x in ("owner", action, "done")): name for name, action in COMMANDS.items()}
    kinds[tuple(field(Text(x.encode())) for x in ("program", "undo-update", "ok"))] = "undo-update"
    early, elsewhere = 0, 0
    for k in more:
        name = kinds.get((b[k]["actor"], b[k]["action"], b[k]["outcome"]), "")
        seen[name] = seen.get(name, 0) + 1
        # It is in whole seconds, and the clock of the trial is read a moment before and after.
        if since and not since[0] - 2 <= int(b[k]["at"]) <= since[1] + 2:
            early += 1
        if name and b[k]["account"] not in accounts[name]:
            elsewhere += 1
    may = dict(calls, **({"undo-update": (1, 1)} if back else {}))
    if seen.get("", 0):
        wrong.append(f"OTHER audit: {seen.pop('')} rows are new, and are from no command of this trial")
    for name in sorted(set(seen) | set(may)):
        n, (least, most) = seen.get(name, 0), may.get(name, (0, 0))
        if n > most:
            wrong.append(f"OTHER audit: {n} rows are new for {name}, and the trial gave {most}")
        elif n < least:
            wrong.append(f"OTHER audit: {n} rows are new for {name}, and {least} have to be there")
    if early:
        wrong.append(f"OTHER audit: {early} new rows are from another time than the trial")
    if elsewhere:
        wrong.append(f"OTHER audit: {elsewhere} new rows have another account than that of the command")
    return wrong
