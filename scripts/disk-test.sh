#!/usr/bin/env bash
# Tests how much room scripts/test.sh and scripts/mutants.sh use, with a stand-in for `blood` that only writes files.
# It takes some seconds and needs no toolchain.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
fail() { echo "FAILED: $*" >&2; exit 1; }
mkdir -p "$dir/bin" "$dir/work/scripts" "$dir/seen"
cp scripts/test.sh scripts/mutants.sh "$dir/work/scripts/"
# `large` makes 30 MB, all others 8. `wrong` fails. Each writes how much all of them have on the disk while it runs.
cat > "$dir/bin/blood" <<'EOF'
#!/usr/bin/env bash
shift; db=$1; name=${3:-$2}
if [ "${*: -1}" = --list ]; then
    for n in first second third; do echo "${LISTED:-$name}.the $n (or so) (depth 0, Direct) native"; done; echo "ok listed=3 picked=3"; exit 0
fi
# The code is looked at before the tests run. What is `odd` or `partly` so is accepted then, and turned down when the tests are built.
if [ "$2" = check ]; then
    if grep -qs slow code; then exit 124; fi
    if grep -qs crash code; then echo "the disk is full"; exit 139; fi
    if grep -qs unbuilt code; then echo "[load] rejected syntax_error: expected a brace"; exit 1; fi
    exit 0
fi
if grep -qs odd code; then echo "refused request: [load] rejected unbound_name: f"; exit 2; fi
if grep -qs silent code; then echo "no test has that text"; exit 2; fi
if grep -qs partly code; then echo "rejected unbound_name: f"; echo "ok listed=0 passed=1 failed=0 skipped=0 refused=1"; exit 1; fi
mkdir -p "$db"
mb=8; [ "$name" != large ] || mb=30
[ -s "$db/cache" ] || head -c "${mb}M" /dev/zero > "$db/cache"
echo "$name" > "$SEEN/$$.runs"
ls "$SEEN" | grep -c runs >> "$SEEN/at-once"
sleep 0.3
if grep -qs hangs code; then cohort.bin 1 6 & cohort.bin 2 & wait; fi
if grep -qs building code; then sleep 30; fi
if grep -qs between code; then cohort.bin 0 & one=$!; sleep 2.5; kill "$one"; sleep 30; fi
du -sm "$ROOM" 2>/dev/null | cut -f1 >> "$SEEN/most" || true
rm "$SEEN/$$.runs"
# In a copy the code is broken, so there the test fails, as it should. It can also be stopped for the time it took, or not notice.
if grep -qs late code; then echo "timeout cases=1: case timed out after 1 ms"; echo "passed=0 failed=1"; exit 1; fi
if [ "$name" = wrong ] || grep -qs broken code; then echo "  fail cases=1: blood failure: assert failed in $name"; echo "passed=0 failed=1"; exit 1; fi
echo "passed=1 failed=0"
EOF
printf '#!/bin/sh\nsleep 30\n' > "$dir/bin/cohort.bin"
chmod +x "$dir/bin/blood" "$dir/bin/cohort.bin"
export PATH="$dir/bin:$PATH" SEEN=$dir/seen
unset ONLY MUTANTS MUTANT_SECONDS
cd "$dir/work"
most() { sort -n "$SEEN/$1" | tail -n 1; }

# One package at a time, and none may be larger than 20 MB when it has passed.
export ROOM=$dir/work/build/db
if BLOOD_JOBS=1 BLOOD_CACHE_MB=20 BLOOD_ALL_MB=1000 scripts/test.sh large wrong small > "$dir/out"; then fail "a package that failed was not reported"; fi
grep -q '^ok    large' "$dir/out" && grep -q '^FAIL  wrong' "$dir/out" && grep -q '^ok    small' "$dir/out" || { cat "$dir/out"; fail "not all of them ran"; }
[ ! -e build/db/large ] || fail "the large cache is still there"
[ -s build/db/small/cache ] || fail "a small cache is gone"
[ -s build/db/wrong/cache ] || fail "the cache of a package that failed is gone"
# The large one went before the next began, not at the end.
[ "$(tail -n 1 "$SEEN/most")" -lt 30 ] || fail "the large cache was there while the others ran: $(tr '\n' ' ' < "$SEEN/most") MB"

