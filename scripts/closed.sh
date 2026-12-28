#!/usr/bin/env bash
# scripts/server-test.sh without a container and without root: the mail server is an ordinary program in a closed room (bubblewrap).
# Usage: BIN=FOLDER scripts/closed.sh SERVER [test...]. The tests are those of scripts/server-test.sh.
#   BIN     a folder with `mail` and `live`, built as scripts/server-test.sh does it. Nothing is built in here
#   SERVER  the file stalwart-x86_64-unknown-linux-gnu.tar.gz of the version below, downloaded by you. It is checked before it is
#           unpacked. `scripts/closed.sh address` prints where it is
# In the room there is no network but its own 127.0.0.1, so no mail can leave, and no other user can reach the server. It sees /usr and
# /etc as you can read them, `scripts` and `dev` from here, copies of `mail` and `live`, and an empty folder, which is the only place on
# the disk where it can write. It does not see your home, other disks or the sockets and processes of others.
# When the test ends, or is told to stop, everything in the room ends, and then the folder is removed. It is made in TMPDIR, is called
# blood-mail-room.*, and needs a few GB. When this script is killed with SIGKILL the room ends too, but the folder is still there.
# Nothing limits its memory. The version of the server is not the one that dev/server/server.sh has in its container.
# Some systems let only programs with a profile make a room. Then bubblewrap says so.
# OVER, MESSAGES, ROUNDS, KILLS, SENDS, LATER_KILLS, SEED and LONGEST work as they do in scripts/server-test.sh.
set -euo pipefail
VERSION=v1.3.2
SUM=93f67daa04f446db3ed077549e116f0aa8cd25e23fc8d26616fcfcdc5c56aa45
fail() { echo "closed: $*" >&2; exit 1; }
if [ "${1:-}" = address ]; then echo "https://github.com/stalwartlabs/stalwart/releases/download/$VERSION/stalwart-x86_64-unknown-linux-gnu.tar.gz"; exit; fi
[ $# -gt 0 ] && [ -f "$1" ] || fail "say where the server is. The first lines of this file tell how"
[ "$(id -u)" != 0 ] || fail "not as root"
command -v bwrap > /dev/null || fail "bubblewrap is needed"
server=$(realpath "$1"); shift
bin=$(realpath "${BIN:?a folder with mail and live}")
[ -f "$bin/mail" ] && [ -f "$bin/live" ] || fail "there is no mail and live in $bin"
source=$(realpath "$(dirname "$0")/..")

room= inside=
# First the room, and then the folder: what still runs in there makes new files.
leave() {
    # Being told twice does not stop this.
    trap '' HUP INT TERM
    [ -n "$room" ] || return 0
    if [ -n "$inside" ]; then kill -KILL "$inside" 2> /dev/null || true; wait "$inside" 2> /dev/null || true; fi
    # The last of them can need a moment to end.
    for _ in $(seq 25); do rm -rf "$room" 2> /dev/null && return; sleep 0.2; done
    echo "closed: $room is still there" >&2
}
trap leave EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
room=$(mktemp -d -t blood-mail-room.XXXXXX)
mkdir "$room/server" "$room/tmp" "$room/bin"
cp "$bin/mail" "$bin/live" "$room/bin/"
chmod 755 "$room/bin/mail" "$room/bin/live"
# What is checked is what is unpacked.
cp "$server" "$room/server.tar.gz"
echo "$SUM  $room/server.tar.gz" | sha256sum -c --quiet || fail "this is not the server that is known, $VERSION"
tar -xzf "$room/server.tar.gz" -C "$room/server" --no-same-owner stalwart
chmod 755 "$room/server/stalwart"

system=()
for i in /bin /sbin /lib /lib64; do
    if [ -L "$i" ]; then system+=(--symlink "$(readlink "$i")" "$i"); elif [ -d "$i" ]; then system+=(--ro-bind "$i" "$i"); fi
done
for i in OVER MESSAGES ROUNDS KILLS SENDS LATER_KILLS SEED LONGEST; do
    if [ -n "${!i:-}" ]; then system+=(--setenv "$i" "${!i}"); fi
done
# What this script was started with open would be open in there too. 255 is this script, which bash keeps to itself.
for i in /proc/self/fd/*; do
    i=${i##*/}
    if [ "$i" -gt 2 ] && [ "$i" != 255 ]; then exec {i}>&-; fi
done
bwrap --unshare-all --die-with-parent --new-session --clearenv \
    --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LANG C.UTF-8 --setenv BIN /bin-of-mail \
    --setenv BLOOD_MAIL_PROGRAM /server/stalwart --setenv BLOOD_MAIL_FOLDER /tmp/server \
    --ro-bind /usr /usr --ro-bind /etc /etc "${system[@]}" --proc /proc --dev /dev --tmpfs /run \
    --bind "$room/tmp" /tmp --ro-bind "$room/server" /server --ro-bind "$room/bin" /bin-of-mail \
    --ro-bind "$source/scripts" /source/scripts --ro-bind "$source/dev" /source/dev \
    --remount-ro /run --remount-ro / --chdir /source bash scripts/server-test.sh "$@" < /dev/null &
inside=$!
code=0; wait "$inside" || code=$?
# It has ended, so its number can be that of another by now.
inside=
exit "$code"
