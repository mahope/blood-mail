"""Compares ALL that is in two stores, field by field: mail, folders, flags, drafts, what waits, attachments, settings, the search words and the log of
what was done. count.py asks it. The file as a whole cannot be compared where a version has had the store open, because each command writes a line in
`audit`. Where no version had it open, the sum of the file is what counts, and the guest compares that.

What may be another than before is written down here, and nothing else may:
  a command of the trial       new lines at the end of `audit`, of the kind that this command writes, and not more of them than the guest gave commands
  +draft:SUBJECT=TEXT          one new draft with its two lines for undoing, and the number of the last draft
  +message:SUBJECT             one new message in an account of its own. Then the tables of the search words are not compared, but all others are
  back                         what store/kept.blood does to a copy before it is used again
  a newer format               exactly the tables, columns and indexes in STEPS. A new column has its first value in each old row

In the first 100 bytes of the file nothing may be another, but for the numbers that go with a page that was added for what is above.
"""
import hashlib
import re

# What each step of store/schema.blood adds: tables, columns and indexes.
STEPS = {
    15: ({"files", "draft_files"}, {"drafts": ["files"], "draft_undos": ["files"], "servers": ["largest"], "outlets": ["largest"]}, {"draft_files_draft", "files_hash", "files_sort", "files_size"}),
    16: ({"snoozes", "snooze_undos", "letters", "letter_undos", "watches"}, {"posts": ["at", "remind"], "drafts": ["remind"], "draft_undos": ["remind"]}, {"snooze_undos_undo", "snooze_undos_thread", "letter_undos_undo"}),
    17: (set(), {}, set()),
    18: ({"sign_pictures", "sign_count"}, {"signs": ["name"], "sign_uses": ["sign"], "drafts": ["sign"], "draft_undos": ["sign"]}, set()),
}
# These are made from the mail by the step, so there is nothing to compare them with. All other new tables are empty, but for `sign_count`.
FILLED = {"files", "letters"}
# The step to 17 writes the beginning of each message again, and changes no table.
AGAIN = {("messages", "preview"): 17}

COMMANDS = {"list": "list-threads", "drafts": "list-drafts", "scheduled": "list-scheduled", "search": "search", "write": "write-draft", "import": "import"}
SEARCH = re.compile(r"(?:words|marks)_(?:data|idx|docsize|config|content)")
WITH_MESSAGE = {"accounts", "folders", "tallies", "messages", "raw", "placed", "thread_links", "people", "letters", "files"}

HEAD = [("name", 0, 16), ("page-size", 16, 2), ("write-format", 18, 1), ("read-format", 19, 1), ("reserved", 20, 1), ("fractions", 21, 3), ("changes", 24, 4), ("pages", 28, 4),
        ("first-free", 32, 4), ("free", 36, 4), ("schema-changes", 40, 4), ("schema-format", 44, 4), ("cache", 48, 4), ("vacuum", 52, 4), ("letters", 56, 4), ("format", 60, 4),
        ("vacuum-steps", 64, 4), ("application", 68, 4), ("rest", 72, 20), ("changes-of-pages", 92, 4), ("engine", 96, 4)]
WITH_PAGES = {"changes", "pages", "first-free", "free", "changes-of-pages", "engine"}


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
    """The rule of a store: how it begins, and then what is added and how often each command was given."""
    first, *more = rule.split(" ")
    drafts = sum(x.startswith("+draft:") for x in more)
    messages = sum(x.startswith("+message:") for x in more)
    calls = {}
    for x in more:
        if x.startswith("calls:"):
            calls = {k: int(n) for k, n in (y.split("=") for y in x.removeprefix("calls:").split(","))}
    return first, drafts, messages, calls


def compare(was, now, rule):
    """All that is another and may not be, as text. Empty when all of it is as it has to be."""
    wrong = []
    first, drafts, messages, calls = words(rule)
    old, new = number(was["head"], 60, 4), number(now["head"], 60, 4)
    if new < old or new > max(old, max(STEPS)):
        return [f"FORMAT {new}, and it was {old}"]
    tables, columns, indexes = set(), {}, set()
    for step in range(old + 1, new + 1):
        t, c, i = STEPS[step]
        tables |= t
        indexes |= i
        for table, names in c.items():
            columns.setdefault(table, []).extend(names)

    # ---- the schema
    named = {f"table {t}" for t in tables} | {f"index {i}" for i in indexes}
    for thing in sorted(set(was["schema"]) | set(now["schema"]) | named):
        if thing not in now["schema"]:
            wrong.append(f"SCHEMA {thing} is gone" if thing in was["schema"] else f"SCHEMA {thing} was not made")
        elif thing not in was["schema"]:
            if thing not in named:
                wrong.append(f"SCHEMA {thing} is new")
        elif was["schema"][thing] != now["schema"][thing] and not (thing.startswith("table ") and thing[6:] in columns):
            wrong.append(f"SCHEMA {thing} is another")
    for table, names in columns.items():
        if table in was["columns"] and table in now["columns"]:
            a, b = was["columns"][table], now["columns"][table]
            if b[:len(a)] != a or [c[0] for c in b[len(a):]] != names:
                wrong.append(f"SCHEMA table {table} has other columns than it has to have")

    # ---- the rows
    posts = {k: r for k, r in named_rows(was, "posts").items() if r["draft"] != "0"}
    waited, waited_undo = {r["draft"] for r in posts.values()}, {r["undo"] for r in posts.values()}
    for table in sorted(set(was["rows"]) & set(now["rows"])):
        if messages and SEARCH.fullmatch(table):
            continue
        a, b = named_rows(was, table), named_rows(now, table)
        gone, more, other = [k for k in a if k not in b], [k for k in b if k not in a], {}
        for k in a:
            if k in b and a[k] != b[k]:
                for c, v in a[k].items():
                    if b[k].get(c) != v and not old < AGAIN.get((table, c), 0) <= new:
                        other.setdefault(c, []).append(k)
        # A column that was added has its first value in each row that was there.
        for c in columns.get(table, []):
            start = next((first_value(x[3]) for x in now["columns"][table] if x[0] == c), None)
            if any(b[k].get(c) != start for k in a if k in b):
                other.setdefault(c, []).append("added")
        if table == "audit":
            wrong += log_of(a, b, gone, more, other, calls, first == "back")
            continue
        may = 0
        if table in ("drafts", "undos", "draft_undos"):
            may = drafts
        if messages and table in WITH_MESSAGE:
            # The message itself, and one place for it. Of the rest there can be more than one.
            may = messages if table in ("messages", "raw", "placed") else len(more)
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
        elif table not in FILLED and rows:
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


def log_of(a, b, gone, more, other, calls, back):
    """`audit`: what was there is as it was, and what is new stands last and is from a command that the trial gave."""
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
    for k in more:
        name = kinds.get((b[k]["actor"], b[k]["action"], b[k]["outcome"]), "")
        seen[name] = seen.get(name, 0) + 1
    may = dict(calls, **({"undo-update": 1} if back else {}))
    for name, n in sorted(seen.items()):
        if not name:
            wrong.append(f"OTHER audit: {n} rows are new, and are from no command of this trial")
        elif n > may.get(name, 0):
            wrong.append(f"OTHER audit: {n} rows are new for {name}, and the trial gave {may.get(name, 0)}")
    return wrong
