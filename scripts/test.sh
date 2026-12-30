#!/usr/bin/env bash
# Checks, lints and tests all packages, several at a time. Two `blood` commands that share a folder
# stop each other, so each job has its own under build/db.
# Usage: scripts/test.sh [-k TEXT] [PACKAGE...]. BLOOD_JOBS sets how many run at once (default 4).
# The cache of a package goes as soon as its tests have passed when it is larger than BLOOD_CACHE_MB (default 1500), or when
# all of them together are larger than BLOOD_ALL_MB (default 6000), the largest first. The cache of a package that failed is
# kept, and so is what other runs left, also when that alone is more. Then the last lines say so.
set -euo pipefail
cd "$(dirname "$0")/.."
# How long one job may take, in seconds. It can be made shorter, for scripts/disk-test.sh, and never longer.
most=${BLOOD_JOB_SECONDS:-1200}
if ! [[ $most =~ ^[1-9][0-9]{0,3}$ ]] || [ "$most" -gt 1200 ]; then echo "BLOOD_JOB_SECONDS is a number from 1 to 1200, and not '$most'" >&2; exit 64; fi
filter=()
if [ "${1:-}" = -k ]; then filter=(-k "$2"); shift 2; fi
packages=("$@")
lint=(); checks=()
if [ ${#packages[@]} = 0 ]; then
    packages=(core safe extract aside engine drawn compose imap smtp store actions net jmap oauth sync own vault share hub update place keep daemon mcp terminal look desk tray editor app)
    checks=(check lint)
    # The app divides addresses by how wide the letters of its fonts are. A second, and it needs nothing but the fonts.
    if command -v python3 >/dev/null; then python3 scripts/letter-widths.py; else echo "note: without python3 the widths of the letters are not checked"; fi
    lint=(core safe extract aside drawn compose imap smtp gen store actions fake net jmap oauth sync own vault share hub update place keep daemon mcp terminal bench live program release look desk tray editor app phone)
fi
# A test that hangs is stopped after this. It is much longer than any test takes, because the machine can be busy.
export BLOOD_TEST_TIMEOUT_MS=${BLOOD_TEST_TIMEOUT_MS:-300000}
mkdir -p build/db
rm -f build/db/*.log build/db/*.code
# What a run was taking away when it was killed. The name says which process it was.
for old in build/db/*.away; do
    pid=${old%.away}; pid=${pid##*.}
    [ -d "$old" ] && ! kill -0 "$pid" 2>/dev/null && rm -rf "$old"
done

# What others write or remove meanwhile can be gone when `du` gets there, which is no error here.
size() { local m; m=$(du -smH "$1" 2>/dev/null | tail -n 1 | cut -f1) || true; echo "${m:-0}"; }
# How much all of them are together, without those that are on their way out.
total() {
    local all one
    all=$(size build/db)
    for one in build/db/*.away; do [ ! -d "$one" ] || all=$((all - $(size "$one"))); done
    echo "$((all > 0 ? all : 0))"
}

# Takes a cache away, and leaves how large it was for scripts/mutants.sh, which then has to make it again. Two jobs can choose
# the same one. Only one of them can move it, and that one measures it.
drop() {
    local away=build/db/$1.$BASHPID.away
    if ! mv "build/db/$1" "$away" 2>/dev/null; then
        [ ! -d "build/db/$1" ] || echo "note: the cache of $1 could not be taken away"
        return 0
    fi
    size "$away" > "build/db/$1.mb"
    rm -rf "$away" || echo "note: the cache of $1 could not be taken away"
}

# The largest cache of those that have passed in this run. One that has a job now has no code yet.
largest() {
    local name
    for name in "${checks[@]}" "${packages[@]}"; do
        if [ -d "build/db/$name" ] && [ "$(cat "build/db/$name.code" 2>/dev/null)" = 0 ]; then echo "$(size "build/db/$name") $name"; fi
    done | sort -n | tail -n 1 | cut -d " " -f 2
}

# A cache grows with every change, and nothing takes the old parts out. A large one is made again next time.
trim() {
    if [ "$(size "build/db/$1")" -gt "${BLOOD_CACHE_MB:-1500}" ]; then drop "$1"; fi
    trim_all
}
trim_all() {
    local name
    while [ "$(total)" -gt "${BLOOD_ALL_MB:-6000}" ]; do
        name=$(largest)
        [ -n "$name" ] || break
        drop "$name"
        [ ! -d "build/db/$name" ] || break
    done
}

# The tests that run below a process: the number of each, for how long, and its case. `blood` gives a test its number in the list of all of them.
running() {
    ps -eo pid=,ppid=,etime=,args= | awk -v top="$1" '
        { up[$1] = $2; if (match($0, /cohort\.bin [0-9]+( [0-9]+)?$/)) { n = split(substr($0, RSTART), x, " "); test[$1] = x[2] " " $3 " " (n > 2 ? x[3] : "") } }
        END { for (p in test) { q = p; while (q in up && q != top) q = up[q]; if (q == top) print test[p] } }' | sort -n
}

# Writes down what runs when the time of a job is almost up. When it is stopped, nobody can say it any more.
watch() {
    local name=$1 pid=$2 start=$SECONDS pause=5
    if [ "$most" -lt 60 ]; then pause=1; fi
    while kill -0 "$pid"; do
        if [ $((SECONDS - start)) -ge $((most - 3 * pause)) ]; then
            running "$pid" > "build/db/$name.near"
            # Between two tests, or when it was just stopped, there is none. Then the last ones that ran say more.
            if [ -s "build/db/$name.near" ]; then mv "build/db/$name.near" "build/db/$name.now"; fi
        fi
        sleep "$pause"
    done
}

# Says which tests ran when a job was stopped.
stopped() {
    local name=$1 names count n since part
    echo "It was stopped after $most s."
    if [ ! -s "build/db/$name.now" ]; then echo "No test ran just before that. It was being built, or nobody could see it."; return 0; fi
    # Then the numbers count what was chosen in one run, and all of them in another.
    if [ ${#filter[@]} -gt 0 ]; then echo "Just before that $(grep -c . "build/db/$name.now") tests ran. With -k nobody can say which."; return 0; fi
    names=$(timeout 120 blood --db "build/db/$name" test "$name" --list 2>/dev/null | sed -n 's/ (depth [0-9].*//p') || true
    count=$(grep -c . <<< "$names" || true)
    # With tests of other packages in the list the numbers can mean something else.
    if grep -qv "^$name\." <<< "$names"; then names=; fi
    echo "Just before that these tests ran, of $count:"
    while read -r n since part; do
        echo "  number $((n + 1)), for $since${part:+, case $part}: $(sed -n "$((n + 1))p" <<< "$names")"
    done < "build/db/$name.now"
}

job() {
    local name=$1 start=$SECONDS code=0 pid watcher; shift
    rm -f "build/db/$name.now" "build/db/$name.near"
    timeout "$most" blood --db "build/db/$name" "$@" > "build/db/$name.log" 2>&1 & pid=$!
    watch "$name" "$pid" > /dev/null 2>&1 & watcher=$!
    wait "$pid" || code=$?
    # With a filter, a package without a matching test exits with 2, and so does one that was refused.
    if [ "$code" = 2 ] && [ ${#filter[@]} -gt 0 ] && grep -qiE 'no (matching )?tests?|picked=0' "build/db/$name.log" && ! grep -q 'refused=[1-9]' "build/db/$name.log"; then code=0; fi
    echo "$code" > "build/db/$name.code"
    if [ "$code" = 0 ]; then trim "$name"; echo "ok    $name ($((SECONDS - start)) s) $(grep -o 'passed=[0-9]*' "build/db/$name.log" | tail -n 1 || true)"
    else
        echo "FAIL  $name (exit $code)"
        # Only a warning stops the linter, and advice can fill the last lines.
        if [ "$name" = lint ]; then grep -v ' advice lint' build/db/lint.log | head -n 60 || true
        else tail -n 60 "build/db/$name.log"; fi
        if [ "$code" = 124 ] && [ "$1" = test ]; then wait "$watcher" || true; stopped "$name"; fi
    fi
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
# What ran beside the last one can have passed after it looked.
trim_all
left=$(total)
if [ "$left" -gt "${BLOOD_ALL_MB:-6000}" ]; then echo "note: build/db has $left MB, in what failed or what other runs left. Remove it when you have looked at it"; fi
# A job that left no result did not run to its end.
for name in "${checks[@]}" "${packages[@]}"; do
    [ "$(cat "build/db/$name.code" 2>/dev/null || echo missing)" = 0 ] || { echo "failed: $name"; exit 1; }
done
