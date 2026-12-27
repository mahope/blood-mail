#!/usr/bin/env bash
# Locks files so that only who has the key can open them, and opens them. A release build uses it, because everybody who is signed in to
# GitHub can get what a run there keeps.
#   scripts/seal.sh lock CERTIFICATE OUT FILE...      makes FILE.sealed in the folder OUT, and prints the SHA-256 of FILE
#   scripts/seal.sh open KEY CERTIFICATE OUT FILE...  makes the file again in the folder OUT, from FILE.sealed
# It needs OpenSSL 3.
set -euo pipefail
stop() { echo "seal: $*" >&2; exit 1; }
do="${1:-}"; shift || true
case "$do" in
    lock)
        [ $# -ge 3 ] || stop "usage: scripts/seal.sh lock CERTIFICATE OUT FILE..."
        certificate="$1" out="$2"; shift 2
        mkdir -p "$out"
        for f in "$@"; do
            name="$(basename "$f")"
            openssl cms -encrypt -binary -aes-256-gcm -outform DER -in "$f" -out "$out/$name.sealed" -recip "$certificate" \
                -keyopt rsa_padding_mode:oaep || stop "cannot lock $f"
            echo "$(sha256sum < "$f" | cut -c1-64)  $name"
        done
        ;;
    open)
        [ $# -ge 4 ] || stop "usage: scripts/seal.sh open KEY CERTIFICATE OUT FILE..."
        key="$1" certificate="$2" out="$3"; shift 3
        mkdir -p "$out"
        for f in "$@"; do
            case "$f" in *.sealed) ;; *) stop "$f is not a locked file" ;; esac
            to="$out/$(basename "$f" .sealed)"
            [ ! -e "$to" ] || stop "$to is there already"
            # OpenSSL writes while it reads, and finds out at the end whether the file was changed. So the file gets its name last.
            openssl cms -decrypt -binary -inform DER -in "$f" -out "$to.part" -inkey "$key" -recip "$certificate" 2>/dev/null ||
                stop "cannot open $f: it is damaged, or it was locked for another key"
            mv "$to.part" "$to"
        done
        ;;
    *) sed -n '2,6s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
