#!/usr/bin/env bash
# Tries scripts/windows-short.py and the names in scripts/windows-tests.txt on Linux, with real programs, before a run in Windows is used for them.
# It shows that the scripts themselves hold. IT SAYS NOTHING ABOUT WINDOWS, and it cannot try `is-busy`, because that fault is only there.
#   scripts/windows-short-linux.sh FOLDER COMMIT [VERSION...]
# FOLDER keeps the builds, to use them again. COMMIT is the new version. VERSION is which old ones, or else 0.1.0 to 0.1.3. All of them have to
# be in this clone, the old ones with their tags. It needs Clang 16 or newer and Python 3.12. The first time it builds each program, which is slow.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -s)" = Linux ] || { echo "windows-short-linux: this is only for Linux" >&2; exit 1; }
[ $# -ge 2 ] || { sed -n '2,7p' "$0"; exit 1; }
mkdir -p "$1"
KEEP="$(cd "$1" && pwd)"
NEW="$(git rev-parse --verify "$2^{commit}")"
shift 2
VERSIONS=("$@")
[ $# -gt 0 ] || VERSIONS=(0.1.0 0.1.1 0.1.2 0.1.3)
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# copy COMMIT DIR: its source with our changes to the packages, made with its own scripts and its own Blood.
copy() {
    git clone -q --shared --no-checkout . "$2.git"
    git -C "$2.git" checkout -q --detach "$1"
    (cd "$2.git" && PATH="$(scripts/install-blood.sh):$PATH" scripts/patched-source.sh "$2") < /dev/null
}
# build COMMIT: as a release is built, but with the keys for tests. Leaves its archive in FOLDER.
build() {
    [ ! -d "$KEEP/$1" ] || return 0
    copy "$1" "$WORK/$1"
    (cd "$WORK/$1" && PATH="$(scripts/install-blood.sh):$PATH" scripts/build-release.sh . linux-x64 "$WORK/$1.out" --test) < /dev/null
    mv "$WORK/$1.out" "$KEEP/$1"
    rm -rf "${WORK:?}/$1" "${WORK:?}/$1.git"
}

build "$NEW"
for v in "${VERSIONS[@]}"; do build "$(git rev-parse --verify "v$v^{commit}")"; done

bad=()
for v in "${VERSIONS[@]}"; do
    old="$KEEP/$(git rev-parse --verify "v$v^{commit}")"
    # What is out is not fetched here: the same build stands in for it.
    python3 -X utf8 scripts/windows-short.py "$old"/*.tar.gz "$KEEP/$NEW"/*.tar.gz "$old"/*.tar.gz works-on-linux || bad+=("$v ($?)")
done
copy "$NEW" "$WORK/tests"
PATH="$("$WORK/tests/scripts/install-blood.sh"):$PATH" python3 -X utf8 scripts/windows-tests.py "$WORK/tests" works || bad+=("tests ($?)")

if [ ${#bad[@]} -gt 0 ]; then echo "ONLY LINUX: not all held. 1 is wrong, 3 is that not all was seen: ${bad[*]}"; exit 1; fi
echo "ONLY LINUX: the scripts hold with ${VERSIONS[*]}. This says nothing about Windows"
