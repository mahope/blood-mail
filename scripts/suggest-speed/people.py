#!/usr/bin/env python3
"""Adds invented people and earlier searches to a store made by `bench fill`. Usage: people.py STORE COUNT"""
import random
import sqlite3
import sys

db = sqlite3.connect(sys.argv[1])
want = int(sys.argv[2])
r = random.Random(1)
first = "Søren Bjørn Åse Clara Bo Lise Emma Ida Nora Viggo Magnus Jonas Oskar Paula Karen Signe Thomas Thea Peter Prim".split()
last = "Holm Lind Lindahl Møller Berg Krogh Skov Dahl Friis Birch Lund Ravn Green Sand Storm Holst Nygaard Thorup".split()
plain = str.maketrans({"ø": "o", "å": "a", "æ": "e", "Å": "a"})
accounts = [x[0] for x in db.execute("SELECT id FROM accounts")]
had = db.execute("SELECT count(*) FROM people").fetchone()[0]
rows = []
for n in range(max(want - had, 0)):
    a, b = r.choice(first), r.choice(last)
    at = f"{a}.{b}{n}".lower().translate(plain)
    # Two in ten have mail from the owner, and half of those never answered.
    wrote = 1_700_000_000 + r.randrange(10**8) if n % 5 == 0 else 0
    got = 0 if n % 10 == 0 else 1_600_000_000 + r.randrange(2 * 10**8)
    rows.append((r.choice(accounts), f"{at}@example.test", f"{a} {b}", f" {a.lower()} {b.lower()} {at.replace('.', ' ')} @example @test", wrote, got))
db.executemany("INSERT INTO people(account, address, name, find, wrote, got) VALUES(?, ?, ?, ?, ?, ?)", rows)
db.executemany("INSERT INTO searches(id, key, query) VALUES(?, ?, ?)", [(i + 1, f"word{i} from:person{i}", f"word{i} from:person{i}") for i in range(200)])
db.commit()
for t in ("messages", "people", "searches"):
    print(t, db.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
print("written to", db.execute("SELECT count(*) FROM people WHERE wrote > 0").fetchone()[0])
db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