# A package that failed keeps its cache, however large it is.
sed -i 's/= wrong \]/= wrong ] || [ "$name" = large ]/' "$dir/bin/blood"
BLOOD_JOBS=1 BLOOD_CACHE_MB=20 BLOOD_ALL_MB=20 scripts/test.sh large > "$dir/out" && fail "large should have failed"
[ -s build/db/large/cache ] || fail "the large cache of a package that failed is gone"
rm -rf build/db

# Many small ones together stay under the limit for all, and what runs at the same time.
rm "$SEEN/most"
BLOOD_JOBS=2 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=30 scripts/test.sh a b c d e f g h i j > "$dir/out" || { cat "$dir/out"; fail "ten small packages"; }
[ "$(most most)" -le 48 ] || fail "ten packages used $(most most) MB together"
[ "$(du -sm build/db | cut -f1)" -le 32 ] || fail "ten packages left $(du -sm build/db | cut -f1) MB"
rm -rf build/db

# What failed is over the limit for all by itself. It stays, what passed goes, and somebody is told.
BLOOD_JOBS=1 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=20 scripts/test.sh large a b > "$dir/out" && fail "large should have failed"
[ -s build/db/large/cache ] || fail "what failed was taken away to make room"
[ ! -e build/db/a ] && [ ! -e build/db/b ] || fail "what passed stayed, over the limit"
grep -q "^note: build/db has" "$dir/out" || fail "nobody is told that what failed is over the limit"
rm -rf build/db

# The one that goes over the limit is the last, and fails. Then the one that passed before it goes.
BLOOD_JOBS=1 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=12 scripts/test.sh a wrong > "$dir/out" && fail "wrong should have failed"
[ ! -e build/db/a ] && [ -s build/db/wrong/cache ] || fail "nobody looked after the last one"
rm -rf build/db

# A run that was killed while it took one away is cleaned up after, and one that is still at it is left alone.
sleep 0 & gone=$!; wait "$gone"
mkdir -p "build/db/a.$gone.away" "build/db/b.$$.away"
head -c 30M /dev/zero > "build/db/a.$gone.away/cache"; head -c 30M /dev/zero > "build/db/b.$$.away/cache"
BLOOD_JOBS=1 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=20 scripts/test.sh c > "$dir/out" || { cat "$dir/out"; fail "c"; }
[ ! -e "build/db/a.$gone.away" ] || fail "what a killed run left is still there"
[ -e "build/db/b.$$.away" ] || fail "what another run is taking away was touched"
[ -s build/db/c/cache ] || fail "a cache went to make room for one that is on its way out"
rm -rf build/db

# Of those that passed the largest goes first, and how large it was can be seen.
sed -i 's/ || \[ "$name" = large \]//' "$dir/bin/blood"
BLOOD_JOBS=1 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=40 scripts/test.sh a large b > "$dir/out" || { cat "$dir/out"; fail "a, large and b"; }
[ -s build/db/a/cache ] && [ ! -e build/db/large ] || fail "a small cache went before the large one"
[ "$(cat build/db/large.mb)" -ge 30 ] || fail "nobody can see how large the cache was"
rm -rf build/db

# Eight that pass at the same moment all want room, and choose the same ones. What is said about each is still its size.
for try in 1 2 3; do
    BLOOD_JOBS=8 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=1 scripts/test.sh a b c d e f g h > "$dir/out" || { cat "$dir/out"; fail "eight at once"; }
    for name in a b c d e f g h; do
        [ ! -e "build/db/$name" ] || fail "$name stayed, over the limit"
        [ "$(cat "build/db/$name.mb")" -ge 8 ] || fail "$name was 8 MB, and is said to have been $(cat "build/db/$name.mb")"
    done
    if ls build/db | grep -q away; then fail "something was moved and left"; fi
    if grep -q "^note:" "$dir/out"; then fail "what failed gets the blame, and nothing failed"; fi
    rm -rf build/db
done

# When the time of a job is up, somebody is told which tests ran, also when others run beside it.
echo hangs > code
if BLOOD_JOB_SECONDS=4 scripts/test.sh a b > "$dir/out"; then fail "a job that was stopped was not reported"; fi
for want in '^FAIL  a (exit 124)$' '^It was stopped after 4 s' '^Just before that these tests ran, of 3:$' '^  number 2, for [0-9:]*, case 6: a.the second (or so)$' '^  number 3, for [0-9:]*: a.the third (or so)$' '^  number 3, for [0-9:]*: b.the third (or so)$'; do
    grep -q "$want" "$dir/out" || { cat "$dir/out"; fail "expected: $want"; }
