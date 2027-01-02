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
