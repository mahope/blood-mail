#!/usr/bin/env bash
# Shows that the files in share/sodium are byte for byte those in the official release of libsodium. The sum below is the one of the
# release that was checked with the public keys of the project, see share/sodium/README.md.
#   scripts/sodium.sh [FILE]   FILE is libsodium-1.0.23.tar.gz. Without it, it is fetched
# For another version: check its signature first, then change VERSION and SUM, and copy the same files from it.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=1.0.23
SUM=7a43b97568d3a6b6dbfe1ccef8f13a7a0a04d8ec06499c0353014d5bfe47adf4
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
file=${1:-}
if [ -z "$file" ]; then
    file=$work/libsodium.tar.gz
    curl -fsSL --max-time 120 -o "$file" "https://download.libsodium.org/libsodium/releases/libsodium-$VERSION.tar.gz"
fi
echo "$SUM  $file" | sha256sum --check --quiet || { echo "sodium: this is not the release that was checked" >&2; exit 1; }
mkdir "$work/release"
tar xzf "$file" -C "$work/release" --strip-components=1
count=0
while IFS= read -r -d '' ours; do
    name=${ours#share/sodium/}
    [ "$name" != README.md ] || continue
    if [ -L "$ours" ] || ! cmp -s "$ours" "$work/release/$name"; then echo "sodium: $name is not as in the release" >&2; exit 1; fi
    count=$((count + 1))
done < <(find share/sodium ! -type d -print0)
[ "$count" -gt 0 ] || { echo "sodium: there is nothing in share/sodium" >&2; exit 1; }
echo "sodium: $count files are as in libsodium $VERSION"
