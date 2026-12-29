"""Says how the whole trial went, when all three machines are over: result.py FOLDER ENDED MINUTES

FOLDER has results-A, results-B and results-C, each with the verdict.txt of that machine. ENDED is how GitHub says that the three jobs ended.
MINUTES is how long all of it took, from the first job. It may not be more than 360.
This is the only one that says GREEN. A machine that is missing, was ended in the middle or is red makes all of it red. It ends with 0 or 1.
"""
import os
import re
import sys

folder, ended = sys.argv[1], sys.argv[2]
held, faults = 0, []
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
        if re.match(r"    (NOT TRIED|KNOWN P[0-9]+) ", x):
            print(x)
            faults += re.findall(r"^    KNOWN (P[0-9]+) ", x)
took = sys.argv[3] if len(sys.argv) > 3 else ""
in_time = re.fullmatch(r"[0-9]{1,4}", took) is not None and int(took) <= 360
if not in_time:
    print(f"RED: {held} of 3 machines held, but all of it may take 360 minutes, and it took {took or 'nobody knows how many'}")
    sys.exit(1)
print(f"--- All of it took {took} minutes, and may take 360")
if held == 3 and ended == "success":
    print("GREEN: all three machines came to their end, and all that they have to show was shown and held, apart from what stands as NOT TRIED" + (f", and with a known fault of the program that is no pass: {' '.join(sorted(set(faults)))}" if faults else ""))
    sys.exit(0)
print(f"RED: {held} of 3 machines held, and GitHub says that their jobs ended with: {ended or 'nothing'}")
sys.exit(1)
