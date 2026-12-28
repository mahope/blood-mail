#!/usr/bin/env bash
# Breaks the code in copies, one place at a time, and checks that the tests notice.
# Usage: scripts/mutants.sh [--check] [PACKAGE...]. The list is scripts/mutants.txt, or the file in MUTANTS, to run
# a part of it. In it, ⏎ stands for a line break. A text that is in more than one place of its file is not tried: only one
# of them would be broken, and nobody would hear about the others.
# Broken code that does not build says nothing about the tests. It is called BROKEN, and not MISSED, and the run fails. --check looks for
# only that, one after the other in one copy, and runs no tests. That is much faster, so do it first when lines are new.
# ONLY=TEXT runs only the tests with that text, which is faster: what they catch, all of them catch.
# BLOOD_JOBS sets how many run at once (default 4), and MUTANT_SECONDS how long the look at the code may take, and then the tests
# (default 900 for each). That includes building them, so it is longer than one test may take.
# Each works on a copy of the cache of its package, which can be gigabytes. Fewer run at once when the copies would together
# be larger than BLOOD_COPIES_MB (default 6000). One always runs.
# The working copy is not changed.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
only_check=
if [ "${1:-}" = --check ]; then only_check=1; shift; fi
for word in "$@"; do case $word in -*) echo "$word is not known here. --check comes first, and then the packages" >&2; exit 2 ;; esac; done
# As in scripts/test.sh. A test that only ran out of time has not noticed anything.
export BLOOD_TEST_TIMEOUT_MS=${BLOOD_TEST_TIMEOUT_MS:-300000}
mkdir -p "$root/build"
# What a run left behind that was killed. The name ends with the number of the process that made it.
for old in "$root"/build/mutants.*; do
    [ -d "$old" ] && ! kill -0 "${old##*.}" 2>/dev/null && rm -rf "$old"
done
work=$root/build/mutants.$$
mkdir "$work"
family() { local p; for p in $(pgrep -P "$1"); do family "$p"; echo "$p"; done; }
# When it is stopped, those that write in the copies end first.
end() {
    trap - EXIT INT TERM HUP
    # shellcheck disable=SC2046
    kill $(family $$) 2>/dev/null || true
    wait 2>/dev/null || true
    rm -rf "$work"
}
trap end EXIT
trap 'end; exit 130' INT TERM HUP

