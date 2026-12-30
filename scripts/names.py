"""names.py PACKAGE SAID STACKS LIST: whether the names in SAID are those of the tests that ran, as the stacks of their threads tell it."""
import re
import sys

package, said, stacks, listed = sys.argv[1:]
names = [m[1] for m in re.finditer(r"^(.*) \(depth \d.*$", open(listed).read(), re.M)]
slug = [re.sub(r"[^a-z0-9]+", "_", n.split(".", 1)[1].lower()) for n in names]
seen, right, wrong = {}, 0, 0
for m in re.finditer(r"^cohort\.bin (\d+) (.*)$", open(stacks).read(), re.M):
    for s in re.findall(r"\.([a-z0-9_]+)\$", m[2]):
        at = [i for i, x in enumerate(slug) if x.startswith(s)]
        if at:
            seen[int(m[1])] = s
            if int(m[1]) in at:
                right += 1
            else:
                wrong += 1
                print("number", m[1], "is", s, "and stands at", at)
rows = re.findall(r"^  number (\d+), for ([0-9:-]+)(?:, case (\d+))?: (.*)$", open(said).read(), re.M)
bad = [r for r in rows if names[int(r[0]) - 1] != r[3]]
both = [r for r in rows if int(r[0]) - 1 in seen and slug[int(r[0]) - 1].startswith(seen[int(r[0]) - 1])]
print("%s: %d tests in the list, %d stacks agree with the numbers and %d do not, %d lines said, %d of them another name, %d of them seen in a stack" % (package, len(names), right, wrong, len(rows), len(bad), len(both)))
sys.exit(0 if right >= 3 and not wrong and rows and not bad else 1)
