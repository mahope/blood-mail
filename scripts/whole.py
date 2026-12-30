#!/usr/bin/env python3
# Notes where the time of a search goes, for a try, and lets the bench ask for everything that is typed without a daemon.
import re
def put(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a, s.count(a))
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
def add(p, text):
    s = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8", newline="\n").write(s + text)
s = open("store/db.blood", encoding="utf-8").read()
s, n = re.subn(r"(pub [a-z]+ struct Store \{.*?priv bursts: Vec<Burst> = \[\])", r"\1, pub spent: Vec<(str, u64)> = []", s, count=1)
assert n == 1
open("store/db.blood", "w", encoding="utf-8", newline="\n").write(s)
add("store/deep.blood", '''
/// Notes how long something took since `from`.
pub fn Store.note(mut s: Store, what: str, from: u64) { s.spent.push((what.clone(), std.perf.now_ns() - from)) }

/// What was noted since the last time.
pub fn Store.noted(mut s: Store) -> Vec<(str, u64)> { std.mem.replace(mut s.spent, []) }
''')
put("store/deep.blood", [
    ("                let r: bsqlite.RowSet = d.rows(sql, given)?\n", "                let t0: u64 = std.perf.now_ns()\n                let r: bsqlite.RowSet = d.rows(sql, given)?\n                s.note(\"piece\", t0)\n"),
    ("        if terms.len() > 1 && split.len() > 0 { for way in ways { for id in d.in_shares(way, from, to)? { out.push(id) } } }\n", "        let t1: u64 = std.perf.now_ns()\n        if terms.len() > 1 && split.len() > 0 { for way in ways { for id in d.in_shares(way, from, to)? { out.push(id) } } }\n        s.note(\"shares\", t1)\n"),
])
put("store/search.blood", [
    ("    ints(mut s, \"$sql ORDER BY rowid DESC\", given)?\n", "    let t0: u64 = std.perf.now_ns()\n    let got: Vec<i64> = ints(mut s, \"$sql ORDER BY rowid DESC\", given)?\n    s.note(\"first\", t0)\n    got\n"),
])
put("store/best.blood", [
    ("            if s.near_word(w) is .Some(read) {\n", "            let t0: u64 = std.perf.now_ns()\n            let near: Option<str> = s.near_word(w)\n            s.note(\"near\", t0)\n            if near is .Some(read) {\n"),
])
put("actions/perform.blood", [
    ("    let found: Vec<store.ThreadRow> = if limit == 0 { [] } else if best { s.best_threads(q, within, limit, now)? } else { s.search_threads(q, within, before, limit)? }\n    // Another", "    let t0: u64 = std.perf.now_ns()\n    let found: Vec<store.ThreadRow> = if limit == 0 { [] } else if best { s.best_threads(q, within, limit, now)? } else { s.search_threads(q, within, before, limit)? }\n    s.note(\"FIND\", t0)\n    // Another"),
    ("    let meant: Vec<store.Meant> = []\n    if who.owner && q.terms.len() > 0", "    let meant: Vec<store.Meant> = []\n    let t1: u64 = std.perf.now_ns()\n    if who.owner && q.terms.len() > 0"),
    ("    let list: Vec<Hit> = []\n    let left: i64 = MOST_LOOKED_AT\n", "    s.note(\"MEANT\", t1)\n    let t2: u64 = std.perf.now_ns()\n    let list: Vec<Hit> = []\n    let left: i64 = MOST_LOOKED_AT\n"),
    ("            if why is .None && t.newest.files > 0 && s.is_in_file(t.newest.id, q) { why = .Some(in_a_file(mut s, t.newest.id)?) }\n", "            let t3: u64 = std.perf.now_ns()\n            if why is .None && t.newest.files > 0 && s.is_in_file(t.newest.id, q) { why = .Some(in_a_file(mut s, t.newest.id)?) }\n            s.note(\"infile\", t3)\n"),
    ("    .Found { list, drafts, meant, total: if count { .Some(s.count_threads(q, within)?) } else { .None }, reach: s.reach(q, within)? }\n}\n\npriv fn bring_in", "    s.note(\"SHOW\", t2)\n    .Found { list, drafts, meant, total: if count { .Some(s.count_threads(q, within)?) } else { .None }, reach: s.reach(q, within)? }\n}\n\npriv fn bring_in"),
])
add("bench/large.blood", '''
/// Asks as [[ask_all]] does, without a daemon, and says for each key where the time went.
priv fn profile(path: str, index: str) needs { std.sys.Fs, std.sys.Stdio } fails { store.Error } {
    let s: store.Store = store.Store.open(path)?
    defer s.close()
    let start: u64 = std.perf.now_ns()
    if !s.open_search(index) { fail .Invalid { why: "the index does not open" } }
    say("the index was opened in ${ms(std.perf.now_ns() - start)}")?
    let _ = s.to_read(1, 1)
    for best in [false, true] { for text in LARGE_TYPED.split("|") {
        let end: u64 = 0
        while end < text.len() {
            end += std.text.scalar_len(text.byte(end))
            let q: Result<core.Query, core.BadQuery> = try core.parse_query(text[0..end])
            if q is .Err(_) { continue }
            for turn in 0..3 {
                let _ = s.noted()
                start = std.perf.now_ns()
                let _ = ask(mut s, .SearchThreads { query: text[0..end].clone(), before: .None, limit: 9, count: false, best })?
                let whole: u64 = std.perf.now_ns() - start
                let sums: Map<str, (u64, u64, u64)> = Map.new()
                for (what, ns) in s.noted() {
                    let (n, sum, most): (u64, u64, u64) = sums.get_cloned(what) ?? (0, 0, 0)
                    let _ = sums.insert(what.clone(), (n + 1, sum + ns, std.num.max(most, ns)))
                }
                let line: str = "KEY\\t${if best { "best" } else { "new" }}\\t${text[0..end]}\\t$turn\\t${whole / 1000}"
                for what in ["FIND", "MEANT", "SHOW", "first", "piece", "shares", "near", "infile"] {
                    let (n, sum, most): (u64, u64, u64) = sums.get_cloned(what) ?? (0, 0, 0)
                    line.push("\\t$what $n ${sum / 1000} ${most / 1000}")
                }
                say(line)?
            }
        }
    } }
}
''')
put("bench/bench.blood", [("        \"ask-large\" => ask_large(a[1])?\n", "        \"ask-large\" => ask_large(a[1])?\n        \"profile\" => profile(a[1], a[2])?\n")])

# A piece with 4096 = 16 * 16 * 16 rows is one part in the end, because the engine puts 16 parts together each time.
put("store/deep.blood", [("priv const PIECE_MESSAGES: i64 = 2048\n", "priv const PIECE_MESSAGES: i64 = 4096\n"), ("priv const PIECE_BYTES: i64 = 8_388_608\n", "priv const PIECE_BYTES: i64 = 1_000_000_000\n")])
