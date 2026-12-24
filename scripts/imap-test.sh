#!/usr/bin/env bash
# Tries `imap`, `smtp` and `compose` against a real mail server in a container (dev/server/server.sh). Not in CI.
# Usage: scripts/imap-test.sh. BIN is a folder with `live` in it, when that is built already.
# One account sends a message to the other, who reads it, compares every byte and answers. Then messages are added,
# marked, copied, moved and removed, and the folder is opened again to hear what has changed.
# It has a server of its own, on this computer only, which is thrown away. Only its certificate is trusted.
set -euo pipefail
cd "$(dirname "$0")/.."
export BLOOD_MAIL_SERVER=imap-$$ BLOOD_MAIL_PORTS=1
dir=$(mktemp -d)
trap 'dev/server/server.sh stop; rm -rf "$dir"' EXIT

if [ -z "${BIN:-}" ]; then
    BIN=$dir
    mkdir -p build/db
    timeout 600 blood --db build/db/live build live --dev -o "$BIN/live" > "$dir/log" 2>&1 || { cat "$dir/log"; exit 1; }
fi
eval "$(dev/server/server.sh start | grep '^MAIL_TEST_')"
timeout 120 "$BIN/live" mail "$MAIL_TEST_PASSWORDS" "$MAIL_TEST_CERTIFICATE" "$MAIL_TEST_IMAPS" "$MAIL_TEST_SMTPS" "$MAIL_TEST_SMTP"
echo "imap: ok"
