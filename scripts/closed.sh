#!/usr/bin/env bash
# scripts/server-test.sh without a container and without root: the mail server is an ordinary program in a closed room (bubblewrap).
# Usage: BIN=FOLDER scripts/closed.sh SERVER [test...]. The tests are those of scripts/server-test.sh.
#   BIN     a folder with `mail` and `live`, built as scripts/server-test.sh does it. Nothing is built in here
#   SERVER  the file stalwart-x86_64-unknown-linux-gnu.tar.gz of the version below, downloaded by you. It is checked before it is
#           unpacked. `scripts/closed.sh address` prints where it is
# In the room there is no network but its own 127.0.0.1, so no mail can leave, and nobody outside can reach the server. It sees the
# system's programs, this source, BIN and an empty folder, and can write only in that folder. It does not see your home, other disks or
# the sockets of other programs. When the test ends, or is stopped, everything in the room ends with it, and the folder is removed.
# The folder is made in TMPDIR, and needs a few GB. OVER, MESSAGES, ROUNDS, KILLS, SENDS, LATER_KILLS, SEED and LONGEST work as they do there.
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
[ -x "$bin/mail" ] && [ -x "$bin/live" ] || fail "there is no mail and live in $bin"
source=$(realpath "$(dirname "$0")/..")

room=$(mktemp -d)
trap 'rm -rf "$room"' EXIT
mkdir "$room/server" "$room/tmp"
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
# The server listens on 143 and 587 too, which takes a right that is worth nothing outside of the room.
bwrap --unshare-all --die-with-parent --new-session --cap-add CAP_NET_BIND_SERVICE --clearenv \
    --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LANG C.UTF-8 --setenv BIN /bin-of-mail \
    --setenv BLOOD_MAIL_PROGRAM /server/stalwart --setenv BLOOD_MAIL_FOLDER /tmp/server \
    --ro-bind /usr /usr --ro-bind /etc /etc "${system[@]}" --proc /proc --dev /dev --tmpfs /run \
    --bind "$room/tmp" /tmp --ro-bind "$room/server" /server --ro-bind "$bin" /bin-of-mail --ro-bind "$source" /source \
    --chdir /source bash scripts/server-test.sh "$@"
