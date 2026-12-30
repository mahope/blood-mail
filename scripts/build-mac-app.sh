#!/usr/bin/env bash
# Builds the app for a Mac from a copy made by scripts/patched-source.sh: a folder that Finder shows as one program, with the window, the command
# line, the fonts and the icon in it.
#   scripts/build-mac-app.sh SOURCE OUT [--test]
# It accepts what our keys sign, or with --test what the keys for tests do. It is signed by nobody: macOS wants a signature to run it at all, so it
# has one without a name, and says that it does not know who made it. Some minutes.
set -euo pipefail
[ "$(uname -s)" = Darwin ] || { echo "build-mac-app: this is not a Mac" >&2; exit 1; }
SOURCE="$(cd "${1:?usage: scripts/build-mac-app.sh SOURCE OUT}" && pwd)"
mkdir -p "${2:?no folder for the result}"
OUT="$(cd "$2" && pwd)"
cd "$SOURCE"

said() { sed -n "s/^pub const $1: str = \"\(.*\)\"\$/\1/p" program/program.blood; }
VERSION="$(said VERSION)" NAME="$(said NAME)" TITLE="$(said TITLE)"
[ -n "$VERSION" ] && [ -n "$NAME" ] && [ -n "$TITLE" ]
KEYS=; case "${3:-}" in "") KEYS="$(scripts/real-keys.sh .)" ;; --test) ;; *) echo "build-mac-app: unknown option $3" >&2; exit 1 ;; esac

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
APP="$STAGE/$TITLE.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/fonts"
blood pkg fetch
blood build cli --release -o "$APP/Contents/MacOS/$NAME"
blood build app --release -o "$APP/Contents/MacOS/$NAME-app"
for f in "$NAME" "$NAME-app"; do
    for key in $KEYS; do grep -aqF "$key" "$APP/Contents/MacOS/$f" || { echo "build-mac-app: $f does not have our keys" >&2; exit 1; }; done
done
cp app/fonts/*.ttf app/fonts/OFL.txt "$APP/Contents/Resources/fonts/"
cp app/icon/app.icns "$APP/Contents/Resources/app.icns"
{ cat LICENSE; echo; cat core/ENCODING-LICENSE.txt; } > "$APP/Contents/Resources/LICENSE.txt"
cp share/sodium/LICENSE "$APP/Contents/Resources/LICENSE-libsodium.txt"
scripts/engine-licenses.sh > "$APP/Contents/Resources/LICENSE-engine.txt"
# The oldest macOS that it can start on is what the compiler wrote in it.
OLDEST="$(vtool -show-build "$APP/Contents/MacOS/$NAME-app" | awk '$1 == "minos" { print $2; exit }')"
[ -n "$OLDEST" ]
cat > "$APP/Contents/Info.plist" <<END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>$TITLE</string>
    <key>CFBundleDisplayName</key><string>$TITLE</string>
    <key>CFBundleIdentifier</key><string>io.github.mahope.blood-mail</string>
    <key>CFBundleExecutable</key><string>$NAME-app</string>
    <key>CFBundleIconFile</key><string>app</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleShortVersionString</key><string>$VERSION</string>
    <key>CFBundleVersion</key><string>$VERSION</string>
    <key>LSMinimumSystemVersion</key><string>$OLDEST</string>
    <key>LSApplicationCategoryType</key><string>public.app-category.productivity</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSPrincipalClass</key><string>NSApplication</string>
</dict>
</plist>
END
plutil -lint -s "$APP/Contents/Info.plist"
xattr -cr "$APP"
# What is inside first, and then all of it.
codesign --force --sign - "$APP/Contents/MacOS/$NAME"
codesign --force --sign - "$APP"

[ "$("$APP/Contents/MacOS/$NAME" --version)" = "$VERSION" ] || { echo "build-mac-app: the program does not say $VERSION" >&2; exit 1; }
codesign --verify --strict --deep "$APP"
ARCHIVE="$OUT/$NAME-$VERSION-macos-$(uname -m).tar.gz"
COPYFILE_DISABLE=1 tar -C "$STAGE" --uid 0 --gid 0 -czf "$ARCHIVE" "$TITLE.app"
ls -l "$ARCHIVE"
