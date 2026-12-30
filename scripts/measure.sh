#!/usr/bin/env bash
# Measures the store with generated mail: adding, size on disk, opening, lists and search. Then a key in a long draft.
# Usage: scripts/measure.sh [MESSAGES]. The default, 30000, takes about
# a minute. The numbers in the README are from 100000. Nothing else should be running.
set -euo pipefail
cd "$(dirname "$0")/.."
count=${1:-30000}
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
blood build bench --release -o "$dir/bench"
echo "$(date -u +%F), $(uname -sm), $(nproc) cores, $(grep -m1 'model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2- || true)"
"$dir/bench" fill "$dir/mail.db" "$count"
echo "size: $(du -cm "$dir"/mail.db* | tail -1 | cut -f1) MB"
"$dir/bench" measure "$dir/mail.db"
"$dir/bench" deep "$dir/mail.db"
echo "size of the second index: $(du -cm "$dir"/mail.db.search* | tail -1 | cut -f1) MB"
"$dir/bench" files "$dir/files.db" "$count"
"$dir/bench" heavy "$dir/heavy.db"
"$dir/bench" bare "$dir/bare.db"
"$dir/bench" keys
