#!/usr/bin/env bash
# The licenses that have to be with every copy of the program for the engine that draws messages: its own, and those of what it has from others.
set -euo pipefail
cd "$(dirname "$0")/.."
for f in engine/LICENSE engine/THIRD-PARTY-NOTICES.md engine/avif/LICENSE-DAV1D engine/licenses/*.txt; do
    [ -s "$f" ] || { echo "engine-licenses: $f is not here" >&2; exit 1; }
    printf '%s\n\n' "==== $(basename "$f") ===="
    cat "$f"
    printf '\n'
done
