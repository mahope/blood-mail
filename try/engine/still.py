"""Makes what draws the messages stand still for ever when it is asked for one with a certain word in it, in the copy of the program that this trial
builds. No page is known that takes for ever, and what the program does then is to be seen. Usage: still.py FOLDER"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "app/apart.blood"
t = p.read_text("utf-8")
at = "        w.asked = b.view_of().to_vec()\n"
assert t.count(at) == 1
t = t.replace(at, at + "        while try_stands_still(w.asked) {}\n")
t += """
priv fn try_stands_still(asked: [u8]) -> bool {
    let word: str = "trystandstill"
    let w: [u8] = std.bytes.of_str(word)
    let i: u64 = 0
    while i + w.len() <= asked.len() {
        let n: u64 = 0
        while n < w.len() && asked[i + n] == w[n] { n += 1 }
        if n == w.len() { return true }
        i += 1
    }
    false
}
"""
p.write_text(t, "utf-8", newline="\n")
