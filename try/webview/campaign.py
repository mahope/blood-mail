"""The hostile mails of spikes/html against the view of this trial. With the mails as they are, and with what `safe.clean` makes of them.

  python campaign.py OUT       OUT has host.exe and cleaned.exe

off      the mails as they are, nothing locked: shows that a leak would be seen
on       as they are, everything locked
no-args  the same without the arguments to the browser
bare     cleaned, and nothing locked: what the cleaning is worth alone
both     cleaned and locked: what the program would do
"""
import pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "spikes" / "html"))
import run

OUT = pathlib.Path(sys.argv[1]).resolve()
CLEAN = {"bare", "both"}
MODES = {"off": 0, "on": 31, "no-args": 15, "bare": 0, "both": 31}
known, fill = run.read_cases, run.fill


def cases():
    found = list(known())
    text = (HERE.parent.parent / "safe" / "fixtures" / "attacks.txt").read_text("utf-8")
    for n, part in enumerate(re.split(r"^=== .*$", text, flags=re.M)[1:]):
        for name, what in (("{NUL}", ""), ("{FF}", "\f"), ("{VT}", "\v"), ("{BAD}", "\ufffd"), ("{CR}", "\r")):
            part = part.replace(name, what)
        # Whatever it asks for, it asks our own server.
        part = re.sub(r"https?://CANARY\.example\.org/?", "{H:attack}", part)
        found.append((f"attack{n:03}", [], part.replace("alert(1)", "document.documentElement.setAttribute('data-ran',1)")))
    return found


def filled(body, case, mode):
    text = fill(body, case, mode)
    if mode not in CLEAN or body.startswith("{U:"):
        return text
    with tempfile.TemporaryDirectory(dir=OUT) as d:
        a, b = pathlib.Path(d) / "a", pathlib.Path(d) / "b"
        a.write_text(text, "utf-8")
        subprocess.run([str(OUT / "cleaned.exe"), str(a), str(b)], check=True)
        return b.read_text("utf-8")


run.read_cases, run.fill = cases, filled
run.ALLOWED = {**run.ALLOWED, "bare": set(), "both": set()}
print(len(cases()), "mails")
sys.exit(run.campaign(OUT, MODES))
