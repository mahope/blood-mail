#!/usr/bin/env bash
# Builds the real command line as a few versions, and lets one of them become the next from a page on this computer, with
# the keys for tests. scripts/update-try.py says what is looked at.
#   scripts/update-try.sh [KEEP]     KEEP is a folder that the builds stay in, to use them again
# On Windows it runs in Git Bash, with the variables of vcvars64.bat, and needs Python 3.
set -euo pipefail
cd "$(dirname "$0")/.."
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
KEEP="${1:-$WORK/versions}"
mkdir -p "$KEEP"
KEEP="$(cd "$KEEP" && pwd)"
END=; case "$(uname -s)" in MINGW*|MSYS*) END=.exe ;; esac
PYTHON="$(command -v python3 || command -v python)"

# make VERSION [more|bad]: `more` changes the store, and `bad` changes it too and then finds that it does not work.
make() {
    [ ! -f "$KEEP/$1/mail$END" ] || return 0
    sed -i.bak "s/^pub const VERSION: str = .*/pub const VERSION: str = \"$1\"/" program/program.blood
    if [ $# = 2 ]; then
        sed -i.bak 's/STEP_UPDATES\.clone()\]/STEP_UPDATES.clone(), "CREATE TABLE tried(id INTEGER PRIMARY KEY);"]/' store/schema.blood
        grep -q 'CREATE TABLE tried' store/schema.blood
    fi
    if [ "${2:-}" = bad ]; then
        sed -i.bak 's/= try p\.prove()$/= .Err(place.Trouble { why: "it is made to fail" })/' cli/renew.blood
        grep -q 'made to fail' cli/renew.blood
    fi
    mkdir -p "$KEEP/$1"
    blood --db "$WORK/db" build cli --dev -o "$KEEP/$1/mail$END"
    if [ "${2:-}" = bad ]; then mv cli/renew.blood.bak cli/renew.blood; fi
}

mkdir "$WORK/source"
if [ -e .git ]; then git ls-files -z -- ':!spikes'; else find . -type f -print0; fi | tar -c -f - --null -T - | tar -x -f - -C "$WORK/source"
cd "$WORK/source"
make 0.1.0
make 0.1.1
make 0.1.2 bad
make 0.1.3 more
"$PYTHON" "$OLDPWD/scripts/update-try.py" "$KEEP"
