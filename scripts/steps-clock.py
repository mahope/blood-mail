#!/usr/bin/env python3
"""Lets the window say when each answer came, and when each turn began and ended: steps-clock.py FOLDER.

It is used after window-clock-night.py, and nothing of it is in the program. MAIL_ONE=1 shows the message and the list in the same picture,
and MAIL_FEW=1 asks for 24 lines first, in the versions that ask for both at once."""
import os
import sys

R = sys.argv[1]


def change(name, pairs):
    p = os.path.join(R, name)
    t = open(p, encoding='utf8').read()
    for a, b, many in pairs:
        assert t.count(a) == many, (name, t.count(a), a)
        t = t.replace(a, b)
    open(p, 'w', encoding='utf8').write(t)


both = 'if e.opens {' in open(os.path.join(R, 'app/post.blood'), encoding='utf8').read()
run = '{ call => noted(x, marks, move (try c.run(call))) }'
clock = lambda e: '''{ call =>
                    let (name, with): (str, str) = call.to_json()
                    let from: i64 = std.time.wall_ns()
                    let got: Result<actions.Output, actions.Refusal> = try c.run(call)
                    let to: i64 = std.time.wall_ns()
                    post.with_mutex({ mut p => p.tale.push((to, "asked $name for ${(to - from) / 1000} us $with")) })
                    noted(%s, marks, move got)
                }''' % e
post = [
    ('struct Post {\n', 'struct Post {\n    tale: Vec<(i64, str)> = []\n', 1),
    (run, clock('x'), 1),
    ('                p.errand = .None\n                p.answer = .Some(a.clone())\n', '                p.errand = .None\n                p.answer = .Some(a.clone())\n                p.tale.push((std.time.wall_ns(), "answered"))\n', 1),
    ('    if answer is .Some(a) {\n        s.take(a.clone())\n', '    for x in post.with_mutex({ mut p => std.mem.take(mut p.tale) }) { s.tale.push(x.clone()) }\n    if answer is .Some(a) {\n        s.tale_of = "${s.tale_of} answer"\n        s.take(a.clone())\n', 1),
]
if both:
    post += [
        (run.replace('(x,', '(e,'), clock('e'), 1),
        ('                    p.first = .Some(one.clone())\n', '                    p.first = .Some(one.clone())\n                    p.tale.push((std.time.wall_ns(), "message answered"))\n', 1),
        ('    if post.with_mutex({ mut p => std.mem.replace(mut p.first, .None) }) is .Some(a) {\n', '    let waits: bool = s.one && answer is .None && post.with_mutex({ mut p => p.errand is .Some(_) })\n    if !waits && post.with_mutex({ mut p => std.mem.replace(mut p.first, .None) }) is .Some(a) {\n        s.tale_of = "${s.tale_of} message"\n', 1),
    ]
change('app/post.blood', post)
change('app/state.blood', [('    doing: Option<Do> = .None\n', '    doing: Option<Do> = .None\n    tale: Vec<(i64, str)> = []\n    tale_of: str = ""\n    one: bool = false\n    few: bool = false\n', 1)])
if both:
    change('app/errand.blood', [
        ('    opens: bool = false\n', '    opens: bool = false\n    few: bool = false\n', 1),
        ('.Found => .SearchThreads { query: e.asked(e.query), before, limit: PAGE,', '.Found => .SearchThreads { query: e.asked(e.query), before, limit: if e.few { 24 } else { PAGE },', 1),
        ('out.len() == PAGE &&', 'out.len() == (if e.few && e.place is .Found { 24 } else { PAGE }) &&', 1),
    ])
    change('app/work.blood', [('        opens: s.opens,\n', '        opens: s.opens,\n        few: s.few,\n', 1)])
change('app/window.blood', [
    ('    let hurried: bool =', '    s.one = (std.sys.Env.var("MAIL_ONE") ?? "").len() > 0\n    s.few = (std.sys.Env.var("MAIL_FEW") ?? "").len() > 0\n    let hurried: bool =', 1),
    ('    let (came, builds, built, taken): (u64, u64, u64, u64) = (0, 0, 0, 0)\n', '    let (came, builds, built, taken): (u64, u64, u64, u64) = (0, 0, 0, 0)\n    let (draws, begun): (u64, i64) = (0, 0)\n', 1),
    ('        builds = std.sys.Clock.now()\n', '        builds = std.sys.Clock.now()\n        draws += 1\n        if begun == 0 { begun = std.time.wall_ns() }\n', 1),
    ('        let count: u64 = taken\n', '''        let count: u64 = taken
        if timed && since != 0 && (draws > 0 || s.tale.len() > 0) {
            for x in s.tale { std.sys.Stdio.eprintln("tale ${(x.0 - since) / 1000} ${x.1}") }
            s.tale = []
            if draws > 0 { std.sys.Stdio.eprintln("picture from ${(begun - since) / 1000} to ${(std.time.wall_ns() - since) / 1000} built $draws in ${build / 1000} after ${events / 1000} paint ${paint / 1000} lines ${s.items.len()} letters ${s.letters.len()} open ${s.open} took${s.tale_of}") }
            s.tale_of = ""
        }
        draws = 0
        begun = 0
''', 1),
])
