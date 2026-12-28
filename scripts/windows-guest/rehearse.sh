#!/usr/bin/env bash
# Tries the trial itself, on Linux and without Windows: the same guest.ps1, cases, run.sh, count.py and verdict.py, with programs that only look
# like ours. First all of it without a fault, which has to be green. Then one fault at a time, and each has to be red for the right reason.
#   scripts/windows-guest/rehearse.sh [WORK] [all|green|faults|NAME]
# It needs pwsh 7 or newer, Python 3.9 and about 5 GB in WORK. It ends every program that is called mail.exe, so one at a time on a computer.
# In a container it needs something that takes in processes whose parent has ended, as `docker run --init` does.
# What this cannot show is what only Windows does: rights, files that are held, the runtime of Visual C++, windows, and real disks.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; work="${1:-$(mktemp -d)}"; only="${2:-all}"
for x in pwsh python3 setsid pgrep; do command -v $x > /dev/null || { echo "rehearse.sh: $x is not here" >&2; exit 2; }; done
umask 077; mkdir -p "$work"; work="$(cd "$work" && pwd)"
pwsh -NoProfile -NonInteractive -File "$here/rehearse/read.ps1" "$here"

base="$work/base"; rm -rf "$base"; mkdir -p "$base/files" "$base/known"
for v in 0 1 2 3 5; do
    d="$base/files/v01$v"; mkdir "$d"; cp "$here/rehearse/fake.py" "$d/mail.exe"; chmod 700 "$d/mail.exe"; echo "0.1.$v" > "$d/version"
done
# The text of a release: here it is only the sum of the program.
sha256sum "$base/files/v015/mail.exe" | cut -d' ' -f1 > "$base/files/v015/update.txt"
sha256sum "$base/files/v013/mail.exe" | cut -d' ' -f1 > "$base/files/v013.update.txt"
python3 -I "$here/rehearse/stores.py" "$base/files" "$base/known" "$base/big.db"

wrong=0
# rehearse NAME MACHINE CASES CODE REASON [NAME=VALUE...]: CASES are words of grep, or - for all. The end has to be CODE, and REASON in what is said.
rehearse() {
    local name=$1 machine=$2 cases=$3 want=$4 reason=$5 at code=0; shift 5
    case "$only" in all|"$name") ;; green) [ "$want" = 0 ] || return 0 ;; faults) [ "$want" != 0 ] || return 0 ;; *) return 0 ;; esac
    at="$work/$name"; rm -rf "$at"; cp -r "$base" "$at"
    # What only Windows can do is left out.
    awk -v m="$machine" -v c="$cases" '$1 == m && $4 !~ /windows/ && (c == "-" || $2 ~ c)' "$here/cases.txt" > "$at/files/cases.txt"
    echo "=== $name: $(wc -l < "$at/files/cases.txt") cases, from $(date +%T)"
    env REHEARSAL="$here/rehearse/host.sh" PAUSE=0.2 STILL=20 SLOW_START=60 GUEST_MOST=20 "$@" "$here/run.sh" "$at" "$machine" 120 > "$at.txt" 2>&1 || code=$?
    if [ "$code" != "$want" ] || ! grep -qE "$reason" "$at/out/verdict.txt"; then
        wrong=$((wrong + 1)); echo "WRONG $name: it ended with $code and not $want, or did not say: $reason. See $at.txt"; tail -n 60 "$at/out/verdict.txt" 2>/dev/null || tail -n 30 "$at.txt"
    else echo "right $name: $code, $(grep -m1 -oE "$reason" "$at/out/verdict.txt")"; rm -rf "$at"; fi
}
rehearse green-A A - 0 '^GREEN'
rehearse green-B B - 0 '^GREEN'
rehearse green-C C - 0 '^GREEN'
rehearse lost B '^letters$' 10 'FAIL letters counted .*LOST the message second' FAKE_FAULT=lost
rehearse twice B '^letters$' 10 'FAIL letters counted .*TWICE the message first' FAKE_FAULT=twice
rehearse missing A '^kill-v013$' 10 'FAIL kill-v013 store-there' FAKE_FAULT=missing
rehearse half A '^kill-v013$' 10 'FAIL kill-v013 undisturbed the two copies are not the same' FAKE_FAULT=half
rehearse nocopy A '^twice-v013$' 10 'FAIL twice-v013 undisturbed' FAKE_FAULT=nocopy
rehearse never A '^kill-v013$' 40 'UNSURE kill-v013 step-changing' FAKE_FAULT=never
rehearse hang B '^letters$' 10 'FAIL letters answers .*did not end' FAKE_FAULT=hang
rehearse standstill B '^letters$' 30 'STOOD STILL' FAKE_FAULT=standstill
rehearse slow B '^letters$' 30 'LATE letters it was not done after 3 s' GUEST_CASE=3 FAKE_PAUSE=2
rehearse nocut A '^cut-01-v013$' 40 'UNSURE cut-01-v013 landed' HOST_FAULT=nocut
rehearse trial B '^letters$' 20 'BROKEN letters' HOST_FAULT=nostore
if [ $wrong -gt 0 ]; then echo "The rehearsal is RED: $wrong went another way than they had to"; exit 1; fi
echo "The rehearsal is GREEN"
