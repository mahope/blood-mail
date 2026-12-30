#!/usr/bin/env bash
# Tries how much memory the process that places messages gets, with the limit as it is and with a lower one, and that this trial can fail.
set -euo pipefail
BUILT=${BUILT:-build/mail-app} PY=${PY:-python3}
build() { rm -f "$BUILT"; blood build app --dev -o "$BUILT"; }
cp app/apart.blood app/papers.blood app/main.blood build-was/ 2>/dev/null || { mkdir build-was; cp app/apart.blood app/papers.blood app/main.blood build-was/; }
build
$PY scripts/apart-test.py "$BUILT"
echo "--- the limit as it is, and a message that never stops asking for more"
perl -pi -e '$n += s/^(fn Job\.lay\(j: Job\) -> Laid \{)/$1\n    let some: Vec<Vec<u8>> = []\n    while j.html.contains("forever") \&\& some.len() < 3000 { some.push([1u8 for _ in 0..1_000_000]) }/; END { die unless $n == 1 }' app/papers.blood
build
$PY scripts/try-forever.py "$BUILT" dies
echo "--- the same without the limit"
perl -pi -e '$n += s/ && own\.most_memory\(MOST_MEMORY\)//; END { die unless $n == 1 }' app/main.blood
build
$PY scripts/try-forever.py "$BUILT" lives
cp build-was/*.blood app/
echo "--- a lower limit"
perl -pi -e '$n += s/^const MOST_MEMORY: u64 = .*/const MOST_MEMORY: u64 = 200_000_000/; END { die unless $n == 1 }' app/apart.blood
build
$PY scripts/apart-test.py "$BUILT"
