#!/usr/bin/env bash
# Puts the public keys of our releases in a copy of the source, in place of the ones that are for tests.
#   scripts/real-keys.sh DIR      prints the two keys
# The code keeps the keys for tests, so that its tests can sign. Only what is released, and the tool that signs it, have these.
set -euo pipefail
DIR="${1:?usage: scripts/real-keys.sh DIR}"
FILE="$DIR/update/keys.blood"
stop() { echo "real-keys: $*" >&2; exit 1; }

# This changes a file, so it is only for a copy.
[ ! -e "$DIR/.git" ] || stop "$DIR is not a copy"
{ read -r first && read -r second; } < "$DIR/update/release.keys" || stop "update/release.keys has no two keys"
[ "$(cat "$DIR/update/release.keys")" = "$first"$'\n'"$second" ] || stop "update/release.keys has more than two keys"
[ "$first" != "$second" ] || stop "the two keys are the same"
for key in "$first" "$second"; do
    [ "${#key}" = 64 ] || stop "a key does not have 64 digits"
    case "$key" in *[!0-9a-f]*) stop "a key is not hexadecimal" ;; esac
done
awk -v first="$first" -v second="$second" '
    /^pub const KEYS: \[str; 2\] = \[$/ { print; print "    \"" first "\","; print "    \"" second "\","; skip = 1; seen++; next }
    skip && /^\]$/ { skip = 0 }
    !skip { print }
    END { exit seen != 1 || skip }' "$FILE" > "$FILE.new" || { rm -f "$FILE.new"; stop "cannot find the keys in $FILE"; }
mv "$FILE.new" "$FILE"
echo "$first $second"
