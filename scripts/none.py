#!/usr/bin/env python3
# Leaves out the second index, for a try, and asks for five minutes instead of until it is made.
def put(p, pairs):
    s = open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p, a, s.count(a))
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
put("daemon/serve.blood", [("if end is .None { h.mind_index(mut reading, bench) }", "if end is .None && h.config.pace.batch == 0 { h.mind_index(mut reading, bench) }")])
put("bench/large.blood", [("if reach.to_read == 0 && !reach.shallow && start - begun > 5_000_000_000 {", "if start - begun > 300_000_000_000 {")])
