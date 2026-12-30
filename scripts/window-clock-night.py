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
    # Each turn in four parts: what came in, what is to be shown, the drawing of it, and the rest of our own work.
    ('    while r.next(mut s, { s, mut sh =>\n', '    let (came, builds, built, taken): (u64, u64, u64, u64) = (0, 0, 0, 0)\n    while r.next(mut s, { s, mut sh =>\n'),
    ('    }, { _, s, mut v => if s.awaits_size() { blank_page(s, mut v) } else { draw(s, t, mut v) } }, { mut s, move m, mut k =>\n', """    }, { _, s, mut v =>
        builds = std.sys.Clock.now()
        if s.awaits_size() { blank_page(s, mut v) } else { draw(s, t, mut v) }
        built = std.sys.Clock.now()
    }, { mut s, move m, mut k =>
        if came == 0 { came = std.sys.Clock.now() }
        taken += 1
"""),
    ('    }) {\n        if gets_size(mut s, mut r) {\n', """    }) {
        let back: u64 = std.sys.Clock.now()
        let (events, build, paint): (u64, u64, u64) = (if came != 0 && builds > came { builds - came } else if came != 0 && builds == 0 { back - came } else { 0 }, if builds != 0 { built - builds } else { 0 }, if built != 0 { back - built } else { 0 })
        let count: u64 = taken
        taken = 0
        came = 0
        builds = 0
        built = 0
        if gets_size(mut s, mut r) {
"""),
    ('        if changed { let _ = r.send(mut s, ui.app.MAIN, .Worked, { mut s, move m, mut k => on(mut s, move m, mut k) }) }\n    }\n    false\n}\n', """        if changed { let _ = r.send(mut s, ui.app.MAIN, .Worked, { mut s, move m, mut k => on(mut s, move m, mut k) }) }
        let rest: u64 = std.sys.Clock.now() - back
        if timed && events + build + paint + rest > 20_000_000 { std.sys.Stdio.eprintln("turn ${events / 1000} ${build / 1000} ${paint / 1000} ${rest / 1000} $count") }
    }
    false
}
"""),
    ('sh.every("play", std.time.millis(400), .Step)', 'sh.every("play", std.time.millis(150), .Step)'),
]:
    assert t.count(a) == 1, (t.count(a), a)
    t = t.replace(a, b)
# With MAIL_HURRY the keys after the first search come at their time, and do not wait until everything before is answered.
a = '        if s.step && pressed == 0 {\n'
assert t.count(a) == 1
t = t.replace(a, '        if s.step && (pressed == 0 || hurried && (next > 3 || next == 3 && s.items.len() > 8 && s.place is .Found)) {\n')
a = '    let first: bool = timed\n'
t = t.replace(a, a + '    let hurried: bool = (std.sys.Env.var("MAIL_HURRY") ?? "").len() > 0\n')
open(p, 'w', encoding='utf8').write(t)