done
[ "$(grep -c '^  number' "$dir/out")" = 4 ] || { cat "$dir/out"; fail "each job has two tests"; }
# No name is better than a wrong one.
if LISTED=other BLOOD_JOB_SECONDS=4 scripts/test.sh a > "$dir/out"; then fail "a job that was stopped was not reported"; fi
grep -q '^  number 3, for [0-9:]*: $' "$dir/out" && ! grep -q 'the third' "$dir/out" || { cat "$dir/out"; fail "a test of another package was named"; }
# And with -k the numbers are not always those of the list.
if BLOOD_JOB_SECONDS=4 scripts/test.sh -k or a > "$dir/out"; then fail "a job that was stopped was not reported"; fi
grep -q '^Just before that 2 tests ran. With -k nobody can say which.$' "$dir/out" && ! grep -q 'the third' "$dir/out" || { cat "$dir/out"; fail "a test was named with -k"; }
# When it is stopped between two tests, the last one that ran is told.
echo between > code
if BLOOD_JOB_SECONDS=5 scripts/test.sh a > "$dir/out"; then fail "a job that was stopped was not reported"; fi
grep -q '^  number 1, for [0-9:]*: a.the first (or so)$' "$dir/out" || { cat "$dir/out"; fail "what ran last was forgotten"; }
echo building > code
if BLOOD_JOB_SECONDS=4 scripts/test.sh a > "$dir/out"; then fail "a job that was stopped was not reported"; fi
grep -q '^No test ran just before that' "$dir/out" || { cat "$dir/out"; fail "nobody says that no test ran"; }
rm -rf code build/db
# The time can be made shorter, and never longer.
for bad in 1201 9999 12000 99999999999999999999 0 01200 -5 1200s "1200 " x; do
    code=0; BLOOD_JOB_SECONDS=$bad scripts/test.sh a > "$dir/out" 2>&1 || code=$?
    [ "$code" = 64 ] && grep -q '^BLOOD_JOB_SECONDS is a number from 1 to 1200' "$dir/out" && [ ! -e build/db/a ] || { cat "$dir/out"; fail "a job may take '$bad' seconds"; }
done
for good in 1200 ""; do BLOOD_JOB_SECONDS=$good scripts/test.sh a > "$dir/out" 2>&1 || { cat "$dir/out"; fail "'$good' is not longer"; }; done
rm -rf build/db

