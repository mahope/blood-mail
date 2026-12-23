#!/usr/bin/env bash
# Copies this project to a new folder, with our changes to Blood's packages applied. Windows builds use it.
#   scripts/patched-source.sh DIR
# Uncommitted changes to tracked files are included. `patches/README.md` says what each patch is for.
set -euo pipefail

DEST="${1:?usage: scripts/patched-source.sh DIR}"
if [ -e "$DEST" ]; then echo "patched-source: $DEST exists" >&2; exit 1; fi
case "$DEST" in /*) ;; *) DEST="$PWD/$DEST" ;; esac
cd "$(dirname "$0")/.."
REPO="$PWD"

# The source is the one package.lock names, so it is the same code the other builds use.
blood pkg fetch >/dev/null
HASH="$(awk '/name: "bsqlite"/ { found = 1 } found && /hash:/ { sub(/.*blake3:/, ""); sub(/".*/, ""); print; exit }' package.lock)"
SOURCE="${XDG_CACHE_HOME:-$HOME/.cache}/blood/pkgs/$HASH"
if [ -z "$HASH" ] || [ ! -f "$SOURCE/package.blood" ]; then
  echo "patched-source: the source of bsqlite is not in $SOURCE" >&2; exit 1
fi

mkdir -p "$DEST"
trap 'rm -rf "$DEST"' EXIT  # a half-made copy is of no use
git ls-files -z -- ':!spikes' | tar -c -f - --null -T - | tar -x -f - -C "$DEST"
cp -R "$SOURCE" "$DEST/bsqlite"
chmod -R u+w "$DEST/bsqlite"
cd "$DEST"
patch --quiet --fuzz=0 -p3 -d bsqlite < "$REPO/patches/bsqlite-windows-lease.patch"

# The package's own tests need a package that is not in the lock file.
find bsqlite -name '*tests.blood' -delete
sed -i.bak -e '/test_deps/d' -e '/test_caps/d' bsqlite/package.blood
sed -i.bak -e 's/members: \[/members: ["bsqlite", /' workspace.blood
sed -i.bak -e 's/name: "bsqlite", source: .Blood/name: "bsqlite"/' store/package.blood
rm -f bsqlite/package.blood.bak workspace.blood.bak store/package.blood.bak
blood pkg lock >/dev/null
if ! grep -q 'members: \["bsqlite"' workspace.blood || grep -q 'name: "bsqlite", source' ./*/package.blood; then
  echo "patched-source: the copy would still use the released bsqlite" >&2; exit 1
fi
trap - EXIT
echo "$DEST"
