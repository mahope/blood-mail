#!/usr/bin/env bash
# Puts new versions of a small program in place, tries them and takes them away again, with real processes. Then it kills
# that work with SIGKILL at random moments, and checks each time that a program that works is there, with its own store.
# Run it after changing place/.
# Usage: scripts/update-test.sh [KILLS]. The default is 160, in 8 folders, 4 at a time. About half a minute.
# A power cut is not tested here but in place/place_tests.blood, where the disk is a simulated one.
set -euo pipefail
cd "$(dirname "$0")/.."
rounds=$(( (${1:-160} + 7) / 8 ))
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
blood build standin --release -o "$dir/standin"

# new FOLDER: an installed version 0.1.0 that is good, with a store of format 10.
new() { mkdir -p "$1"; cp "$dir/standin" "$1/standin"; printf 0.1.0 > "$1/version"; printf good > "$1/kind"; printf 10 > "$1/store"; printf 10 > "$1/mail.db"; }
is() { # is WHAT GOT EXPECTED
    if [ "$2" != "$3" ]; then echo "update-test: $1: got \"$2\", and not \"$3\""; exit 1; fi
}
run() { "$1/standin" "$1/mail.db" 2>&1 || true; }
put() { "$1/standin" put "$1/mail.db" "$2" "$3" "$4"; }

a=$dir/a; new "$a"
is 'the installed one' "$(run "$a")" '0.1.0 has 10'
put "$a" 0.1.1 good 10 > /dev/null; is 'a new one' "$(run "$a")" '0.1.1 has 10'; is 'after that' "$(run "$a")" '0.1.1 has 10'
for kind in crash late hang copies; do
    put "$a" 0.1.2 $kind 11 > /dev/null
    is "one that does this: $kind" "$(run "$a")" '0.1.1 has 10'
    is "the store after $kind" "$(cat "$a/mail.db")" 10
    is "the copy after $kind" "$(ls "$a"/*.before 2> /dev/null || true)" ''
    # The first and the last of these have not changed the store.
    case $kind in late|hang) note='note back 0.1.2 had changed your mail, and that file is kept for seven days as mail.db.replaced-N. 0.1.2';; *) note='note back 0.1.2';; esac
    is "the note after $kind" "$(grep note "$a/versions/state" | sed 's/replaced-[0-9]*/replaced-N/')" "$note"
    is "again after $kind" "$(put "$a" 0.1.2 good 11 || true)" 'not put: 0.1.2 did not work here'
    sed -i '/^bad /d' "$a/versions/state"
done
put "$a" 0.1.2 hang 11 > /dev/null
for n in 1 2; do
    # As Ctrl+C does it: everything in the group hears of it.
    timeout -s INT 0.7 "$a/standin" "$a/mail.db" > /dev/null 2>&1 || true
    is "Ctrl+C, $n" "$(grep -E 'trial|stopped' "$a/versions/state" | tr '\n' ' ')" "trial $n mail stopped $n "
done
is 'after Ctrl+C twice' "$(run "$a")" '0.1.1 has 10'
is 'it is not called bad' "$(grep -E 'bad|note' "$a/versions/state" | sed 's/replaced-[0-9]*/replaced-N/')" 'note stopped 0.1.2 had changed your mail, and that file is kept for seven days as mail.db.replaced-N. 0.1.2'
is 'every store that made way is there' "$(cat "$a"/mail.db.replaced-? | tr '\n' ' ')" '111111'
for kind in early busy; do
    put "$a" 0.1.2 $kind 11 > /dev/null
    for _ in 1 2 3 4; do run "$a" > /dev/null; done
    is "one that ends before it has tried: $kind" "$(grep trial "$a/versions/state")" 'trial 0 mail'
    sed -i '/^trial /d; s/^now .*/now 0.1.1/; s/^before .*/before 10 /' "$a/versions/state"
