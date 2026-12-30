#!/usr/bin/env bash
# Our license, and those that have to be with every copy of the program for what is in it from others. Those of libsodium and of the engine that
# draws messages have files of their own: see share/sodium/LICENSE and scripts/engine-licenses.sh.
#   scripts/licenses.sh > FILE            all of them
#   scripts/licenses.sh --in FILE         whether each of them stands whole in FILE
set -euo pipefail
cd "$(dirname "$0")/.."
FILES=(LICENSE core/ENCODING-LICENSE.txt bloodpdf/FROM.md bloodpdf/LICENSE bloodpdf/THIRD-PARTY.md spell/LICENSES.md spell/SCOWL-COPYRIGHT)
for f in "${FILES[@]}"; do [ -s "$f" ] || { echo "licenses: $f is not here" >&2; exit 1; }; done
if [ "${1:-}" = --in ]; then
    python3 -I - "${2:?no file}" "${FILES[@]}" <<'END'
import sys
have = open(sys.argv[1], "rb").read()
gone = [f for f in sys.argv[2:] if open(f, "rb").read() not in have]
sys.exit(f"licenses: not in {sys.argv[1]}: {', '.join(gone)}" if gone else 0)
END
    exit
fi
for f in "${FILES[@]}"; do cat "$f"; echo; done