# Four copies of 8 MB are expected to need 112 each. With room for two, two run at once. With room for none, one does.
mkdir -p build/db/small; head -c 8M /dev/zero > build/db/small/cache
echo good > code
for i in 1 2 3 4 5 6; do printf 'small\tcode\tgood\tbroken%s\n' "$i"; done > scripts/mutants.txt
for try in "1000 4" "240 2" "1 1"; do
    read -r limit want <<< "$try"
    rm -f "$SEEN"/*; ROOM=$dir/work/build
    BLOOD_JOBS=4 BLOOD_COPIES_MB=$limit scripts/mutants.sh > "$dir/out" || { cat "$dir/out"; fail "not every change was caught"; }
    [ "$(most at-once)" = "$want" ] || fail "with $limit MB for copies $(most at-once) ran at once, not $want"
    ls build | grep -q mutants && fail "a copy was left behind"
done
# Without a cache, a copy counts as what test.sh took away, and as the most that it lets stay when that is not known.
rm -r build/db/small
for try in "8 4" "400 1" "none 2" "0 2" "x 2"; do
    read -r was want <<< "$try"
    rm -f "$SEEN"/* build/db/small.mb; [ "$was" = none ] || echo "$was" > build/db/small.mb
    BLOOD_JOBS=4 BLOOD_CACHE_MB=200 BLOOD_COPIES_MB=1000 scripts/mutants.sh > "$dir/out" || { cat "$dir/out"; fail "not every change was caught"; }
    [ "$(most at-once)" = "$want" ] || fail "with a cache that was $was MB $(most at-once) ran at once, not $want"
done
# Only a test that failed has noticed something. One that ran out of time has not, and neither has one that passed.
printf 'small\tcode\tgood\tbroken\nsmall\tcode\tgood\tlate\nsmall\tcode\tgood\tother\n' > scripts/mutants.txt
if BLOOD_JOBS=1 scripts/mutants.sh > "$dir/out"; then fail "a change that no test noticed was not reported"; fi
for want in '^caught  code: good -> broken ' '^  fail cases=1: ' '^UNTRIED code: good -> late ' '^MISSED  code: good -> other ' '^1 of 3 caught$'; do
    [ "$(grep -c "$want" "$dir/out")" = 1 ] || { cat "$dir/out"; fail "expected once: $want"; }
done
# Broken code that does not build is not a change that no test noticed. The run fails, also when all the others are caught.
for bad in unbuilt odd partly; do
    printf 'small\tcode\tgood\tbroken\nsmall\tcode\tgood\t%s\n' "$bad" > scripts/mutants.txt
    if BLOOD_JOBS=1 scripts/mutants.sh > "$dir/out"; then fail "code that does not build was not reported: $bad"; fi
    for want in "^BROKEN  code: good -> $bad " 'rejected' '^caught  code: good -> broken ' '^1 of 2 caught$'; do
        [ "$(grep -c "$want" "$dir/out")" = 1 ] || { cat "$dir/out"; fail "expected once: $want"; }
    done
    if grep -q '^MISSED' "$dir/out"; then cat "$dir/out"; fail "code that does not build was called missed"; fi
done
# When nobody can say, it is neither of them.
for bad in crash silent; do
    printf 'small\tcode\tgood\t%s\n' "$bad" > scripts/mutants.txt
    if BLOOD_JOBS=1 scripts/mutants.sh > "$dir/out"; then fail "a run that ended without an answer was not reported: $bad"; fi
    grep -q "^UNTRIED code: good -> $bad " "$dir/out" && ! grep -qE '^(BROKEN|MISSED|caught)' "$dir/out" || { cat "$dir/out"; fail "nobody can say what $bad means"; }
done
# --check finds it without running a test, goes on after it, and leaves nothing behind.
printf 'small\tcode\tgood\tunbuilt\nsmall\tcode\tgood\tother\nsmall\tcode\tgood\tslow\nsmall\tcode\tnowhere\tx\nsmall\tgone\tgood\tx\nsmall\nlarge\tcode\tgood\tbroken' > scripts/mutants.txt
rm -f "$SEEN"/*
if scripts/mutants.sh --check > "$dir/out"; then fail "--check did not report code that does not build"; fi
for want in '^BROKEN  code: good -> unbuilt ' '^UNTRIED code: good -> slow ' '^STALE   code: ' '^STALE   gone is not there$' '^STALE    is not there$' '^2 of 7 can be built$'; do
    [ "$(grep -c "$want" "$dir/out")" = 1 ] || { cat "$dir/out"; fail "expected once: $want"; }
done
[ -z "$(ls "$SEEN")" ] || fail "--check ran a test"
if ls build | grep -q mutants; then fail "--check left its copy behind"; fi
[ "$(cat code)" = good ] || fail "--check changed the working copy"
scripts/mutants.sh --check large > "$dir/out" || { cat "$dir/out"; fail "--check of one package"; }
grep -q '^1 of 1 can be built$' "$dir/out" || { cat "$dir/out"; fail "--check looked at another package"; }
# A last line without an end counts here too, and a line break in a text is one.
printf 'one\ntwo\n' > code
printf 'small\tcode\tone⏎two\tbroken⏎two\nsmall\tcode\ttwo\tother' > scripts/mutants.txt
if BLOOD_JOBS=1 scripts/mutants.sh > "$dir/out"; then fail "the last line was passed over"; fi
grep -q '^caught  code: one⏎two' "$dir/out" && grep -q '^1 of 2 caught$' "$dir/out" || { cat "$dir/out"; fail "the last line, or a line break"; }
if scripts/mutants.sh small --check > "$dir/out" 2>&1; then fail "a word that is not known was taken for a package"; fi
grep -q '^--check is not known here' "$dir/out" || { cat "$dir/out"; fail "nobody is told that --check comes first"; }
# Code that did not build before it was broken is not the fault of the list.
echo unbuilt > code
if scripts/mutants.sh --check > "$dir/out"; then fail "--check passed code that does not build"; fi
grep -q '^Nothing was broken yet' "$dir/out" && ! grep -q 'can be built$' "$dir/out" || { cat "$dir/out"; fail "the list gets the blame for the code"; }
echo "ok: the caches stay within their limits, and what failed is kept"
