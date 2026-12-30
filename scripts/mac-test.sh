#!/usr/bin/env bash
# Tests on a Mac what only its own system can answer: who can read a file, also with access lists and on a disk that ignores who owns what,
# whether the system is dark, and HTML and files on a clipboard of its own. A few seconds. It needs only Clang, opens no window, and leaves
# the clipboard, the settings and the keychain alone.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -s)" = Darwin ] || { echo "mac-test: this is not a Mac"; exit 0; }
dir=$(mktemp -d)
mounted=
finish() {
    if [ -n "$mounted" ]; then hdiutil detach -quiet "$mounted" || hdiutil detach -quiet -force "$mounted"; fi
    chmod -R -N "$dir"  # one of the lists says that nobody may take the file away
    rm -rf "$dir"
}
trap finish EXIT
clang -fobjc-arc -Wall -Wextra -Werror -Wno-unused-function -I own -I look -I desk -framework AppKit scripts/mac-test.m -o "$dir/try"

at="$dir/files"
mkdir -m 700 "$at" "$at/hands-down"
make() { (umask 077; : > "$1"); }
for name in ours read staff mine deny both; do make "$at/$name"; done
make "$at/open"; chmod 644 "$at/open"
chmod +a "everyone allow read" "$at/read"
chmod +a "group:staff allow append" "$at/staff"
chmod +a "$(id -un) allow read,write" "$at/mine"
chmod +a "everyone deny delete" "$at/deny"
chmod +a "everyone allow read" "$at/both"; chmod +a "everyone deny delete" "$at/both"
chmod +a "everyone allow read,file_inherit" "$at/hands-down"
make "$at/hands-down/new"
ln -s "$at/ours" "$at/link"
"$dir/try" rights "$at/ours" 1 "$at" 1 "$at/open" 0 "$at/read" 0 "$at/staff" 0 "$at/mine" 1 "$at/deny" 1 "$at/both" 0 "$at/hands-down" 0 "$at/hands-down/new" 0 "$at/link" -9 /usr 2 /etc/passwd 2 "$HOME" "$([ "$(stat -f %Lp "$HOME")" = 700 ] && echo 1 || echo 0)"

# Everybody who uses such a disk is the owner of all that is on it. Then the mode keeps nobody out.
for owners in on off; do
    hdiutil create -quiet -size 4m -fs HFS+ -volname "mail test $owners" "$dir/$owners.dmg"
    mkdir "$dir/$owners"
    hdiutil attach -quiet -nobrowse -noautoopen -owners "$owners" -mountpoint "$dir/$owners" "$dir/$owners.dmg"
    mounted="$dir/$owners"
    make "$mounted/key"
    "$dir/try" rights "$mounted/key" "$([ "$owners" = on ] && echo 1 || echo 0)"
    hdiutil detach -quiet "$mounted"
    mounted=
done

# What is said here goes before the setting of the owner, and only for this one program.
"$dir/try" look 1 -AppleInterfaceStyle Dark
"$dir/try" look 0 -AppleInterfaceStyle Light
"$dir/try" desk "$at"
echo "mac-test: all of it is as it should be"
