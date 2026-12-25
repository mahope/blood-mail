#!/usr/bin/env bash
# Installs the pinned Blood toolchain after checking its SHA-256. Prints the folder to add to PATH.
set -euo pipefail

VERSION=0.0.21
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)  TARGET=linux-x86_64; SHA=d04da5052614a835d88a8b8f8e6a49d1a0351bdb8d20b0428f71d397247ab53c ;;
  Linux-aarch64) TARGET=linux-arm64;  SHA=6b64e1616218c160e4d42788cf559bff881f454b457e60e7df96f60ffa298870 ;;
  Darwin-arm64)  TARGET=macos-arm64;  SHA=6e9ab48ee402bbec2d22ac5fcf414ab01d2fe5faec5a52c6204df1d299245f5a ;;
  MINGW64*-x86_64|MSYS*-x86_64) TARGET=windows-x86_64; SHA=14a9f40f751ad9c623b910f37febeb1b6077b25432b237b0650890751e27f664 ;;
  *) echo "install-blood: no Blood release for $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

ROOT="${BLOOD_ROOT:-$HOME/.local/share/blood}"
DEST="$ROOT/$VERSION"
# The one for Windows is a zip, with the program in a folder of its own.
case "$TARGET" in windows-*) BIN="$DEST/bin" KIND=zip ;; *) BIN="$DEST" KIND=tar.gz ;; esac
if [ ! -x "$BIN/blood" ]; then
  mkdir -p "$ROOT"
  TMP="$(mktemp -d "$ROOT/.install.XXXXXX")"
  trap 'rm -rf "$TMP"' EXIT
  FILE="blood-$VERSION-$TARGET.$KIND"
  curl -fsSL --retry 3 -o "$TMP/$FILE" "https://github.com/anomalyco/blood/releases/download/v$VERSION/$FILE"
  if command -v sha256sum >/dev/null; then GOT="$(sha256sum "$TMP/$FILE")"; else GOT="$(shasum -a 256 "$TMP/$FILE")"; fi
  if [ "${GOT%% *}" != "$SHA" ]; then
    echo "install-blood: checksum mismatch for $FILE" >&2
    echo "  expected $SHA" >&2
    echo "  got      ${GOT%% *}" >&2
    exit 1
  fi
  mkdir "$TMP/out"
  if [ "$KIND" = tar.gz ]; then tar -xzf "$TMP/$FILE" -C "$TMP/out"
  elif command -v unzip >/dev/null; then unzip -q "$TMP/$FILE" -d "$TMP/out"
  else
    # The tar of Windows itself reads a zip, and the one of Git Bash does not.
    "$(cygpath -S)/tar.exe" -xf "$(cygpath -w "$TMP/$FILE")" -C "$(cygpath -w "$TMP/out")"
  fi
  rm -rf "$DEST"
  mv "$TMP/out" "$DEST"
fi
echo "$BIN"
