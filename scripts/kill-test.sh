#!/usr/bin/env bash
# Kills a program that is writing to the store, with SIGKILL, at random moments, and checks after
# each kill that the file is sound and that every change the program said was saved is there.
# Usage: scripts/kill-test.sh [KILLS]. The default is 160 kills, in 8 stores, 4 at a time.
# This tests a program that dies. It does not test a power cut, which can also lose what the
# operating system had not written yet.
set -euo pipefail
cd "$(dirname "$0")/.."
rounds=$(( (${1:-160} + 7) / 8 ))
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
blood build bench --release -o "$dir/bench"

cat > "$dir/one.sh" <<'S'
set -uo pipefail
dir=$1 n=$2 rounds=$3
RANDOM=$n
db="$dir/$n.db"
for ((i = 0; i < rounds; i++)); do
    wait_ms=$((RANDOM % 600 + 5))
    "$dir/bench" write "$db" > "$dir/$n.said" 2> "$dir/$n.err" &
    writer=$!
    sleep "$(printf '0.%03d' "$wait_ms")"
    kill -KILL "$writer"
    # Waiting makes sure that the writer, and its lock on the file, is gone.
    { wait "$writer"; } 2> /dev/null
    code=$?
    if [ "$code" != 137 ]; then
        echo "store $n, round $i: the writer stopped by itself ($code)"; cat "$dir/$n.err"; exit 1
    fi
    if ! "$dir/bench" verify "$db" "$dir/$n.said" > "$dir/$n.out" 2>&1; then
        echo "store $n, round $i, killed after $wait_ms ms:"; cat "$dir/$n.out"; exit 1
    fi
    sed 's/.*messages, \([0-9]*\) confirmed.*/\1/' "$dir/$n.out" >> "$dir/$n.confirmed"
done
S
seq 8 | xargs -P 4 -I{} bash "$dir/one.sh" "$dir" {} "$rounds"
cat "$dir"/*.confirmed | awk '{ n++; s += $1; if ($1 == 0) z++ } END { printf "%d kills, %d confirmed changes checked, none lost (%d kills before the first change)\n", n, s, z }'
