#!/usr/bin/env python3
# Tries whether one file with words can be made while another is searched: by a task in the same program, and by a process of its own.
def put(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a, s.count(a))
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
open("store/two.blood", "w", encoding="utf-8", newline="\n").write('''namespace store

/// Makes a file with the words of these texts, a few at a time, as the second index does.
pub fn make_piece(path: str, texts: Vec<str>) needs { std.sys.Fs } fails { Error } {
    for end in ["", "-wal", "-shm"] { let _ = try std.sys.Fs.remove("$path$end") }
    let _ = try std.sys.Fs.write(path, [])
    let r: Result<bsqlite.Database, bsqlite.Error> = try bsqlite.Database.open_rw_trusted(path)
    match move r {
        .Err(e) => fail from_engine(e),
        .Ok(db) => {
            let done: Result<(), Error> = try fill_piece(mut db, texts)
            bsqlite.Database.close(move db)
            done?
        }
    }
}

priv fn fill_piece(mut db: bsqlite.Database, texts: Vec<str>) needs { std.sys.Fs } fails { Error } {
    piece_script(mut db, "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA cache_size=-16384;")?
    piece_script(mut db, "CREATE VIRTUAL TABLE p USING fts5(body, content='', contentless_delete=1, tokenize='unicode61 remove_diacritics 0');")?
    let i: u64 = 0
    while i < texts.len() {
        piece_script(mut db, "BEGIN IMMEDIATE")?
        for n in i..std.num.min(i + 8, texts.len()) {
            let r: Result<i64, bsqlite.Error> = try db.exec_params("INSERT INTO p(rowid, body) VALUES(?, ?)", [num(n.to_i64() + 1), txt(texts[n])])
            if r is .Err(e) { fail from_engine(e) }
        }
        piece_script(mut db, "COMMIT")?
        i += 8
    }
}

priv fn piece_script(mut db: bsqlite.Database, sql: str) needs { std.sys.Fs } fails { Error } {
    let r: Result<bsqlite.Outcome, bsqlite.Error> = try db.exec(sql)
    if r is .Err(e) { fail from_engine(e) }
}

/// Looks for each of these in a file that is made already, again and again, until it is `enough`. How long each took.
pub fn ask_piece(path: str, words: Vec<str>, enough: || -> bool) -> Vec<u64> needs { std.sys.Fs } fails { Error } {
    let r: Result<bsqlite.Database, bsqlite.Error> = try bsqlite.Database.open_rw_trusted(path)
    match move r {
        .Err(e) => fail from_engine(e),
        .Ok(db) => {
            let done: Result<Vec<u64>, Error> = try {
                piece_script(mut db, "PRAGMA journal_mode=WAL; PRAGMA cache_size=-16384;")?
                let out: Vec<u64> = []
                while !enough() { for w in words {
                    let from: u64 = std.perf.now_ns()
                    let got: Result<bsqlite.RowSet, bsqlite.Error> = try db.query_params("SELECT rowid FROM p WHERE p MATCH ?", [txt("\\"$w\\"*")])
                    if got is .Err(e) { fail from_engine(e) }
                    out.push(std.perf.now_ns() - from)
                } }
                out
            }
            bsqlite.Database.close(move db)
            done?
        }
    }
}
''')
s = open("bench/large.blood", encoding="utf-8").read()
s += '''
priv const TWO_WORDS: str = "faktura|meet|kun|report|zzxxyy|sommer|b|weekend"

/// The texts of one piece.
priv fn piece_texts(seed: u64) -> Vec<str> {
    let words: gen.Words = gen.Words.new()
    let r: std.rand.Rng = std.rand.seeded(seed)
    [std.text.join(text_of(words, mut r, 60, 400, false), " ") for _ in 0..4096u64]
}

priv fn two_make(path: str) needs { std.sys.Fs, std.sys.Stdio } fails { store.Error } {
    let texts: Vec<str> = piece_texts(2)
    let from: u64 = std.perf.now_ns()
    store.make_piece(path, texts)?
    say("made a piece in ${(std.perf.now_ns() - from) / 1_000_000} ms")?
}

/// Looks for words in the one for so many seconds, or while a task makes the other.
priv fn two_ask(path: str, seconds: u64, other: str) needs { std.sys.Clock, std.sys.Fs, std.sys.Stdio, std.tasks.Tasks } fails { store.Error } {
    let words: Vec<str> = TWO_WORDS.split("|")
    let over: std.sync.Atomic<bool> = std.sync.Atomic.new<bool>(other.len() == 0)
    let end: u64 = std.perf.now_ns() + seconds * 1_000_000_000
    let went: std.sync.Atomic<u64> = std.sync.Atomic.new<u64>(0)
    let texts: Vec<str> = if other.len() > 0 { piece_texts(2) } else { [] }
    let got: Result<Vec<u64>, store.Error> = .Ok([])
    scope {
        let t: std.tasks.Task<(), std.tasks.NoError> = fork {
            if other.len() > 0 {
                let from: u64 = std.perf.now_ns()
                let r: Result<(), store.Error> = try store.make_piece(other, texts)
                went.store(if r is .Ok(_) { (std.perf.now_ns() - from) / 1_000_000 } else { 0 }, .Release)
                over.store(true, .Release)
            }
        }
        got = try store.ask_piece(path, words, { || over.load(.Acquire) && std.perf.now_ns() >= end })
        std.tasks.Task.join_ok(move t)
    }
    if other.len() > 0 { say("a task made the other in ${went.load(.Acquire)} ms")? }
    spread(if other.len() > 0 { "searches while a task makes another" } else { "searches" }, got?)?
}
'''
open("bench/large.blood", "w", encoding="utf-8", newline="\n").write(s)
put("bench/bench.blood", [("        \"ask-large\" => ask_large(a[1])?\n", "        \"ask-large\" => ask_large(a[1])?\n        \"two-make\" => two_make(a[1])?\n        \"two-ask\" => two_ask(a[1], 20, \"\")?\n        \"two-both\" => two_ask(a[1], 1, a[2])?\n")])
