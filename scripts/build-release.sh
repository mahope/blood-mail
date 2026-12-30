#!/usr/bin/env bash
# Builds the programs of a release from a copy made by scripts/patched-source.sh, and packs them for one system.
#   scripts/build-release.sh SOURCE linux-x64|windows-x64 OUT [--test]
# They accept what our keys sign, or with --test what the keys for tests do. It changes the copy.
# On Windows it runs in Git Bash, with the variables of vcvars64.bat.
set -euo pipefail
SOURCE="$(cd "${1:?usage: scripts/build-release.sh SOURCE SYSTEM OUT}" && pwd)"
SYSTEM="${2:?no system}"
mkdir -p "${3:?no folder for the result}"
OUT="$(cd "$3" && pwd)"
cd "$SOURCE"

VERSION="$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' program/program.blood)"
NAME="$(sed -n 's/^pub const NAME: str = "\(.*\)"$/\1/p' program/program.blood)"
[ -n "$VERSION" ] && [ -n "$NAME" ]
KEYS=; case "${4:-}" in "") KEYS="$(scripts/real-keys.sh .)" ;; --test) ;; *) echo "build-release: unknown option $4" >&2; exit 1 ;; esac
END=; case "$SYSTEM" in linux-x64) ;; windows-x64) END=.exe ;; *) echo "build-release: unknown system $SYSTEM" >&2; exit 1 ;; esac

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
blood pkg fetch
# The linker adds what LINK says. Blood asks for the C runtime of Visual C++ as a library that Windows does not come with, so ours are put
# before it: they go into the program. The C library of Windows itself stays outside. https://github.com/anomalyco/blood/issues/1470
# (With - and not /, which Git Bash can take for a path.)
if [ "$SYSTEM" = windows-x64 ]; then export LINK="libcmt.lib libvcruntime.lib -nodefaultlib:libucrt"; fi
blood build cli --release -o "$STAGE/$NAME$END"
if [ "$SYSTEM" = windows-x64 ]; then
    # Also the icon, and no console window for the app.
    (cd app/icon && MSYS_NO_PATHCONV=1 rc.exe /nologo /fo app.res app.rc)
    LINK="$LINK $(cygpath -w "$PWD/app/icon/app.res") /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup" blood build app --release -o "$STAGE/$NAME-app$END"
else
    blood build app --release -o "$STAGE/$NAME-app$END"
    # Without the headers of what `ui` draws with, it builds a program that cannot open a window, and says so in it.
    if grep -q "ui linux: built without" "$STAGE/$NAME-app"; then
        echo "build-release: the app cannot open a window when it is built here, so it is left out. See docs/releasing.md" >&2
        rm "$STAGE/$NAME-app"
    fi
fi
if [ -f "$STAGE/$NAME-app$END" ]; then
    mkdir "$STAGE/fonts"
    cp app/fonts/*.ttf app/fonts/OFL.txt "$STAGE/fonts/"
fi
if [ "$SYSTEM" = windows-x64 ]; then python scripts/windows-imports.py "$STAGE/$NAME$END" "$STAGE/$NAME-app$END"; fi
{ cat LICENSE; echo; cat core/ENCODING-LICENSE.txt; } > "$STAGE/LICENSE.txt"
# The one of libsodium asks to be with every copy, also of what it was built into.
cp share/sodium/LICENSE "$STAGE/LICENSE-libsodium.txt"
# The same for the engine that draws messages, and what it has from others.
scripts/engine-licenses.sh > "$STAGE/LICENSE-engine.txt"
[ "$("$STAGE/$NAME$END" --version)" = "$VERSION" ] || { echo "build-release: the program does not say $VERSION" >&2; exit 1; }
for f in "$STAGE/$NAME$END" "$STAGE/$NAME-app$END"; do
    [ -f "$f" ] || continue
    for key in $KEYS; do grep -aqF "$key" "$f" || { echo "build-release: $(basename "$f") does not have our keys" >&2; exit 1; }; done
done

# The files are in one order and have no owner or time, so the same files give the same archive.
cd "$STAGE"
FILES=("$NAME$END" LICENSE.txt LICENSE-libsodium.txt LICENSE-engine.txt)
if [ -f "$NAME-app$END" ]; then FILES=("$NAME$END" "$NAME-app$END" LICENSE.txt LICENSE-libsodium.txt LICENSE-engine.txt fonts/*); fi
tar --format=ustar --owner=0 --group=0 --numeric-owner --mode='u=rwX,go=rX' --mtime='2026-01-01 00:00Z' -cf - "${FILES[@]}" |
    gzip -9n > "$OUT/$NAME-$VERSION-$SYSTEM.tar.gz"
ls -l "$OUT"
