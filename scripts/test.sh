#!/usr/bin/env bash
# Checks, lints and tests all packages, several at a time. Two `blood` commands that share a folder
# stop each other, so each job has its own under build/db.
# Usage: scripts/test.sh [-k TEXT] [PACKAGE...]. BLOOD_JOBS sets how many run at once (default 4).
# BLOOD_CACHE_MB is how large the cache of one package may be when it is done (default 1500).
set -euo pipefail
cd "$(dirname "$0")/.."
filter=()
if [ "${1:-}" = -k ]; then filter=(-k "$2"); shift 2; fi
packages=("$@")
lint=(); checks=()
if [ ${#packages[@]} = 0 ]; then
    packages=(core safe compose imap smtp store actions net jmap oauth sync own vault update place keep daemon mcp terminal look editor app)
    checks=(check lint)
    lint=(core safe compose imap smtp gen store actions fake net jmap oauth sync own vault update place keep daemon mcp terminal bench live program release look editor app)
fi
# A test that hangs is stopped after this. It is much longer than any test takes, because the machine can be busy.
export BLOOD_TEST_TIMEOUT_MS=${BLOOD_TEST_TIMEOUT_MS:-300000}
mkdir -p build/db
rm -f build/db/*.log build/db/*.code

job() {
    local name=$1 start=$SECONDS code=0; shift
    timeout 1200 blood --db "build/db/$name" "$@" > "build/db/$name.log" 2>&1 || code=$?
    # With a filter, a package without a matching test exits with 2, and so does one that was refused.
    if [ "$code" = 2 ] && [ ${#filter[@]} -gt 0 ] && grep -qiE 'no (matching )?tests?|picked=0' "build/db/$name.log" && ! grep -q 'refused=[1-9]' "build/db/$name.log"; then code=0; fi
    echo "$code" > "build/db/$name.code"
    if [ "$code" = 0 ]; then echo "ok    $name ($((SECONDS - start)) s) $(grep -o 'passed=[0-9]*' "build/db/$name.log" | tail -n 1 || true)"
    else echo "FAIL  $name (exit $code)"; tail -n 60 "build/db/$name.log"; fi
}

for name in "${checks[@]}" "${packages[@]}"; do
    while [ "$(jobs -rp | wc -l)" -ge "${BLOOD_JOBS:-4}" ]; do wait -n || true; done
    case $name in
        check) job check check & ;;
        lint) job lint lint "${lint[@]}" & ;;
        *) job "$name" test "$name" "${filter[@]}" & ;;
    esac
done
wait
# The cache of a package grows with every change, and nothing takes the old parts out. A large one is made again next time.
for name in "${checks[@]}" "${packages[@]}"; do
    if [ -d "build/db/$name" ] && [ "$(du -sm "build/db/$name" | cut -f1)" -gt "${BLOOD_CACHE_MB:-1500}" ]; then rm -rf "build/db/$name"; fi
done
# A job that left no result did not run to its end.
for name in "${checks[@]}" "${packages[@]}"; do
    [ "$(cat "build/db/$name.code" 2>/dev/null || echo missing)" = 0 ] || { echo "failed: $name"; exit 1; }
done
