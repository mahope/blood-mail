#!/usr/bin/env python3
"""Lets the window say when it has drawn what a step asked for: window-clock.py app/window.blood

The same lines go into every version that is measured. They are not in the program."""
import sys

p = sys.argv[1]
t = open(p, encoding='utf8').read()
for a, b in [
    ('    let first: bool = timed\n', '    let first: bool = timed\n    let (since, seen): (i64, str) = (0, "")\n'),
    ('        if first && s.items.len() > 0 {\n', '''        if timed && since != 0 {
            // The turn that has just ended drew this.
            let now: str = "lines ${s.items.len()} hits ${s.hits.len()} for ${s.hits_for.len()} of ${s.typed.len()} letters ${s.letters.len()} open ${s.open} counted ${s.total is .Some(_)} unnamed ${[it.message for it in s.items if it.who == ""].len()}"
            if now != seen {
                seen = now.clone()
                std.sys.Stdio.eprintln("seen after ${(std.time.wall_ns() - since) / 1000} us: $now")
            }
        }
        if first && s.items.len() > 0 {
'''),
    ('                pressed = std.time.wall_ns()\n', '                pressed = std.time.wall_ns()\n                since = pressed\n                seen = ""\n                std.sys.Stdio.eprintln("begin ${script[next].name()}")\n'),
]:
    assert t.count(a) == 1, (t.count(a), a)
    t = t.replace(a, b)
open(p, 'w', encoding='utf8').write(t)
