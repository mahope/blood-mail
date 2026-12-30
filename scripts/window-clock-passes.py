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
    ('    while r.next(mut s, { s, mut sh =>\n', '    let (came, builds, built, taken, draws): (u64, u64, u64, u64, u64) = (0, 0, 0, 0, 0)\n    let (passes, gone): (Vec<u64>, u64) = ([], 0)\n    let (before, signs, words, each, steps, answers): (u64, u64, u64, u64, u64, u64) = (0, 0, 0, 0, 0, 0)\n    while r.next(mut s, { s, mut sh =>\n'),
    ('    }, { _, s, mut v => if s.awaits_size() { blank_page(s, mut v) } else { draw(s, t, mut v) } }, { mut s, move m, mut k =>\n', """    }, { _, s, mut v =>
        builds = std.sys.Clock.now()
        draws += 1
        passes.push(builds)
        if s.awaits_size() { blank_page(s, mut v) } else { draw(s, t, mut v) }
        built = std.sys.Clock.now()
        passes.push(built)
    }, { mut s, move m, mut k =>
        if came == 0 { came = std.sys.Clock.now() }
        taken += 1
"""),
    ('    }) {\n        if gets_size(mut s, mut r) {\n', """    }) {
        let back: u64 = std.sys.Clock.now()
        let (events, build, paint): (u64, u64, u64) = (if came != 0 && builds > came { builds - came } else if came != 0 && builds == 0 { back - came } else { 0 }, if builds != 0 { built - builds } else { 0 }, if built != 0 { back - built } else { 0 })
        let count: u64 = taken
        let whole: u64 = if passes.len() > 0 { back - passes[0] } else { 0 }
        if timed && (whole > 20_000_000 || passes.len() == 0 && came != 0 && back - came > 20_000_000) {
            let parts: Vec<str> = []
            let at_last: u64 = if gone != 0 || passes.len() == 0 { std.num.min(gone, back) } else { passes[0] }
            for p in passes {
                parts.push("${(if p > at_last { p - at_last } else { 0u64 }) / 1000}")
                at_last = p
            }
            parts.push("${(back - at_last) / 1000}")
            let (shown, letters): (u64, u64) = (if r.find_slot(ui.app.MAIN) is .Some(k) && move r.take_slot(k) is .Some(x) {
                let n: u64 = x.session.scene.node_count()
                r.restore_slot(k, move x)
                n
            } else { 0 }, if s.letters.len() > 0 { s.letters[0].blocks.len() } else { 0 })
            std.sys.Stdio.eprintln("passes ${std.text.join(parts, " ")} nodes $shown letters ${s.letters.len()} blocks $letters open ${s.open} palette ${s.palette} hits ${s.hits.len()} lines ${s.items.len()} typed ${s.typed.len()}")
        }
        passes = []
        let (drawn_now, lines_now, unnamed_now): (u64, u64, u64) = (draws, s.items.len(), [it.message for it in s.items if it.who == ""].len())
        let read_now: i64 = if s.letters.len() > 0 { s.letters[0].message } else { 0 }
        draws = 0
        words = 0
        let at: u64 = std.sys.Clock.now()
        taken = 0
        came = 0
        builds = 0
        built = 0
        if gets_size(mut s, mut r) {
"""),
    ('        if changed { let _ = r.send(mut s, ui.app.MAIN, .Worked, { mut s, move m, mut k => on(mut s, move m, mut k) }) }\n    }\n    false\n}\n', """        if changed { let _ = r.send(mut s, ui.app.MAIN, .Worked, { mut s, move m, mut k => on(mut s, move m, mut k) }) }
        gone = std.sys.Clock.now()
        let rest: u64 = gone - back
        if timed && events + build + paint + rest > 20_000_000 { std.sys.Stdio.eprintln("turn ${events / 1000} ${build / 1000} ${paint / 1000} ${rest / 1000} $count $drawn_now before ${before / 1000} signs ${signs / 1000} words ${words / 1000} each ${each / 1000} steps ${steps / 1000} answers ${answers / 1000} last ${(std.sys.Clock.now() - at) / 1000} lines $lines_now ${s.items.len()} unnamed $unnamed_now ${[it.message for it in s.items if it.who == ""].len()} read ${if s.letters.len() > 0 && s.letters[0].message != read_now { "yes" } else { "no" }}") }
    }
    false
}
"""),
    ('sh.every("play", std.time.millis(400), .Step)', 'sh.every("play", std.time.millis(150), .Step)'),
]:
    assert t.count(a) == 1, (t.count(a), a)
    t = t.replace(a, b)
def mark(name, a, after=False, needed=True):
    """The time since the last mark belongs to `name`."""
    global t
    if not needed and a not in t: return
    assert t.count(a) == 1, (t.count(a), a)
    it = f'        {name} = std.sys.Clock.now() - at\n        at = std.sys.Clock.now()\n'
    t = t.replace(a, a + it if after else it + a)


mark('before', '        let changed: bool = false\n        if s.writing {\n')
mark('signs', '        changed = s.serve_signs(r.window_handle(ui.app.MAIN)) || changed\n', after=True)
mark('words', '        changed = measured_texts(mut s, r.window_handle(ui.app.MAIN)) || changed\n', after=True, needed=False)
mark('each', '        if s.minute {\n')
mark('steps', '        // A search that Enter was waiting for asks for more when it is done.\n')
mark('answers', '        if rings is .None { r.set_idle_wait_ms(')
# How many words were measured, and how much of the time that took. The version before does not do it.
a = 'fn measured_texts(mut s: State, host: u64) -> bool needs { ui.WindowHost } {\n    if host == 0 { return false }\n    s.set_texts({ text, font =>\n'
if 'fn measured_texts(' in t:
    i = t.index('fn measured_texts(')
    j = t.index('\n}\n', i)
    f = t[i:j]
    for x, y in [
        ('needs { ui.WindowHost }', 'needs { ui.WindowHost, std.sys.Clock, std.sys.Stdio }'),
        ('    s.set_texts({ text, font =>\n', '    let (n, spent, from): (u64, u64, u64) = (0, 0, std.sys.Clock.now())\n    let some: bool = s.set_texts({ text, font =>\n        let one: u64 = std.sys.Clock.now()\n'),
        ('        ui.WindowHost.measure_text(host, all, font.effective_pt(), font.face.to_u64(), all[0..0])\n    })', '        let wide: f32 = ui.WindowHost.measure_text(host, all, font.effective_pt(), font.face.to_u64(), all[0..0])\n        n += 1\n        spent += std.sys.Clock.now() - one\n        wide\n    })\n    if some { std.sys.Stdio.eprintln("words $n measured in ${spent / 1000} of ${(std.sys.Clock.now() - from) / 1000} us") }\n    some'),
    ]:
        assert f.count(x) == 1, x
        f = f.replace(x, y)
    t = t[:i] + f + t[j:]
open(p, 'w', encoding='utf8').write(t)
