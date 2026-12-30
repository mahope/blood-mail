#!/usr/bin/env bash
# Copies this project to a new folder, with our changes to Blood's packages applied. Build the app from it,
# not the released packages.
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
CACHE="${BLOOD_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/blood}/v1/pkgs"
# Every package of `ui` is copied: a name inside `ui.` may not be split between a copy and a release.
# No `mapfile`: macOS has bash 3.2.
LOCKED=()
while IFS= read -r entry; do LOCKED+=("$entry"); done < <(awk '/^ *name: "/ { split($0, n, "\""); name = n[2] }
  /hash: "blake3:/ && name ~ /^ui(\.|$)/ { sub(/.*blake3:/, ""); sub(/".*/, ""); print name, $0; name = "" }' package.lock)

mkdir -p "$DEST"
trap 'rm -rf "$DEST"' EXIT  # a half-made copy is of no use
git ls-files -z -- ':!spikes' | tar -c -f - --null -T - | tar -x -f - -C "$DEST"
cd "$DEST"

members=
for entry in "${LOCKED[@]}"; do
  name="${entry% *}" source="$CACHE/${entry#* }" folder="blood-${entry% *}"
  if [ ! -f "$source/package.blood" ]; then echo "patched-source: the source of $name is not in $source" >&2; exit 1; fi
  cp -R "$source" "$folder"
  chmod -R u+w "$folder"
  # A folder inside it with a package of its own is another package. Its tests need packages we do not lock.
  find "$folder" -mindepth 2 -name package.blood -print0 | while IFS= read -r -d '' p; do rm -rf "$(dirname "$p")"; done
  find "$folder" -name '*tests.blood' -delete
  # `batches` only says how to split the work of building, and names folders in their repository.
  sed -i.bak -e '/test_deps/d' -e '/test_caps/d' -e '/^ *batches: \[$/,/^ *\]$/d' "$folder/package.blood"
  members="$members\"$folder\", "
done
if [ ! -d blood-ui ]; then echo "patched-source: blood-ui is not in package.lock" >&2; exit 1; fi
patch --quiet --fuzz=0 -p3 -d blood-ui < "$REPO/patches/ui-scroll-by.patch"
patch --quiet --fuzz=0 -p3 -d blood-ui < "$REPO/patches/ui-windows-frame.patch"
patch --quiet --fuzz=0 -p3 -d blood-ui < "$REPO/patches/ui-right-button.patch"
patch --quiet --fuzz=0 -p3 -d blood-ui < "$REPO/patches/ui-pictures-on-dots.patch"
patch --quiet --fuzz=0 -p3 -d blood-ui < "$REPO/patches/ui-held-keys.patch"
patch --quiet --fuzz=0 -p4 -d blood-ui.app < "$REPO/patches/ui-app-held-keys.patch"
# What the app does with the changes, and its test.
cp "$REPO"/patches/app/*.blood app/

# Ours are found by name in the copy. What they use beside them still comes from the release.
sed -i.bak -e "s/members: \[/members: [$members/" workspace.blood
for f in ./*/package.blood; do
  case "$f" in ./blood-*) sed -i.bak -E '/source:/! s/Dep \{ name: "([a-z_.]+)"/Dep { name: "\1", source: .Blood/' "$f" ;; esac
  sed -i.bak -E -e '/name: "(ui|ui\.[a-z_]+)"/ { s/, source: \.Blood//; }' "$f"
  sed -i.bak -E -e '/name: "(ui|ui\.[a-z_]+)"/ { s/, allow_callbacks: \[[^]]*\]//; }' "$f"
done
find . -name '*.bak' -delete
blood pkg lock >/dev/null
if grep -qE 'name: "(ui|ui\.[a-z_]+)"' package.lock; then
  echo "patched-source: the copy would still use a released package" >&2; exit 1
fi
trap - EXIT
echo "$DEST"
