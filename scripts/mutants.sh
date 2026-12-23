#!/usr/bin/env bash
# Breaks the code in copies, one place at a time, and checks that the tests notice.
# Usage: scripts/mutants.sh [PACKAGE...]. The list is scripts/mutants.txt, or the file in MUTANTS, to run
# a part of it. BLOOD_JOBS sets how many run at once (default 4). The working copy is not changed.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
work=$(mktemp -d "$root/build/mutants.XXXXXX")
trap 'rm -rf "$work"' EXIT

one() {
    local n=$1 package=$2 file=$3 old=$4 new=$5
    local copy=$work/$n start=$SECONDS code=0
    mkdir -p "$copy"
    tar -C "$root" --exclude=./build --exclude=./.blood --exclude=./.git --exclude=./spikes -cf - . | tar -C "$copy" -xf -
    # A warm cache of the same code makes each run several times faster.
    if [ -d "$root/build/db/$package" ]; then cp -r "$root/build/db/$package" "$copy/db"; fi
    if ! OLD=$old NEW=$new perl -0pi -e '$n = s/\Q$ENV{OLD}\E/$ENV{NEW}/; END { exit($n == 1 ? 0 : 1) }' "$copy/$file"; then
        echo "STALE   $file: '$old' is not there"; echo bad > "$work/$n.result"; return
    fi
    (cd "$copy" && timeout 300 blood --db "$copy/db" test "$package") > "$work/$n.log" 2>&1 || code=$?
    # Only a test that ran and failed counts, not code that does not build.
    if [ "$code" != 0 ] && grep -qE ' failed=[1-9]' "$work/$n.log" && ! grep -qE ' refused=[1-9]' "$work/$n.log"; then
        echo "caught  $file: $old -> $new ($((SECONDS - start)) s, $(grep -oE 'failed=[0-9]+' "$work/$n.log" | tail -n 1))"
        echo ok > "$work/$n.result"
    else
        echo "MISSED  $file: $old -> $new (exit $code)"; grep -E 'rejected|error' "$work/$n.log" | head -n 3 || true
        echo bad > "$work/$n.result"
    fi
    rm -rf "$copy"
}

n=0
while IFS=$'\t' read -r package file old new; do
    case $package in ''|'#'*) continue ;; esac
    if [ $# -gt 0 ] && [[ " $* " != *" $package "* ]]; then continue; fi
    while [ "$(jobs -rp | wc -l)" -ge "${BLOOD_JOBS:-4}" ]; do wait -n || true; done
    n=$((n + 1))
    one "$n" "$package" "$file" "$old" "$new" &
done < "${MUTANTS:-scripts/mutants.txt}"
wait
good=$(cat "$work"/*.result 2>/dev/null | grep -c ok || true)
echo "$good of $n caught"
[ "$n" -gt 0 ] && [ "$good" = "$n" ]
