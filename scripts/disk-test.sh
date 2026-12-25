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
mkdir -p "$db"
mb=8; [ "$name" != large ] || mb=30
[ -s "$db/cache" ] || head -c "${mb}M" /dev/zero > "$db/cache"
echo "$name" > "$SEEN/$$.runs"
ls "$SEEN" | grep -c runs >> "$SEEN/at-once"
sleep 0.3
du -sm "$ROOM" 2>/dev/null | cut -f1 >> "$SEEN/most" || true
rm "$SEEN/$$.runs"
# In a copy the code is broken, so there the test fails, as it should.
if [ "$name" = wrong ] || grep -qs broken code; then echo "passed=0 failed=1"; exit 1; fi
echo "passed=1 failed=0"
EOF
chmod +x "$dir/bin/blood"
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

# Of those that passed the largest goes first, and how large it was can be seen.
sed -i 's/ || \[ "$name" = large \]//' "$dir/bin/blood"
BLOOD_JOBS=1 BLOOD_CACHE_MB=1000 BLOOD_ALL_MB=40 scripts/test.sh a large b > "$dir/out" || { cat "$dir/out"; fail "a, large and b"; }
[ -s build/db/a/cache ] && [ ! -e build/db/large ] || fail "a small cache went before the large one"
[ "$(cat build/db/large.mb)" -ge 30 ] || fail "nobody can see how large the cache was"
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
for try in "8 4" "400 1" "none 2"; do
    read -r was want <<< "$try"
    rm -f "$SEEN"/* build/db/small.mb; [ "$was" = none ] || echo "$was" > build/db/small.mb
    BLOOD_JOBS=4 BLOOD_CACHE_MB=200 BLOOD_COPIES_MB=1000 scripts/mutants.sh > "$dir/out" || { cat "$dir/out"; fail "not every change was caught"; }
    [ "$(most at-once)" = "$want" ] || fail "with a cache that was $was MB $(most at-once) ran at once, not $want"
done
echo "ok: the caches stay within their limits, and what failed is kept"
