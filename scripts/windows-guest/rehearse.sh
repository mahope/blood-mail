#!/usr/bin/env bash
# Tries the trial itself, on Linux and without Windows: the same guest.ps1, cases, run.sh, count.py and verdict.py, with programs that only look
# like ours. First all of it without a fault, which has to be green. Then one fault at a time, and each has to be red for the right reason.
#   scripts/windows-guest/rehearse.sh [WORK] [all|green|faults|NAME]
# It needs pwsh 7 or newer, Python 3.9 and about 5 GB in WORK. It ends every program that is called mail.exe, so one at a time on a computer.
# In a container it needs something that takes in processes whose parent has ended, as `docker run --init` does.
# Whether stores.sh, queued.py, count.py and disk.sh understand real stores is for rehearse-real.sh, which needs the real programs for Linux.
# What this cannot show is what only Windows does: rights, files that are held, the runtime of Visual C++, windows, and real disks.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; work="${1:-$(mktemp -d)}"; only="${2:-all}"
for x in pwsh python3 setsid pgrep; do command -v $x > /dev/null || { echo "rehearse.sh: $x is not here" >&2; exit 2; }; done
umask 077; mkdir -p "$work"; work="$(cd "$work" && pwd)"
pwsh -NoProfile -NonInteractive -File "$here/rehearse/read.ps1" "$here"
rm -rf "$work/places"; mkdir "$work/places"; pwsh -NoProfile -NonInteractive -File "$here/rehearse/places.ps1" "$here" "$work/places"; rm -r "$work/places"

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
    local name=$1 machine=$2 cases=$3 want=$4 reason=$5 at stray code=0; shift 5
    case "$only" in all|"$name") ;; green) [ "$want" = 0 ] || return 0 ;; faults) [ "$want" != 0 ] || return 0 ;; *) return 0 ;; esac
    at="$work/$name"; rm -rf "$at"; cp -r "$base" "$at"
    # What only Windows can do is left out.
    awk -v m="$machine" -v c="$cases" '$1 == m && $4 !~ /windows/ && (c == "-" || $2 ~ c)' "$here/cases.txt" "$here/rehearse/three.txt" > "$at/files/cases.txt"
    echo "=== $name: $(wc -l < "$at/files/cases.txt") cases, from $(date +%T)"
    env REHEARSAL="$here/rehearse/host.sh" PAUSE=0.2 STILL=20 SLOW_START=60 GUEST_MOST=20 "$@" "$here/run.sh" "$at" "$machine" 120 > "$at.txt" 2>&1 || code=$?
    # A line that went to a file with another name than the right one, as when a function hides the name of the log.
    stray=$(find "$at" -maxdepth 1 -type f -size +0 | grep -E '/([0-9a-f]{64}|none)$' || true)
    if [ -n "$stray" ]; then wrong=$((wrong + 1)); echo "WRONG $name: lines were written in $stray"
    elif [ "$code" != "$want" ] || ! grep -qE "$reason" "$at/out/verdict.txt"; then
        wrong=$((wrong + 1)); echo "WRONG $name: it ended with $code and not $want, or did not say: $reason. See $at.txt"; tail -n 60 "$at/out/verdict.txt" 2>/dev/null || tail -n 30 "$at.txt"
    else echo "right $name: $code, $(grep -m1 -oE "$reason" "$at/out/verdict.txt")"; rm -rf "$at"; fi
}
rehearse green-A A - 0 '^GREEN'
rehearse green-B B - 0 '^GREEN'
# A start on trial gets 5 seconds here, so that the slower disk needs two, as it does with 900 seconds and the real store.
rehearse green-C C - 0 '^GREEN' FAKE_PROVING=5
rehearse lost B '^letters$' 10 'FAIL letters counted .*LOST the message second' FAKE_FAULT=lost
rehearse twice B '^letters$' 10 'FAIL letters counted .*TWICE the message first' FAKE_FAULT=twice
rehearse missing A '^kill-v013$' 10 'FAIL kill-v013 store-there' FAKE_FAULT=missing
rehearse half A '^kill-v013$' 10 'FAIL kill-v013 undisturbed the two copies are not the same' FAKE_FAULT=half
rehearse nocopy A '^twice-v013$' 10 'FAIL twice-v013 undisturbed' FAKE_FAULT=nocopy
# The new version does not ask for room again when the version before was used in between.
rehearse noask B '^again$' 10 'FAIL again asks-again' FAKE_FAULT=noask
rehearse never A '^kill-v013$' 40 'UNSURE kill-v013 step-changing' FAKE_FAULT=never
rehearse hang B '^letters$' 10 'FAIL letters answers .*did not end' FAKE_FAULT=hang
rehearse standstill B '^letters$' 30 'STOOD STILL' FAKE_FAULT=standstill
rehearse slow B '^letters$' 30 'LATE letters it was not done after 3 s' GUEST_CASE=3 FAKE_PAUSE=2
# Every random kill comes when the update is over, so none of them says anything.
rehearse late A '^kill-v013$' 40 'UNSURE kill-v013 kills only 0 of 60' GUEST_LATE=9000
# And here every one comes before the new version is started.
rehearse early A '^kill-v013$' 40 'UNSURE kill-v013 kills only 0 of' GUEST_LATE=-9000
# Everything that was to be ended had ended by itself.
rehearse miss A '^kill-v013$' 40 'UNSURE kill-v013 step-copying' GUEST_MISS=yes GUEST_LATE=9000
rehearse missheld B '^held-(log|store)-v013$' 40 'UNSURE held-store-v013 held' GUEST_MISS=yes
# One start is enough for the large store, so nobody sees the second.
rehearse onestart C '^large-40$' 40 'UNSURE large-40 second-start'
# The log is emptied where nobody can see it. That alone is not red, and it is said. Without 20 kills it is red too.
rehearse emptied A '^kill-v013$' 0 'kill-v013 step-emptied: not hit in Windows; every file operation was cut off one by one on Linux' FAKE_FAULT=noempty
rehearse emptied-late A '^kill-v013$' 40 'kill-v013 did not show: kills step-emptied' FAKE_FAULT=noempty GUEST_LATE=9000
# Every power cut comes too late.
rehearse latecut A '^cut' 40 'UNSURE cuts enough-before' HOST_FAULT=latecut
# The first two times that a line is said, the port does not work. And then all three times.
rehearse deaf A '^cut-01-v013$' 0 '^GREEN' GUEST_DEAF=2
rehearse deafer B '^letters$' 30 'LATE the start 1 ended, and no case was begun in it' GUEST_DEAF=3
# A disk that is too slow for the large store is no fault of the program.
rehearse slowdisk C '^large-kill$' 40 'UNSURE large-kill becomes it was not done in its time' GUEST_MOST=1 FAKE_PAUSE=1
rehearse nocut A '^cut-01-v013$' 40 'UNSURE cut-01-v013 landed' HOST_FAULT=nocut
rehearse trial B '^letters$' 20 'BROKEN letters' HOST_FAULT=nostore
if [ $wrong -gt 0 ]; then echo "The rehearsal is RED: $wrong went another way than they had to"; exit 1; fi
echo "The rehearsal is GREEN"
