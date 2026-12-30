#!/usr/bin/env bash
# scripts/order.sh after|clocks|before|without|broken ROUNDS
set -uo pipefail
if [ "$1" = before ]; then git checkout -q 476b4ab85de5e817867fdc12ca16526508639630 -- daemon/later_tests.blood; fi
python3 scripts/order.py "$1"
mkdir -p /tmp/why; export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=700000
blood test daemon -k "gets an answer" --list
# More to do than there are cores, and a disk that has to write all the time.
hogs=$(( $(nproc) * 2 ))
busy() { for _ in $(seq "$hogs"); do (while :; do :; done) & done; for n in 1 2; do (while :; do dd if=/dev/zero of="/tmp/fill$n" bs=1M count=400 conv=fsync 2>/dev/null; done) & done; }
red=0
for i in $(seq 0 "$2"); do
    if [ "$i" = 1 ]; then busy; fi
    echo "== $1, round $i$([ "$i" = 0 ] && echo ", with nothing else to do")"; rm -f /tmp/why/*
    out=$(blood test daemon -k "gets an answer" --show-output 2>&1); k=$?
    [ "$k" = 0 ] || red=$((red + 1))
    echo "$out" | grep -E "answers|sent|passed|failed|FAIL|error|panic|timed" | cut -c1-300 | head -12
    echo "exit $k, load $(cut -d' ' -f1 /proc/loadavg)"
    if [ "$1" = clocks ]; then for w in loop index; do echo "$w, the longest: $(cat /tmp/why/* 2>/dev/null | tr 'm' '\n' | grep -oE "$w [0-9]+" | sort -k2 -rn | head -4 | tr '\n' ' ')"; done; fi
done
echo "$1: $red of $(( $2 + 1 )) red"
kill $(jobs -p) 2>/dev/null
case "$1" in after|clocks) [ "$red" = 0 ] ;; broken) [ "$red" -gt "$2" ] ;; *) true ;; esac
