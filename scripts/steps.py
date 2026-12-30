#!/usr/bin/env python3
"""Only for measuring: has the daemon and the process that searches say which of their steps take long. Run it in a copy of the source."""


def put(p, *pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, s.count(a), a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


CLOCK = "std.sys.Clock.now()"
put("daemon/index.blood",
    ("    if done == .Ok(true) {\n        r.more = true\n        let now: u64 = std.sys.Clock.now()\n",
     "    if done == .Ok(true) {\n        r.more = true\n        let now: u64 = std.sys.Clock.now()\n        r.step(\"feed\", now - began, 100)\n"),
    ("        let raw: Result<Vec<u8>, store.Error> = try h.store.raw(id)\n",
     "        let t0: u64 = std.sys.Clock.now()\n        let raw: Result<Vec<u8>, store.Error> = try h.store.raw(id)\n        if raw is .Ok(x) { r.step(\"  read ${x.len() / 1000} KB\", std.sys.Clock.now() - t0, 50) }\n        if raw is .Ok(x) && x.len() > 3_000_000 {\n            let (at, most, t3): (u64, u64, u64) = (0, 0, std.sys.Clock.now())\n            while at < x.len() {\n                let t4: u64 = std.sys.Clock.now()\n                at += h.store.raw_part(id, at, 1_000_000)?.len()\n                most = std.num.max(most, std.sys.Clock.now() - t4)\n            }\n            r.step(\"  the same in parts, the longest ${most / 1_000_000} ms, all\", std.sys.Clock.now() - t3, 0)\n        }\n        t0 = std.sys.Clock.now()\n"),
    ("        r.says(bench, move b)\n        if std.sys.Clock.now() >= end { break }\n",
     "        r.says(bench, move b)\n        r.step(\"  hand over\", std.sys.Clock.now() - t0, 50)\n        if std.sys.Clock.now() >= end { break }\n"),
    ("            _ => {}\n        }\n    }\n    got.len() > 0\n", "            'X' => { r.steps.push(\"far ${p.text()}\\n\") },\n            _ => {}\n        }\n    }\n    got.len() > 0\n"),
    ("/// How the process is started, or nothing", "fn Reading.step(mut r: Reading, what: str, ns: u64, ms: u64) needs { std.sys.Clock, std.sys.Fs } {\n    if ns < ms * 1_000_000 { return }\n    r.steps.push(\"${std.sys.Clock.now() / 1_000_000_000} $what: ${ns / 1_000_000} ms\\n\")\n    std.sys.Fs.write(\"steps.txt\", std.bytes.of_str(r.steps)) ?? ()\n}\n\n/// How the process is started, or nothing"),
    ("r = Reading { wires: r.wires, ", "r = Reading { steps: r.steps.clone(), wires: r.wires, "),
    ("struct Reading { wires: Wires, ", "struct Reading { steps: str = \"\", wires: Wires, "),
)
put("daemon/serve.blood",
    ("                more = h.serve_peers(board, events, mut reading, bench)\n",
     "                let t1: u64 = std.sys.Clock.now()\n                more = h.serve_peers(board, events, mut reading, bench)\n                reading.step(\"clients\", std.sys.Clock.now() - t1, 200)\n                t1 = std.sys.Clock.now()\n"),
    ("    let r: Result<actions.Output, actions.Refusal> = try h.act(mut p, a.call)\n    // It can",
     "    let t5: u64 = std.sys.Clock.now()\n    let r: Result<actions.Output, actions.Refusal> = try h.act(mut p, a.call)\n    if r is .Ok(.Found { list, .. }) {\n        let (all, most): (i64, i64) = (0, 0)\n        for x in list {\n            all += x.thread.newest.size\n            most = std.num.max(most, x.thread.newest.size)\n        }\n        reading.step(\"  a search, late $late, ${list.len()} lines with ${all / 1000} KB, the largest ${most / 1000}\", std.sys.Clock.now() - t5, 80)\n    }\n    // It can"),
    ("                h.look_at_clock()?\n                h.tell_all()\n", "                h.look_at_clock()?\n                h.tell_all()\n                reading.step(\"the rest\", std.sys.Clock.now() - t1, 100)\n"),
    ("                if end is .None { h.mind_index(mut reading, bench) }\n",
     "                let t2: u64 = std.sys.Clock.now()\n                if end is .None { h.mind_index(mut reading, bench) }\n                reading.step(\"index\", std.sys.Clock.now() - t2, 100)\n"),
)
FAR = """
priv fn Seeker.took(mut k: Seeker, what: str, since: u64) needs { std.sys.Clock, std.sys.Stdio } {
    let ns: u64 = std.sys.Clock.now() - since
    if ns < 200_000_000 { return }
    let b: Vec<u8> = frame('X')
    put_text(mut b, "$what: ${ns / 1_000_000} ms")
    k.says(move b)
}
"""
put("daemon/seeker.blood",
    ("\npriv fn Seeker.says(", FAR + "\npriv fn Seeker.says("),
    ("            match s.answers(key) {\n", "            let t0: u64 = std.sys.Clock.now()\n            let seen: store.Reply = s.answers(key)\n            k.took(\"answer\", t0)\n            match seen {\n"),
    ("            s.keep_shares(mut k.left, { => inbox.len() > 0 || std.sys.Clock.now() >= end })\n",
     "            let t1: u64 = std.sys.Clock.now()\n            s.keep_shares(mut k.left, { => inbox.len() > 0 || std.sys.Clock.now() >= end })\n            k.took(\"put in\", t1)\n"),
    ("                let next: Vec<i64> = s.to_read(MOST_AT_ONCE, BYTES_AT_ONCE)\n", "                let t2: u64 = std.sys.Clock.now()\n                let next: Vec<i64> = s.to_read(MOST_AT_ONCE, BYTES_AT_ONCE)\n                k.took(\"choose\", t2)\n"),
)

with open("store/apart.blood", "a", encoding="utf-8", newline="\n") as f:
    f.write('''
pub fn Store.raw_part(mut s: Store, id: i64, from: u64, most: u64) -> Vec<u8> needs { std.sys.Fs } fails { Error } {
    let r: bsqlite.RowSet = rows(mut s, "SELECT substr(data, ?, ?) FROM raw WHERE id = ?", [num(from.to_i64() + 1), num(most.to_i64()), num(id)])?
    if r.cell(0, 0) is .Some(v) { if v.as_blob() is .Some(b) && b.len() > 0 { return b.to_vec() } }
    fail .NotFound { what: "that part" }
}
''')
