#!/usr/bin/env bash
# pair.sh alone|busy|names|all ORDER BEFORE AFTER: the tests of `sync` in two folders on the same computer, ORDER is "before after" or "after before".
set -uo pipefail
way=$1 order=$2 before=$3 after=$4
export BLOOD_NO_VERDICT_CACHE=1 BLOOD_TEST_TIMEOUT_MS=300000
red=0
folder() { [ "$1" = before ] && echo "$before" || echo "$after"; }
run() {
    local which=$1 name=$2 from=$SECONDS k
    (cd "$(folder "$which")" && timeout 1200 blood --db "/tmp/db-$which" test sync --slowest 300) > "/tmp/$which-$name.log" 2>&1; k=$?
    echo "== $which, $name: exit $k after $((SECONDS - from)) s, load $(cut -d' ' -f1 /proc/loadavg), $(grep -o 'passed=[0-9]* failed=[0-9]*' "/tmp/$which-$name.log" | tail -n 1), the tests together $(awk '/^slowest tests/{f=1;next} f{s+=$1} END{printf "%d", s/1000}' "/tmp/$which-$name.log") s"
    awk '/^slowest tests/{f=1;next} f' "/tmp/$which-$name.log" | head -n 4 | cut -c1-120
    grep -E 'marked in an account that only|with every mark taken' "/tmp/$which-$name.log" | grep ' ms ' | cut -c1-190
    if [ "$k" != 0 ]; then red=1; grep -vE '^test-profile' "/tmp/$which-$name.log" | tail -n 40; fi
}
nproc; grep -m1 'model name' /proc/cpuinfo
case $way in
    alone)
        for w in $order; do run "$w" cold; done
        for n in 1 2; do for w in $order; do run "$w" "again-$n"; done; done
        # More cases than the eight can still be asked for.
        cd "$after" && blood --db /tmp/db-after test sync -k "in more cases" --seeds 7:3 --slowest 5 2>&1 | grep -vE 'profile' | tail -n 9; [ "${PIPESTATUS[0]}" = 0 ] || red=1 ;;
    busy)
        for _ in $(seq $(( $(nproc) * 2 ))); do (while :; do :; done) & done
        for n in 1 2; do (while :; do dd if=/dev/zero of="/tmp/fill$n" bs=1M count=400 conv=fsync 2>/dev/null; done) & done
        for w in $order; do run "$w" busy; done ;;
    names)
        # What a stopped run says, beside what the threads of the tests say themselves.
        cd "$after"
        printf "namespace look\n\ntest \"which cases there are\" (seed: u64) { let _ = dbg(seed) }\n" > look/zz_tests.blood
        blood test look -k "which cases" --show-output 2>&1 | grep -vE profile | head -n 30; rm look/zz_tests.blood
        for what in "" "-k server" "-k later"; do
            limit=130; [ -z "$what" ] || limit=95
            for p in sync store; do
                [ "$p" = sync ] || [ -z "$what" ] || continue
                BLOOD_JOB_SECONDS=$limit scripts/test.sh $what "$p" > "/tmp/said" 2>&1 & t=$!
                while kill -0 "$t" 2>/dev/null; do
                    sleep 4
                    for q in $(pgrep -f 'cohort.bin [0-9]'); do
                        echo "$(tr '\0' ' ' < "/proc/$q/cmdline" | grep -oE 'cohort.bin [0-9]+') $(sudo timeout 20 gdb -p "$q" -batch -ex "thread apply all bt" 2>/dev/null | grep -oE "${p}_$p\.[a-z0-9_]{40,54}\\$" | sort -u | tr '\n' ' ')"
                    done > /tmp/stacks.new; if [ -s /tmp/stacks.new ]; then cat /tmp/stacks.new >> "/tmp/stacks"; fi
                done
                echo "== $p $what"; tail -n 14 /tmp/said | cut -c1-260
                echo "-- the stacks"; sort -u /tmp/stacks | cut -c1-330 | tail -n 60; rm -f /tmp/stacks
            done
        done ;;
    all)
        cd "$(folder "$order")"
        packages=$(sed -n 's/^    packages=(\(.*\))$/\1/p' scripts/test.sh | tr ' ' '\n' | grep -vxE 'engine|drawn' | tr '\n' ' ')
        from=$SECONDS; scripts/test.sh $packages 2>&1 | while IFS= read -r l; do echo "$((SECONDS - from)) $l"; done | cut -c1-220; k=${PIPESTATUS[0]}
        echo "== $order, all of them: exit $k after $((SECONDS - from)) s"; [ "$k" = 0 ] || red=1 ;;
esac
kill $(jobs -p) 2>/dev/null
exit "$red"
