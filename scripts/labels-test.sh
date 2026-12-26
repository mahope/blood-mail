#!/usr/bin/env bash
# Tests that dev/server/server.sh labels what it makes, with a stand-in for `docker` that starts nothing.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
fail() { echo "FAILED: $*" >&2; cat "$dir/log" >&2; exit 1; }
mkdir -p "$dir/bin" "$dir/work/dev/server"
cp dev/server/server.sh "$dir/work/dev/server/"
# `run` fails, so the script stops there.
cat > "$dir/bin/docker" <<'EOF'
#!/usr/bin/env bash
(IFS='|'; echo "$*") >> "$LOG"
case "$1 ${2:-}" in run* | "volume inspect") exit 1 ;; esac
EOF
chmod +x "$dir/bin/docker"
export PATH="$dir/bin:$PATH" LOG=$dir/log

if KOE_JOB_ID=20261225-120000-try "$dir/work/dev/server/server.sh" start > /dev/null 2>&1; then fail "it went on without a server"; fi
grep -q '^run|.*|--label|dk.mahope.engangs=true|' "$LOG" || fail "the container has no label"
grep -q '^volume|create|--label|dk.mahope.genskab=dev/server/server.sh start|--label|dk.mahope.job=20261225-120000-try|blood-mail-test-' "$LOG" || fail "the volume has no labels"
: > "$LOG"
if env -u KOE_JOB_ID "$dir/work/dev/server/server.sh" start > /dev/null 2>&1; then fail "it went on without a server"; fi
grep -q '^volume|create|--label|dk.mahope.genskab=' "$LOG" || fail "the volume has no label outside the queue"
if grep -q 'dk.mahope.job' "$LOG"; then fail "there is a job outside the queue"; fi
echo "ok    labels"
