#!/usr/bin/env bash
# Tries on Windows what the window, the daemon and the command line do together: scripts/windows-try.sh, in a copy made by scripts/patched-source.sh.
# TRY_OUT gets pictures. It takes over the mouse, so it is for a computer that nobody uses. Each part is tried, also when one before it failed.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT="${TRY_OUT:?no folder for the pictures}"
quiet="$(mktemp -d)"
bad=0

scripts/build-release.sh . windows-x64 "$quiet/release" --test > "$quiet/build.txt" 2>&1 || { tail -60 "$quiet/build.txt"; exit 1; }
mkdir "$quiet/program" && tar -xzf "$quiet"/release/*.tar.gz -C "$quiet/program" || exit 1
echo "== built"

echo "== part 1"
n=0
# Which one it is stands here, and what it said is looked at on a computer of our own.
one() {
    n=$((n + 1))
    if ! blood test "$1" -k "$2" > "$quiet/$n.txt" 2>&1; then echo "1.$n no"; bad=1; return; fi
    grep -qE 'passed=[1-9]' "$quiet/$n.txt" && echo "1.$n ok ($(grep -oE 'passed=[0-9]+' "$quiet/$n.txt" | tail -1))" || { echo "1.$n nothing was tried"; bad=1; }
}
one daemon "only someone who proves"
one daemon "strangers who say nothing"
one daemon "someone who has taken the port"
one daemon "every daemon makes a new key"
one daemon "a key that others can read"
one daemon "when others can read its key"
one own "on Windows a file or a folder"
one vault "on Windows a password"
python scripts/windows-try.py "$(cygpath -w "$quiet/program")" "$(cygpath -w "$OUT")" door || bad=1

echo "== part 2"
python scripts/windows-try.py "$(cygpath -w "$quiet/program")" "$(cygpath -w "$OUT")" both || bad=1
echo "== part 3"
python scripts/windows-try.py "$(cygpath -w "$quiet/program")" "$(cygpath -w "$OUT")" drag || bad=1
rm -rf "$quiet"
exit $bad
