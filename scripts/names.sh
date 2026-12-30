#!/usr/bin/env bash
# names.sh FOLDER: checks the code, and whether a run that is stopped names the tests that ran.
set -uo pipefail
here=$PWD; cd "$1" || exit 1
export BLOOD_NO_VERDICT_CACHE=1
red=0
echo "== check"; blood check || exit 1
echo "== the test of the script"; scripts/disk-test.sh || red=1

echo "== the eight cases are the numbers from 0 to 7"
{ echo "namespace look"; echo; echo 'test "a case is one of the first eight" (seed: u64) { assert seed < 8 }'
  for n in 0 1 2 3 4 5 6 7; do echo "test \"no case is $n\" (seed: u64) { assert seed != $n }"; done; } > look/zz_tests.blood
blood test look -k "one of the first eight" > /tmp/first 2>&1 && grep -q 'pass cases=8' /tmp/first || { cat /tmp/first; red=1; }
blood test look -k "no case is" > /tmp/none 2>&1; grep -E 'passed=' /tmp/none
grep -q 'passed=0 failed=8' /tmp/none || { tail -n 40 /tmp/none; red=1; }
rm look/zz_tests.blood

echo "== the two tests that were divided"
blood test sync -k "an account that only reads" --slowest 30 > /tmp/divided 2>&1 || { tail -n 40 /tmp/divided; red=1; }
grep -E 'passed=| ms ' /tmp/divided | cut -c1-190

for p in sync store; do
    echo "== $p is stopped"
    blood test "$p" --list 2>/dev/null > "/tmp/$p.list"
    : > "/tmp/$p.stacks"
    BLOOD_JOB_SECONDS=$([ "$p" = sync ] && echo 130 || echo 110) scripts/test.sh "$p" > "/tmp/$p.said" 2>&1 & t=$!
    while kill -0 "$t" 2>/dev/null; do
        sleep 2
        for q in $(pgrep -f 'cohort.bin [0-9]'); do
            n=$(tr '\0' ' ' < "/proc/$q/cmdline" 2>/dev/null | grep -oE 'cohort.bin [0-9]+') || continue
            echo "$n $(sudo timeout 20 gdb -p "$q" -batch -ex "thread apply all bt" 2>/dev/null | grep -oE "${p}_$p\.[a-z0-9_]{40,54}\\$" | sort -u | tr '\n' ' ')" >> "/tmp/$p.stacks"
        done
    done
    wait "$t"; k=$?
    grep -A12 '^It was stopped' "/tmp/$p.said" | cut -c1-220
    [ "$k" = 1 ] && grep -q "^FAIL  $p (exit 124)" "/tmp/$p.said" || { echo "it ended with $k"; tail -n 20 "/tmp/$p.said"; red=1; }
    python3 "$here/scripts/names.py" "$p" "/tmp/$p.said" "/tmp/$p.stacks" "/tmp/$p.list" || red=1
done
git status -s; git diff --exit-code || red=1
echo "== $([ "$red" = 0 ] && echo all of it is right || echo something is wrong)"
exit "$red"
