#!/usr/bin/env python3
# Changes the daemon for a try: clocks in its main loop, no second index at all, or one that is read to its end before anybody else gets a turn.
import sys
which = sys.argv[1]
p = "daemon/serve.blood"
s = open(p).read()
MIND = "                if end is .None { h.mind_index(mut reading, bench) }\n"
assert s.count(MIND) == 1
if which == "clocks":
    s = s.replace(MIND, "                let w0: u64 = std.sys.Clock.now()\n                if w0 - woke > 50_000_000 { jot(\"loop ${(w0 - woke) / 1_000_000} ms\") }\n" + MIND + "                let w1: u64 = std.sys.Clock.now()\n                if w1 - w0 > 20_000_000 { jot(\"index ${(w1 - w0) / 1_000_000} ms\") }\n")
    a = "                if got is .Err(e) && !e.is_interrupted() { fail failed(\"cannot wait for clients\") }\n"
    assert s.count(a) == 1
    s = s.replace(a, a + "                woke = std.sys.Clock.now()\n")
    a = "            let tended: i64 = 0\n"
    assert s.count(a) == 1
    s = s.replace(a, a + "            let woke: u64 = std.sys.Clock.now()\n")
    s += "\nfn jot(what: str) needs { std.sys.Fs, std.sys.Clock } { let _ = try std.sys.Fs.write(\"/tmp/why/${std.time.wall_ns()}\", std.bytes.of_str(what)) }\n"
if which == "without":
    s = s.replace(MIND, "                if end is .None && h.config.pace.batch == 0 { h.mind_index(mut reading, bench) }\n")
if which == "broken":
    s = s.replace(MIND, MIND + "                while end is .None && (reading.more || bench.with({ mut b => b.busy })) { h.mind_index(mut reading, bench) }\n")
open(p, "w").write(s)
