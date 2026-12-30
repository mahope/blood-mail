#!/usr/bin/env bash
# Gets what the window for Linux is built with, and prints the path of a compiler that finds it. Nothing is installed and nobody has to be root:
# the packages come from the Ubuntu or Debian that this runs on, checked by apt with its own keys, and are only unpacked in a folder.
#   export BLOOD_CC="$(scripts/linux-window.sh FOLDER)"
# It uses the Clang that BLOOD_CC says now. See patches/README.md for what draws the window.
set -euo pipefail
mkdir -p "${1:?usage: scripts/linux-window.sh FOLDER}"
ROOM="$(cd "$1" && pwd)"
fail() { echo "linux-window: $*" >&2; exit 1; }
[ "${LINUX_WINDOW_FOR:-$(uname -s)-$(uname -m)}" = Linux-x86_64 ] || fail "only for Linux on x86-64"
CC="$(command -v "${BLOOD_CC:-clang}")" || fail "no Clang at ${BLOOD_CC:-clang}"

# What draws. The release of wgpu-native that this version of `ui` is made for, with the hash it had on 2026-12-30.
WGPU=https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip
WGPU_HASH=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a

# A folder of its own for apt, so that neither its lists nor what is installed here is touched.
mkdir -p "$ROOM/apt/state/lists/partial" "$ROOM/apt/cache/archives/partial" "$ROOM/debs" "$ROOM/root" "$ROOM/wgpu"
: > "$ROOM/apt/status"
APT=(apt-get -qq -o Acquire::Retries=3 -o APT::Architecture=amd64 -o APT::Architectures::=amd64 -o APT::Sandbox::User="$(id -un)"
    -o Dir::State="$ROOM/apt/state" -o Dir::State::status="$ROOM/apt/status" -o Dir::Cache="$ROOM/apt/cache")
"${APT[@]}" update >&2
# The libraries themselves too, because the names that the linker looks for are links to them.
(cd "$ROOM/debs" && "${APT[@]}" download \
    libwayland-dev libwayland-client0 libxkbcommon-dev libxkbcommon0 libxcb1-dev libxcb1 libxcb-randr0-dev libxcb-randr0 \
    libxcb-render0-dev libxcb-render0 libfontconfig-dev libfontconfig1 libfreetype-dev libfreetype6 libharfbuzz-dev libharfbuzz0b \
    libdbus-1-dev libdbus-1-3 >&2)
for deb in "$ROOM"/debs/*.deb; do dpkg-deb -x "$deb" "$ROOM/root"; done

curl -fsSL --retry 3 -o "$ROOM/wgpu.zip" "$WGPU"
echo "$WGPU_HASH  $ROOM/wgpu.zip" | sha256sum -c --quiet >&2 || fail "wgpu-native is not the file it was"
python3 -I -m zipfile -e "$ROOM/wgpu.zip" "$ROOM/wgpu"
# With only this one of its two libraries it goes into the program, which then needs no library that Linux does not come with.
mkdir -p "$ROOM/lib"
cp "$ROOM/wgpu/lib/libwgpu_native.a" "$ROOM/lib/"

U="$ROOM/root/usr" L="$ROOM/root/usr/lib/x86_64-linux-gnu"
for f in "$U/include/wayland-client.h" "$U/include/xcb/randr.h" "$U/include/dbus-1.0/dbus/dbus.h" "$L/dbus-1.0/include/dbus/dbus-arch-deps.h" \
    "$L/libwayland-client.so" "$L/libxkbcommon.so" "$L/libxcb.so" "$L/libxcb-randr.so" "$L/libfontconfig.so" "$L/libfreetype.so" "$L/libharfbuzz.so" "$L/libdbus-1.so" \
    "$ROOM/wgpu/include/webgpu/webgpu.h" "$ROOM/wgpu/include/webgpu/wgpu.h"; do
    [ -e "$f" ] || fail "nothing at $f"
done
# Blood clears the variables that Clang would find these with. Paths with a space are kept whole.
cat > "$ROOM/cc" <<END
#!/bin/sh
exec "$CC" -DUI_LINUX_HAS_WGPU=1 "-I$ROOM/wgpu/include" "-I$U/include" "-I$U/include/freetype2" "-I$U/include/harfbuzz" \\
    "-I$U/include/dbus-1.0" "-I$L/dbus-1.0/include" "-L$ROOM/lib" "-L$L" -Wno-unused-command-line-argument "\$@"
END
chmod +x "$ROOM/cc"
echo "$ROOM/cc"