done
put "$a" 0.1.3 again 11 > /dev/null; is 'one that starts itself again' "$(run "$a")" '0.1.3 has 11'
is 'no copy is left that could be put back by itself' "$(ls "$a"/*.before 2> /dev/null || true)" ''; is 'and it is kept' "$(cat "$a/mail.db.kept")" 10
is 'the owner goes back to it' "$("$a/standin" back "$a/mail.db")" 'back to 0.1.1'; is 'and the store is as it was' "$(run "$a")" '0.1.1 has 10'
is 'only once' "$("$a/standin" back "$a/mail.db" || true)" 'not back: there is no copy to go back to'
put "$a" 0.1.3 again 11 > /dev/null; is 'the same version can be taken again' "$(run "$a")" '0.1.3 has 11'
cp "$a/versions/0.1.3/standin" "$dir/whole"
printf x >> "$a/versions/0.1.3/standin"
is 'one that was changed on the disk is not started' "$(run "$a")" 'the store is too new'
is 'and is still chosen, because no other can use the store' "$(grep -E '^(now|bad)' "$a/versions/state")" 'now 0.1.3'
cp "$dir/whole" "$a/versions/0.1.3/standin"; is 'it is used again when it is whole' "$(run "$a")" '0.1.3 has 11'
# Root can read everything, so there it would not be tried.
[ "$(id -u)" != 0 ] || { echo 'update-test: do not run this as root'; exit 1; }
chmod 000 "$a/versions/0.1.3/standin"; is 'one that cannot be read now' "$(run "$a")" 'the store is too new'
chmod 700 "$a/versions/0.1.3/standin"; is 'and can the next time' "$(run "$a")" '0.1.3 has 11'
b=$dir/b; new "$b"
put "$b" 0.1.1 good 10 > /dev/null; run "$b" > /dev/null; put "$b" 0.1.2 good 10 > /dev/null; run "$b" > /dev/null
chmod 000 "$b/versions/0.1.2/standin"; is 'the one before is used this once' "$(run "$b")" '0.1.1 has 10'
chmod 700 "$b/versions/0.1.2/standin"; is 'and then the new one' "$(run "$b")" '0.1.2 has 10'
printf x >> "$b/versions/0.1.2/standin"
is 'the one before is used instead' "$(run "$b")" '0.1.1 has 10'
is 'damage makes no version bad' "$(grep -E 'bad|note' "$b/versions/state")" 'note damaged 0.1.2'
is 'so it can be put there again' "$(put "$b" 0.1.2 good 10)" 'put 0.1.2'; is 'and is used' "$(run "$b")" '0.1.2 has 10'
put "$b" 0.1.3 good 10 > /dev/null
for n in 1 2; do chmod 000 "$b/versions/0.1.3/standin"; is "one on trial that cannot be read, $n" "$(run "$b") $(grep unable "$b/versions/state")" "0.1.2 has 10 unable $n"; done
is 'after that twice' "$(run "$b")" '0.1.2 has 10'
is 'it is not called bad either' "$(grep -E 'bad|note' "$b/versions/state")" 'note unable 0.1.3'
is 'it can be put there again' "$(put "$b" 0.1.3 good 10)" 'put 0.1.3'; is 'and works then' "$(run "$b")" '0.1.3 has 10'
c=$dir/c; new "$c"
{ put "$c" 0.1.1 good 10 & put "$c" 0.1.1 good 10 & wait; } > /dev/null 2>&1 || true
is 'two at once' "$(run "$c")" '0.1.1 has 10'
chmod 755 "$c/versions"; is 'a folder that others can open is not used' "$(run "$c")" '0.1.0 has 10'
start=$(date +%s%N); for _ in $(seq 20); do run "$b" > /dev/null; done; echo "one start through the installed program: $(( ($(date +%s%N) - start) / 20000000 )) ms, with a program of $(( $(stat -c %s "$dir/standin") / 1024 )) kB"
start=$(date +%s%N); for _ in $(seq 20); do MAIL_STARTED=0.1.0 run "$b" > /dev/null; done; echo "the same without: $(( ($(date +%s%N) - start) / 20000000 )) ms"

cat > "$dir/one.sh" <<'S'
set -uo pipefail
dir=$1 n=$2 rounds=$3 f=$1/k$2
RANDOM=$n
kinds=(good good good crash late)
store=10
hits=0
# How long both parts of the work take here and now, so that the kills come in all of it, also on a machine that is busy.
begin=$(date +%s%N); "$f/standin" put "$f/mail.db" 0.1.1 good 10 > /dev/null
middle=$(date +%s%N); "$f/standin" "$f/mail.db" > /dev/null
putting=$(( (middle - begin) / 1000000 + 10 )) trying=$(( ($(date +%s%N) - middle) / 1000000 + 5 ))
# Only a kill that came while there was something to kill counts.
for ((i = 2; hits < rounds && i <= rounds * 6; i++)); do
    [ $((RANDOM % 2)) = 0 ] && store=$((store + 1))
    kind=${kinds[RANDOM % 5]}
    # It fetches, unpacks, chooses and tries, and is killed somewhere on the way, with what it started.
    setsid bash -c '"$1/standin" put "$1/mail.db" "$2" "$3" "$4" && "$1/standin" "$1/mail.db"' _ "$f" "0.1.$i" "$kind" "$store" > "$f.out" 2>&1 &
    it=$!
    # Every other one is killed after the version was put in place, while it is tried.
    if [ $((i % 2)) = 0 ]; then
        for _ in $(seq 2000); do [ ! -s "$f.out" ] || break; sleep 0.002; done
        ms=$((RANDOM % trying))
    else ms=$((RANDOM % putting + 1)); fi
    sleep "$((ms / 1000)).$(printf %03d $((ms % 1000)))"
    kill -KILL -- "-$it" 2> /dev/null && killed=1 || killed=0
    hits=$((hits + killed))
    { wait "$it"; } 2> /dev/null
    said=$("$f/standin" "$f/mail.db" 2>&1)
    has=$(cat "$f/mail.db")
    if ! [[ "$said" =~ ^0\.1\.[0-9]+\ has\ "$has"$ ]]; then echo "folder $n, round $i ($kind, format $store): \"$said\" with $has in the store"; cat "$f/versions/state"; cat "$f.out"; exit 1; fi
    # What a version wrote and proved is never taken back.
    store=$has
    echo "$killed $(grep -c . "$f.out") ${said%% *}" >> "$f.done"
done
S
for n in $(seq 8); do new "$dir/k$n"; done
seq 8 | xargs -P 4 -I{} bash "$dir/one.sh" "$dir" {} "$rounds"
cat "$dir"/*.done | awk -v least="$((rounds * 8))" '$1 { k++; if ($2) later++ } END { printf "%d kills, %d before the version was put in place and %d after it, and a version that works was there each time\n", k, k - later, later; if (!later) print "update-test: no kill came during a trial, so that was not tried"; exit k < least || !later }'
