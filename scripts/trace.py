#!/usr/bin/env python3
"""Has a copy of the source say where the time of each search goes, for a measurement: trace.py FOLDER"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def put(path, pairs):
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1: raise SystemExit(f"{path}: {s.count(a)} times: {a[:90]}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


put("daemon/index.blood", [
    ("struct Awaited { id: i64, call: actions.Call, until: u64 }", "struct Awaited { id: i64, call: actions.Call, until: u64, began: u64 = 0, trail: str = \"\" }"),
    ("damaged: u64 = 0, last: Vec<Vec<u8>> = [] }", "damaged: u64 = 0, last: Vec<Vec<u8>> = [], heard: str = \"\", lines: Vec<str> = [] }"),
    ("                r.asked = [k.clone() for k in r.asked if k != key]\n", "                let (took, counted): (i64, i64) = (p.num(), p.num())\n                r.heard.push(\" [at ${std.perf.now_ns() / 1000} ${key.replace(\"\\n\", \"/\")} took $took has $counted bytes ${p.data.len()}]\")\n                r.asked = [k.clone() for k in r.asked if k != key]\n"),
])
put("daemon/seeker.blood", [
    ("            let said: store.Reply = s.answers(key)\n", "            let t0: u64 = std.perf.now_ns()\n            let said: store.Reply = s.answers(key)\n            let t1: u64 = std.perf.now_ns()\n"),
    ("            let have: i64 = s.index_has()\n", "            let have: i64 = s.index_has()\n            let t2: u64 = std.perf.now_ns()\n"),
    ("                    for id in list { put_num(mut b, id) }\n                }\n            }\n", "                    for id in list { put_num(mut b, id) }\n                }\n            }\n            put_num(mut b, ((t1 - t0) / 1000).to_i64())\n            put_num(mut b, ((t2 - t1) / 1000).to_i64())\n"),
])
put("daemon/serve.blood", [
    ("until: std.sys.Clock.now() + LOOK_NS }) }", "until: std.sys.Clock.now() + LOOK_NS, began: std.perf.now_ns() }) }"),
    ("    let r: Result<actions.Output, actions.Refusal> = try h.act(mut p, a.call)\n    if h.store.had_part()", "    let t0: u64 = std.perf.now_ns()\n    let r: Result<actions.Output, actions.Refusal> = try h.act(mut p, a.call)\n    a.trail.push(\" (pass from ${(t0 - a.began) / 1000} took ${(std.perf.now_ns() - t0) / 1000})\")\n    p.awaited = .Some(a.clone())\n    if h.store.had_part()"),
    ("    p.awaited = .None\n    p.say(reply(a.id, r))\n", "    p.awaited = .None\n    if a.call is .SearchThreads { query, best, count, .. } {\n        reading.lines.push(\"TRACE $best '$query' all ${(std.perf.now_ns() - a.began) / 1000} began ${a.began / 1000}${a.trail}${reading.heard}\")\n        if count {\n            for l in reading.lines { let _: Option<i64> = try h.store.log(\"program\", \"read-all-mail\", 0, l, sync.wall_seconds()) }\n            reading.lines = []\n        }\n    }\n    reading.heard = \"\"\n    p.say(reply(a.id, r))\n"),
])

put("store/apart.blood", [
    ("there: Set<i64> = Set.new(), gone", "spent: str = \"\", there: Set<i64> = Set.new(), gone"),
    ("// ---- the store of the daemon\n", "pub fn Store.spends(mut s: Store, t: str) { s.apart.spent = t.clone() }\npub fn Store.spent(s: Store) -> str { s.apart.spent.clone() }\n\n// ---- the store of the daemon\n"),
])
put("actions/perform.blood", [
    ("    let found: Vec<store.ThreadRow> = if limit == 0 { [] } else if best { s.best_threads(q, within, limit, now, true)? }", "    let a0: u64 = std.perf.now_ns()\n    let (read, parse, say, name): (u64, u64, u64, u64) = (0, 0, 0, 0)\n    let found: Vec<store.ThreadRow> = if limit == 0 { [] } else if best { s.best_threads(q, within, limit, now, true)? }"),
    ("    let list: Vec<Hit> = []\n    let left: i64 = MOST_LOOKED_AT\n", "    let a1: u64 = std.perf.now_ns()\n    let list: Vec<Hit> = []\n    let left: i64 = MOST_LOOKED_AT\n"),
    ("                let raw: Vec<u8> = s.raw(t.id)?\n                let m: core.Message = parsed(raw)?\n                why = m.excerpt(raw, q, mut text, s.looks_deep())\n", "                let b0: u64 = std.perf.now_ns()\n                let raw: Vec<u8> = s.raw(t.id)?\n                let b1: u64 = std.perf.now_ns()\n                let m: core.Message = parsed(raw)?\n                let b2: u64 = std.perf.now_ns()\n                why = m.excerpt(raw, q, mut text, s.looks_deep())\n                read += b1 - b0\n                parse += b2 - b1\n                say += std.perf.now_ns() - b2\n"),
    ("    let total: Option<u64> = if count { .Some(s.count_threads(q, within)?) } else { .None }\n    .Found", "    let a2: u64 = std.perf.now_ns()\n    let total: Option<u64> = if count { .Some(s.count_threads(q, within)?) } else { .None }\n    s.spends(\" {find ${(a1 - a0) / 1000} rows ${(a2 - a1) / 1000} read ${read / 1000} parse ${parse / 1000} say ${say / 1000} bytes ${MOST_LOOKED_AT - left} text ${core.MOST_OF_ALL - text} n ${found.len()} count ${(std.perf.now_ns() - a2) / 1000}}\")\n    let _ = name\n    .Found"),
])
put("daemon/serve.blood", [("took ${(std.perf.now_ns() - t0) / 1000})\")", "took ${(std.perf.now_ns() - t0) / 1000})${h.store.spent()}\")")])

