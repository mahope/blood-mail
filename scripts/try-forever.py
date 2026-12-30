# Asks a program that never stops asking for more memory for one message. "dies" is what the limit does, "lives" is what happens without it.
import pathlib, sys
s = (pathlib.Path(__file__).parent / "apart-test.py").read_text(encoding="utf-8")
exec(s[:s.index("said, code, most, took = ")])
said, code, most, took = ask([job(1, "<p>forever</p>")])
print(f"      ended with {code}, {most >> 20} MiB at most, {len(said)} answers, {took:.1f} s")
if sys.argv[2] == "dies":
    check(said == [] and code not in (0, None) and (900 << 20) < most < (1030 << 20), "it ends at 1 GB and says nothing")
else:
    check(len(said) == 1 and code == 0 and most > (2500 << 20), "it gets 3 GB")