# How much room a copy of this package is expected to need: its cache, and half as much again for what the run adds. A copy
# without one makes its own, as large as the one that scripts/test.sh took away. If nobody knows, that is the most it lets stay.
need() {
    local m=
    if [ -d "$root/build/db/$1" ]; then m=$(du -smH "$root/build/db/$1" 2>/dev/null | tail -n 1 | cut -f1) || true
    else m=$(cat "$root/build/db/$1.mb" 2>/dev/null) || true; fi
    [[ $m =~ ^[1-9][0-9]*$ ]] || m=${BLOOD_CACHE_MB:-1500}
    echo $((m * 3 / 2 + 100))
}
# What those that run now were expected to need.
held() { cat "$work"/*.room 2>/dev/null | awk '{ s += $1 } END { print s + 0 }' || true; }

copy_to() { mkdir -p "$1"; tar -C "$root" --exclude=./build --exclude=./.blood --exclude=./.git -cf - . | tar -C "$1" -xf -; }

# Breaks the code in a copy. Says why, and answers no, when the text is not in exactly one place.
break_in() {
    local copy=$1 file=$2 old=${3//⏎/$'\n'} new=${4//⏎/$'\n'} places
    if [ ! -f "$copy/$file" ]; then echo "STALE   $file is not there"; return 1; fi
    places=$(OLD=$old perl -0777 -ne '$n = () = /(?=\Q$ENV{OLD}\E)/g; END { print $n + 0 }' "$copy/$file")
    if [ "$places" = 0 ]; then echo "STALE   $file: '$3' is not there"; return 1; fi
    if [ "$places" != 1 ]; then echo "UNCLEAR $file: '$3' is in $places places. Write more of what is around the one that is meant"; return 1; fi
    OLD=$old NEW=$new perl -0777 -pi -e 's/\Q$ENV{OLD}\E/$ENV{NEW}/' "$copy/$file"
}

# Whether the broken code builds. Says why, and answers no, when it does not, or when nobody knows.
builds() {
    local copy=$1 code=0
    (cd "$copy" && timeout "${MUTANT_SECONDS:-900}" blood --db "$copy/db" check) > "$copy.check" 2>&1 < /dev/null || code=$?
    if [ "$code" = 0 ]; then return 0; fi
    # Only code that was turned down is broken. When it was stopped, or could not be looked at, nobody knows.
    if grep -q rejected "$copy.check" && [ "$code" != 137 ] && [ "$code" != 124 ]; then
        printf '%s\n' "BROKEN  $2: $3 -> $4 (it does not build)
$(grep rejected "$copy.check" | head -n 3 | cut -c1-240)"
    else printf '%s\n' "UNTRIED $2: $3 -> $4 (exit $code)
$(tail -n 3 "$copy.check" | cut -c1-240)"; fi
    return 1
}

one() {
    local n=$1 package=$2 file=$3 copy=$work/$1 start=$SECONDS code=0
    copy_to "$copy"
    if ! break_in "$copy" "$file" "$4" "$5"; then echo bad > "$work/$n.result"; rm -rf "$copy" "$work/$n.room"; return; fi
    # A warm cache of the same code makes each run several times faster.
    if [ -d "$root/build/db/$package" ]; then cp -r "$root/build/db/$package" "$copy/db" 2>/dev/null || rm -rf "$copy/db"; fi
    if ! builds "$copy" "$file" "$4" "$5"; then echo bad > "$work/$n.result"; rm -rf "$copy" "$work/$n.room"; return; fi
    (cd "$copy" && timeout "${MUTANT_SECONDS:-900}" blood --db "$copy/db" test "$package" ${ONLY:+-k "$ONLY"}) > "$work/$n.log" 2>&1 || code=$?
    # Only a test that ran and failed counts, not code that does not build, and not one that was stopped for the time it took.
    if [ "$code" != 0 ] && grep -qE '^ *fail cases=' "$work/$n.log" && grep -qE ' failed=[1-9]' "$work/$n.log" && ! grep -qE ' refused=[1-9]' "$work/$n.log"; then
        # In one piece, so that the names of another one do not come in between.
        printf '%s\n' "caught  $file: $4 -> $5 ($((SECONDS - start)) s, $(grep -oE 'failed=[0-9]+' "$work/$n.log" | tail -n 1))
$(grep -E '^ *fail cases=' "$work/$n.log" | cut -c1-240)"
        echo ok > "$work/$n.result"
    elif [ "$code" = 137 ] || [ "$code" = 124 ] || grep -q 'case timed out' "$work/$n.log"; then
        # Killed, mostly because the memory was full, or stopped for the time it took. That says nothing about the tests.
        echo "UNTRIED $file: $4 -> $5 (exit $code)"
        echo bad > "$work/$n.result"
    elif [ "$code" != 0 ] && grep -qE 'refused request|rejected| refused=[1-9]' "$work/$n.log"; then
        # What `check` accepts can still be turned down when the tests are built, all of them or some.
        printf '%s\n' "BROKEN  $file: $4 -> $5 (exit $code, the tests do not build)
$(grep -E 'rejected|error' "$work/$n.log" | head -n 3 | cut -c1-240)"
        echo bad > "$work/$n.result"
    elif [ "$code" != 0 ] && ! grep -qE '(^| )passed=[0-9]' "$work/$n.log"; then
        # It ended without a word about the tests, as when it crashed, or when ONLY fits none of them.
        printf '%s\n' "UNTRIED $file: $4 -> $5 (exit $code)
$(tail -n 3 "$work/$n.log" | cut -c1-240)"
        echo bad > "$work/$n.result"
    else
        echo "MISSED  $file: $4 -> $5 (exit $code)"; grep -E 'rejected|error' "$work/$n.log" | head -n 3 || true
        echo bad > "$work/$n.result"
    fi
    rm -rf "$copy" "$work/$n.room"
}

n=0
if [ -n "$only_check" ]; then
    copy_to "$work/all"; copy_to "$work/whole"
    good=0
    # When the code that is not broken does not build, every line would get the blame.
    builds "$work/all" "the code as it is" "" "" || { echo "Nothing was broken yet. The code has to build as it is before that"; exit 1; }
    while IFS=$'\t' read -r package file old new || [ -n "$package" ]; do
        case $package in ''|'#'*) continue ;; esac
        if [ $# -gt 0 ] && [[ " $* " != *" $package "* ]]; then continue; fi
        n=$((n + 1))
        if break_in "$work/all" "$file" "$old" "$new" && builds "$work/all" "$file" "$old" "$new"; then good=$((good + 1)); fi
        if [ -f "$work/whole/$file" ]; then cp "$work/whole/$file" "$work/all/$file"; fi
    done < "${MUTANTS:-scripts/mutants.txt}"
    echo "$good of $n can be built"
    [ "$n" -gt 0 ] && [ "$good" = "$n" ]
    exit
fi
while IFS=$'\t' read -r package file old new || [ -n "$package" ]; do
    case $package in ''|'#'*) continue ;; esac
    if [ $# -gt 0 ] && [[ " $* " != *" $package "* ]]; then continue; fi
    room=$(need "$package")
    while running=$(jobs -rp | wc -l); [ "$running" -ge "${BLOOD_JOBS:-4}" ] ||
        { [ "$running" -gt 0 ] && [ $(($(held) + room)) -gt "${BLOOD_COPIES_MB:-6000}" ]; }; do wait -n || true; done
    n=$((n + 1))
    echo "$room" > "$work/$n.room"
    one "$n" "$package" "$file" "$old" "$new" &
done < "${MUTANTS:-scripts/mutants.txt}"
wait
good=$(cat "$work"/*.result 2>/dev/null | grep -c ok || true)
echo "$good of $n caught"
[ "$n" -gt 0 ] && [ "$good" = "$n" ]
