#!/usr/bin/env python3
# Puts clocks in the daemon and in two of its tests, for a try. Each time goes to a file of its own.
import re
def put(p, pairs):
    s = open(p).read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a, s.count(a))
        s = s.replace(a, b)
    open(p, "w").write(s)
NOTE = "\nfn note(what: str) needs { std.sys.Fs, std.sys.Clock } { let _ = try std.sys.Fs.write(\"/tmp/why/${std.time.wall_ns()}\", std.bytes.of_str(what)) }\n"
put("daemon/serve.blood", [
    ("                h.mind_index(mut reading, bench)\n", "                let w0: u64 = std.sys.Clock.now()\n                if w0 - woke > 100_000_000 { note(\"loop ${(w0 - woke) / 1_000_000} ms\") }\n                h.mind_index(mut reading, bench)\n                let w1: u64 = std.sys.Clock.now()\n                if w1 - w0 > 20_000_000 { note(\"index ${(w1 - w0) / 1_000_000} ms\") }\n"),
    ("                if got is .Err(e) && !e.is_interrupted() { fail failed(\"cannot wait for clients\") }\n", "                if got is .Err(e) && !e.is_interrupted() { fail failed(\"cannot wait for clients\") }\n                woke = std.sys.Clock.now()\n"),
    ("            let tended: i64 = 0\n", "            let tended: i64 = 0\n            let woke: u64 = std.sys.Clock.now()\n"),
])
s = open("daemon/serve.blood").read(); open("daemon/serve.blood", "w").write(s + NOTE)
s = open("daemon/index.blood").read()
a = "        if !h.store.open_search(path) { return }\n"
assert s.count(a) == 1
s = s.replace(a, "        let o: u64 = std.sys.Clock.now()\n" + a + "        note(\"open ${(std.sys.Clock.now() - o) / 1_000_000} ms\")\n")
a = "needs { own.Guard, std.sys.Fs, std.sys.Net } {\n    // A version"
assert s.count(a) == 1
s = s.replace(a, a.replace("std.sys.Net", "std.sys.Net, std.sys.Clock"))
a = "        h.store.keep_words(done)\n"
assert s.count(a) == 1
s = s.replace(a, "        let k: u64 = std.sys.Clock.now()\n" + a + "        if std.sys.Clock.now() - k > 20_000_000 { note(\"put ${done.len()} messages, ${(std.sys.Clock.now() - k) / 1_000_000} ms\") }\n")
open("daemon/index.blood", "w").write(s)
put("daemon/daemon_tests.blood", [("                    r.len() == 9 && r[1].len() > 3_000_000", "                    note(\"LARGE lines ${r.len()} one $one took $took last ${r[r.len() - 1].len()}\")\n                    r.len() == 9 && r[1].len() > 3_000_000")])
put("daemon/later_tests.blood", [("                up && rests && early == 0 && [x.draft", "                note(\"LATER up $up rests $rests early $early late $late list ${[x.draft for x in list] == [near.draft, far.draft]} sent ${fake.sent(b).len()}\")\n                up && rests && early == 0 && [x.draft")])
