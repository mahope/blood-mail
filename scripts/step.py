#!/usr/bin/env python3
# Puts clocks in each step with the second index, for a try. scripts/step.py KB: a checkpoint when the log has so many KB.
import sys
KB = int(sys.argv[1])
def put(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a, s.count(a))
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
put("store/deep.blood", [
    ("PRAGMA synchronous=NORMAL; PRAGMA cache_size=-16384;", "PRAGMA synchronous=NORMAL; PRAGMA cache_size=-16384; PRAGMA wal_autocheckpoint=0;"),
    ("    s.keep_shares(mut left, { => false })\n", "    s.keep_shares(mut left, { => false }, { _ => })\n"),
    ("pub fn Store.keep_shares(mut s: Store, mut left: Vec<Share>, enough: || -> bool) needs", "pub fn Store.keep_shares(mut s: Store, mut left: Vec<Share>, enough: || -> bool, note: |str| -> ()) needs"),
    ('''        d.script("BEGIN IMMEDIATE")?
        let r: Result<(), Error> = try {
            while true {
                let next: Option<Share> = try left.pop()
''', '''        d.script("BEGIN IMMEDIATE")?
        note("begin")
        let r: Result<(), Error> = try {
            while true {
                let next: Option<Share> = try left.pop()
'''),
    ('''                if enough() { break }
            }
        }
        d.ends(r)?
        true
''', '''                if enough() { break }
            }
            note("put")
            d.script("SAVEPOINT s; RELEASE s")?
            note("words")
        }
        d.ends(r)?
        note("commit")
        let log: Option<std.sys.Stat> = try std.sys.Fs.stat("${d.path}-wal")
        if log is .Some(st) && st.len >= %d {
            d.script("PRAGMA wal_checkpoint(TRUNCATE)")?
            note("checkpoint")
        }
        true
''' % (KB * 1024)),
])
put("daemon/index.blood", [
    ('''        h.store.keep_shares(mut r.left, { => std.sys.Clock.now() >= end })
''', '''        let last: u64 = std.sys.Clock.now()
        let line: str = "STEP"
        h.store.keep_shares(mut r.left, { => std.sys.Clock.now() >= end }, { what =>
            let n: u64 = std.sys.Clock.now()
            line.push(" $what ${(n - last) / 1_000_000}")
            last = n
        })
        r.jots(line, false)
'''),
    ('''    let next: Vec<(i64, Vec<u8>)> = []
''', '''    let next: Vec<(i64, Vec<u8>)> = []
    let from: u64 = std.sys.Clock.now()
'''),
    ('''    if next.len() == 0 {
''', '''    r.jots("HAND ${(std.sys.Clock.now() - from) / 1_000_000}", next.len() == 0 && r.any)
    if next.len() == 0 {
'''),
    (", until: u64 = 0 }", ", until: u64 = 0, jotted: Vec<str> = [], sheet: u64 = 0 }"),
])
s = open("daemon/index.blood", encoding="utf-8").read()
s += '''
/// Keeps what was measured, and writes it down now and then.
fn Reading.jots(mut r: Reading, line: str, now: bool) needs { std.sys.Fs } {
    r.jotted.push(line.clone())
    if r.jotted.len() < 200 && !now { return }
    let _ = try std.sys.Fs.write("steps-${r.sheet}.txt", std.bytes.of_str(std.text.join(r.jotted, "\\n")))
    r.jotted = []
    r.sheet += 1
}
'''
open("daemon/index.blood", "w", encoding="utf-8", newline="\n").write(s)
MIND = "                if end is .None { h.mind_index(mut reading, bench) }\n"
WAIT = "                if got is .Err(e) && !e.is_interrupted() { fail failed(\"cannot wait for clients\") }\n"
put("daemon/serve.blood", [
    (MIND, "                if std.sys.Clock.now() - woke > 60_000_000 { reading.jots(\"LOOP ${(std.sys.Clock.now() - woke) / 1_000_000}\", false) }\n" + MIND),
    (WAIT, WAIT + "                woke = std.sys.Clock.now()\n"),
    ("            let tended: i64 = 0\n", "            let tended: i64 = 0\n            let woke: u64 = std.sys.Clock.now()\n"),
])
