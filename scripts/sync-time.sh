#!/usr/bin/env bash
# sync-time.sh alone|busy|limits FOLDER: how long the tests of `sync` take in FOLDER, which of them take the longest, and what runs when it takes too long.
set -uo pipefail
way=$1; cd "$2" || exit 1
out=${OUT:-/tmp/out}; mkdir -p "$out"
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_PROFILE=1 BLOOD_TEST_TIMEOUT_MS=300000

# All processes below one.
below() { local k; for k in $(pgrep -P "$1"); do echo "$k"; below "$k"; done; }
# Says what runs below a process, and where the threads of the tests are.
look() {
    local p
    echo "-- after $2 s, load $(cut -d' ' -f1-3 /proc/loadavg)"
    for p in $(below "$1"); do
        ps -o pid=,etimes=,times=,stat=,args= -p "$p" | cut -c1-260
        case "$(readlink "/proc/$p/exe" 2>/dev/null)" in *clang*|*lld*|*/blood|*/bash|*/timeout|"") ;; *)
            [ "$3" = names ] || sudo timeout 60 gdb -p "$p" -batch -ex "thread apply all bt 40" 2>&1 | grep -E '^(Thread|#)' | cut -c1-230 | head -120 ;;
        esac
    done
}
# Waits beside a run: which test it is every half minute, and all threads after five minutes and each two after that.
guard() {
    local from=$SECONDS t next=300
    while kill -0 "$1" 2>/dev/null; do
        sleep 5; t=$((SECONDS - from))
        if [ "$t" -ge "$next" ]; then look "$1" "$t" stacks; next=$((next + 120))
        elif [ $((t % 30)) -lt 5 ]; then look "$1" "$t" names; fi
    done
}
run() {
    local name=$1 from=$SECONDS pid g k; shift
    timeout 1200 "$@" > "$out/$name.log" 2>&1 & pid=$!
    guard "$pid" > "$out/$name.guard" 2>&1 & g=$!
    wait "$pid"; k=$?
    kill "$g" 2>/dev/null
    echo "== $name: exit $k after $((SECONDS - from)) s, load $(cut -d' ' -f1 /proc/loadavg)"
    grep -vE '^\s*$' "$out/$name.log" | cut -c1-260 | tail -n 75
    if [ "$k" != 0 ]; then red=1; echo "-- what the guard saw last"; tail -n 260 "$out/$name.guard"; fi
}
busy() {
    local hogs=$(( $(nproc) * 2 )) n
    for _ in $(seq "$hogs"); do (while :; do :; done) & done
    for n in 1 2; do (while :; do dd if=/dev/zero of="/tmp/fill$n" bs=1M count=400 conv=fsync 2>/dev/null; done) & done
}
red=0
nproc; git log --oneline -1
case $way in
    alone)
        echo "-- the build, and one short test"; run build blood test sync -k "nothing that has this name" ; red=0
        run cold blood test sync --slowest 300
        run warm blood test sync --slowest 300
        run warm-2 blood test sync --slowest 40
        # So that one can see that the guard finds the names.
        blood test sync > /dev/null 2>&1 & p=$!; sleep 25; look "$p" 25 stacks | head -n 150; wait "$p" ;;
    busy)
        busy
        n=0; until [ "$SECONDS" -gt "${LONGEST:-840}" ]; do n=$((n + 1)); run "round-$n" blood test sync --slowest 25; done ;;
    limits)
        cat stuck.txt > sync/stuck_tests.blood
        export BLOOD_TEST_TIMEOUT_MS=6000
        for t in "it sleeps for ever" "it turns for ever" "it waits for another for ever" "each case takes a while"; do run "limit-${t// /-}" timeout 90 blood test sync -k "$t" --slowest 5; done
        red=0 ;;
esac
# Before the others are stopped: a run that failed or was stopped is a red job.
kill $(jobs -p) 2>/dev/null
exit "$red"
