"""Puts back what was wrong, so that it is seen that the tests notice. Usage: broken.py FOLDER, and then the tests named in LIST have to fail."""
import pathlib
import sys

R = pathlib.Path(sys.argv[1])


def change(name, *pairs):
    p = R / name
    t = p.read_text("utf-8")
    for a, b in pairs:
        assert t.count(a) == 1, (name, t.count(a), a)
        t = t.replace(a, b)
    p.write_text(t, "utf-8", newline="\n")


# All messages have the same fonts, with those that one of them added.
change("drawn/drawn.blood",
       ("pub struct Shelf { list: Vec<engine.FontEntry>, files: Vec<str> }", "pub struct Shelf { list: Vec<engine.FontEntry>, files: Vec<str>, fonts: engine.Fonts }"),
       ("    Shelf { list: move list, files: move files }\n", "    let fonts: engine.Fonts = engine.fonts_of([e.clone() for e in list])\n    Shelf { list: move list, files: move files, fonts: move fonts }\n"),
       # A picture has the number of its place.
       ("    for (node, address) in s.doc.all_with(\"src\") {\n", "    let nth: u64 = 0\n    for (node, address) in s.doc.all_with(\"src\") {\n"),
       ("        let .Some(i) = picture_in(address) else { continue }\n", "        if picture_in(address) is .None && address != \"\" { continue }\n        let i: u64 = nth\n        nth += 1\n"))
change("drawn/desk.blood",
       ("given: move given })\n        return d.goes_on()", "given: move given })\n        if std.mem.replace(mut d.busy, .None) is .Some(o) {\n            o.sheet.doc.trade_fonts(mut d.fonts.fonts)\n            d.busy = .Some(move o)\n        }\n        return d.goes_on()"),
       ("    // Only the one that is asked for keeps a row.\n", "    d.opened[last].sheet.doc.trade_fonts(mut d.fonts.fonts)\n    // Only the one that is asked for keeps a row.\n"),
       (".sheet.piece(part)\n", ".sheet.piece(part)\n    d.opened[last].sheet.doc.trade_fonts(mut d.fonts.fonts)\n"),
       ("    out.placed(p)\n    o.given = []\n", "    out.placed(p)\n    o.sheet.doc.trade_fonts(mut d.fonts.fonts)\n    o.given = []\n"))
# Pictures are kept as large as they are.
change("engine/page.blood", ("a * b > 6_000_000", "a * b > 6_000_000_000"))
# Nothing says that a message could not be drawn.
change("app/view.blood", ("else if s.papers[at].failed && !s.papers[at].as_text {", "else if s.papers[at].failed && s.papers[at].as_text {"))
change("app/papers.blood", ("    if l.page is .Some(x) { p.held.push(", "    if p.held.len() == 12 { let _ = try p.held.remove(0) }\n    if l.page is .Some(x) { p.held.push("), ("if p.held.view_of().any({ h => s.paper(h.job.message) is .None })", "if false"))
