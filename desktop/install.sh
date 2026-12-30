#!/bin/sh
# Puts Blood Mail among the programs of this user, with its icon. Nobody has to be root, and nothing is moved: the program stays in this folder.
# After the folder is moved, run it again.
#   desktop/install.sh            desktop/install.sh --remove
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
app="$(dirname "$here")/mail-app"
share="${XDG_DATA_HOME:-$HOME/.local/share}"
entry="$share/applications/blood-mail.desktop"
icons="$share/icons/hicolor"
if [ "${1:-}" = --remove ]; then
    rm -f "$entry" "$icons/scalable/apps/blood-mail.svg" "$icons/256x256/apps/blood-mail.png"
    echo "Blood Mail is not among the programs any more. The program and your mail are where they were."
    exit 0
fi
[ $# -eq 0 ] || { echo "install: unknown option $1" >&2; exit 1; }
[ -x "$app" ] || { echo "install: there is no mail-app in $(dirname "$here")" >&2; exit 1; }
# These have a meaning in such a file, and `%` has one more.
case "$app" in *[\"\`\$\\%]*) echo "install: move the program to a folder without \" \` \$ \\ or % in its name" >&2; exit 1 ;; esac
case "$app" in *'
'*) echo "install: move the program to a folder without a line break in its name" >&2; exit 1 ;; esac
mkdir -p "$share/applications" "$icons/scalable/apps" "$icons/256x256/apps"
cp "$here/blood-mail.svg" "$icons/scalable/apps/blood-mail.svg"
cp "$here/blood-mail.png" "$icons/256x256/apps/blood-mail.png"
while IFS= read -r line; do
    case "$line" in Exec=*) printf 'Exec="%s"\n' "$app" ;; *) printf '%s\n' "$line" ;; esac
done < "$here/blood-mail.desktop" > "$entry.new"
mv "$entry.new" "$entry"
# Desktops look again by themselves, some of them sooner when they are told.
if command -v update-desktop-database > /dev/null; then update-desktop-database -q "$share/applications" || true; fi
echo "Blood Mail is among the programs now."
