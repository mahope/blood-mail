"""Says how the whole trial went, when all three machines are over: result.py FOLDER ENDED

FOLDER has results-A, results-B and results-C, each with the verdict.txt of that machine. ENDED is how GitHub says that the three jobs ended.
This is the only one that says GREEN. A machine that is missing, was ended in the middle or is red makes all of it red. It ends with 0 or 1.
"""
import os
import re
import sys

folder, ended = sys.argv[1], sys.argv[2]
held = 0
print(f"--- What was tried is {os.environ.get('GITHUB_SHA', 'not said')}")
for machine in "ABC":
    try:
        with open(os.path.join(folder, f"results-{machine}", "verdict.txt"), encoding="utf-8", errors="replace") as f:
            lines = [x.rstrip() for x in f if x.strip()]
    except OSError:
        lines = []
    last = lines[-1] if lines else "it has given no result"
    good = last.startswith(f"HELD, machine {machine}: ")
    held += good
    print(f"--- Machine {machine}: {last if good or last.startswith('RED, ') else 'RED, it did not come to its end: ' + last[:300]}")
    for x in lines:
        if re.match(r"    NOT TRIED ", x):
            print(x)
if held == 3 and ended == "success":
    print("GREEN: all three machines came to their end, and all that they have to show was shown and held, apart from what stands as NOT TRIED")
    sys.exit(0)
print(f"RED: {held} of 3 machines held, and GitHub says that their jobs ended with: {ended or 'nothing'}")
sys.exit(1)
