#!/usr/bin/env bash
# Pictures of the list and an open message with labels, light and dark, without a screen. Only invented mail.
# Usage: scripts/label-pictures.sh OUT
set -euo pipefail
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"
ROOM="${RUNNER_TEMP:-/tmp}/pictures"
mkdir -p "$ROOM"
# Blood takes headers of the system only from where the system has them, so on this machine they are installed. Those of wgpu-native too.
sudo apt-get install -y -qq --no-install-recommends libwayland-dev libxkbcommon-dev libxcb1-dev libxcb-randr0-dev libxcb-render0-dev \
    libfontconfig-dev libfreetype-dev libharfbuzz-dev libdbus-1-dev > /dev/null
curl -fsSL --retry 3 -o "$ROOM/wgpu.zip" https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip
echo "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a  $ROOM/wgpu.zip" | sha256sum -c --quiet
python3 -I -m zipfile -e "$ROOM/wgpu.zip" "$ROOM/wgpu"
sudo mkdir -p /usr/include/webgpu
sudo cp "$ROOM"/wgpu/include/webgpu/*.h /usr/include/webgpu/
sudo cp /usr/lib/x86_64-linux-gnu/dbus-1.0/include/dbus/dbus-arch-deps.h /usr/include/dbus-1.0/dbus/
sudo cp "$ROOM/wgpu/lib/libwgpu_native.a" /usr/lib/x86_64-linux-gnu/
CLANG="$(command -v "${BLOOD_CC:-clang}")"
printf '#!/bin/sh\nexec "%s" -DUI_LINUX_HAS_WGPU=1 -I/usr/include/freetype2 -I/usr/include/harfbuzz -I/usr/include/dbus-1.0 -Wno-unused-command-line-argument "$@"\n' "$CLANG" > "$ROOM/cc"
chmod +x "$ROOM/cc"
export BLOOD_CC="$ROOM/cc"
blood build cli --dev -o "$ROOM/mail"
blood build app --release -o "$ROOM/mail-app"

export HOME="$ROOM/home" XDG_CONFIG_HOME="$ROOM/home/config" XDG_STATE_HOME="$ROOM/home/state" XDG_RUNTIME_DIR="$ROOM/home/run"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
unset WAYLAND_DISPLAY
DB="$ROOM/demo.db"
python3 scripts/demo-store.py "$ROOM/mail" "$DB"
ids() { python3 -I -c 'import sqlite3,sys; print(*[r[0] for r in sqlite3.connect(sys.argv[1]).execute("SELECT id FROM messages WHERE subject LIKE ?", (sys.argv[2],))])' "$DB" "$1"; }
put() { local label=$1; shift; "$ROOM/mail" --store "$DB" label "$label" "$@" > /dev/null; }
# shellcheck disable=SC2046
for l in Rowing Home "Customers/Northern harbour/2026"; do put "$l" $(ids "Start here%"); done
# shellcheck disable=SC2046
put "Boat hall" $(ids "%boat hall%")
# shellcheck disable=SC2046
put "Repairs" $(ids "Can you mend%")
python3 -I -c 'import sqlite3,sys; d=sqlite3.connect(sys.argv[1]); r=d.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone(); n=d.execute("SELECT count(DISTINCT label) FROM labelled").fetchone()[0]; print("labels on mail:", n); sys.exit(0 if r[0]==0 and n>=5 else 1)' "$DB"

export DISPLAY=:99
Xvfb :99 -screen 0 1280x800x24 > "$OUT/xvfb.txt" 2>&1 &
X=$!
sleep 3
BAD=0
picture() {  # name, light or dark, steps
  cp "$DB" "$ROOM/$1.db"
  MAIL_LOOK=$2 MAIL_PLAY="$3" "$ROOM/mail-app" "$ROOM/$1.db" > "$OUT/$1.txt" 2>&1 &
  local a=$!
  sleep 25
  if kill -0 $a 2> /dev/null; then import -window root "$OUT/$1.png" || BAD=1; else echo "$1: the window ended"; tail -10 "$OUT/$1.txt"; BAD=1; fi
  kill $a 2> /dev/null || true
  wait $a 2> /dev/null || true
  sleep 2
}
for look in light dark; do
  picture "list-$look" "$look" ""
  picture "open-$look" "$look" "open"
  picture "thread-$look" "$look" "down open"
done
kill $X 2> /dev/null || true
ls -l "$OUT"
exit $BAD
