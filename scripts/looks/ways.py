"""Invented messages for the three ways to read one: ordinary text, Markdown, a drawing, and what other programs write in HTML."""
import os
import sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
HEAD = "To: Ida Berg <ida@example.com>\nDate: Mon, 28 Dec 2026 10:0{n}:00 +0100\nMessage-ID: <m{n}@example.org>\nMIME-Version: 1.0\nContent-Type: {kind}; charset=utf-8\nContent-Transfer-Encoding: 8bit\nFrom: {who}\nSubject: {subject}\n\n"
MARKED = """# Plan for the spring

We sail on **Friday** at nine. See [the map](https://example.org/map) and `route.gpx`.

## What we need

- Rope, *the thick one*
- Life jackets
  - two for children
1. Fill the tank
2. Check the oil

| What | How many | Price |
|---|---:|---:|
| Rope, 12 mm | 25 | 375.00 |
| Oil | 2 | 158.00 |

> Remember that the harbour closes at ten.

```
tank   = 40
  used = 12
```

24. december we are closed.

--
Bo Lind
Example Boats
"""
DRAWN = """Hi Ida,

The file is my_long_file_name.txt, and 2 * 3 * 4 = 24. This is the plan:

  +--------+        +--------+
  | tank   | -----> | engine |
  +--------+        +--------+

Item            Number    Price
Rope                25   375.00
Oil                  2   158.00

1. june is fine for me.

> Do you have the map?

Yes, it is on the table.

--
Bo Lind
Tel:    12 34 56 78
"""
mails = [("21-marked", "text/plain", MARKED), ("22-drawn", "text/plain", DRAWN)]
for n, (name, kind, body) in enumerate(mails, 1):
    with open(f"{out}/{name}.eml", "w", encoding="utf-8", newline="") as f:
        f.write((HEAD.format(n=n, kind=kind, who="Bo Lind <bo@example.org>", subject=name[3:].title()) + body).replace("\n", "\r\n"))
