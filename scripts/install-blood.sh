#!/usr/bin/env bash
# Installs the pinned Blood toolchain after checking its SHA-256. Prints the folder to add to PATH.
set -euo pipefail

VERSION=0.0.19
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)  TARGET=linux-x86_64; SHA=1ed9c1a22f26a5de04901a0cd2ac4e5dc86fc74dc1151231d30cc01f88a1b9c8 ;;
  Linux-aarch64) TARGET=linux-arm64;  SHA=248d179c4d42c238a05ab8508b5de2c9ee32782290532274e8056393e46d1e90 ;;
  Darwin-arm64)  TARGET=macos-arm64;  SHA=7cbb55dae59d7224e2d1fb1c6a204a4d360105c258f7a8a0e463637ced922128 ;;
  *) echo "install-blood: no Blood release for $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

ROOT="${BLOOD_ROOT:-$HOME/.local/share/blood}"
DEST="$ROOT/$VERSION"
if [ ! -x "$DEST/blood" ]; then
  mkdir -p "$ROOT"
  TMP="$(mktemp -d "$ROOT/.install.XXXXXX")"
  trap 'rm -rf "$TMP"' EXIT
  FILE="blood-$VERSION-$TARGET.tar.gz"
  curl -fsSL --retry 3 -o "$TMP/$FILE" "https://github.com/anomalyco/blood/releases/download/v$VERSION/$FILE"
  if command -v sha256sum >/dev/null; then GOT="$(sha256sum "$TMP/$FILE")"; else GOT="$(shasum -a 256 "$TMP/$FILE")"; fi
  if [ "${GOT%% *}" != "$SHA" ]; then
    echo "install-blood: checksum mismatch for $FILE" >&2
    echo "  expected $SHA" >&2
    echo "  got      ${GOT%% *}" >&2
    exit 1
  fi
  mkdir "$TMP/out"
  tar -xzf "$TMP/$FILE" -C "$TMP/out"
  rm -rf "$DEST"
  mv "$TMP/out" "$DEST"
fi
echo "$DEST"
