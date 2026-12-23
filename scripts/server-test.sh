#!/usr/bin/env bash
# Tries the program against a real mail server in a container (dev/server/server.sh). Not in CI.
# Usage: scripts/server-test.sh [sync] [port] [push] [five] [kill]. Without arguments it does all five.
#   sync  10,000 messages: speed, memory, and that both sides have the same, byte for byte. Then the
#         same questions through the daemon and without it.
#   port  a daemon that answers on a port, as on Windows: it syncs, and the command line gives the same
#         answers through it as without it
#   push  a message archived on one side is seen on the other within 2 seconds, 20 times each way
#   five  memory with five accounts at the same time, all of them with the same mail on the server
#   kill  the daemon is killed with SIGKILL 120 times, while it fetches and while both sides make
#         changes. Afterwards both sides are the same, and nothing that was confirmed is gone.
# MESSAGES, ROUNDS, KILLS and SEED change the numbers. It has a server of its own, which is thrown away.
set -euo pipefail
cd "$(dirname "$0")/.."
todo=("$@"); [ $# -gt 0 ] || todo=(sync port push five kill)
export BLOOD_MAIL_SERVER=test-$$
dir=$(mktemp -d)
daemon=
stop_daemon() { if [ -n "$daemon" ]; then kill "-${1:-TERM}" "$daemon" 2> /dev/null || true; wait "$daemon" 2> /dev/null || true; daemon=; fi; }
trap 'stop_daemon KILL; dev/server/server.sh stop; rm -rf "$dir"' EXIT
fail() { echo "FAILED: $*" >&2; exit 1; }

mkdir -p build/db
if [ -z "${BIN:-}" ]; then
    BIN=$dir/bin; mkdir "$BIN"
    blood --db build/db/live build live --release -o "$BIN/live" > "$dir/live.log" 2>&1 || { cat "$dir/live.log"; exit 1; } &
    blood --db build/db/cli build cli --release -o "$BIN/mail" > "$dir/cli.log" 2>&1 || { cat "$dir/cli.log"; exit 1; } &
    wait
    [ -x "$BIN/live" ] && [ -x "$BIN/mail" ] || fail "it does not build"
fi
live=$BIN/live mail=$BIN/mail
echo "$(date -u +%F), $(uname -sm), $(nproc) cores,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-)"
eval "$(dev/server/server.sh start | grep '^MAIL_TEST_')"
export XDG_STATE_HOME=$dir/state XDG_CONFIG_HOME=$dir/config
db=$dir/state/mail/mail.db
mkdir -p "$dir/state/mail"; chmod 700 "$dir/state/mail"
password() { sed -n "s/^$1=//p" "$MAIL_TEST_PASSWORDS"; }
fill() { # USER COUNT, four at a time
    local n=$2 i pids=()
    # The first one makes the folders.
    "$live" fill "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" "$1" 0 0
    for i in 0 1 2 3; do "$live" fill "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" "$1" $((n * i / 4)) $((n * (i + 1) / 4)) & pids+=($!); done
    for i in "${pids[@]}"; do wait "$i" || fail "the server was not filled"; done
}
start_daemon() { # STORE [--loopback]
    : > "$dir/said"
    "$mail" --store "$1" daemon ${2:-} > "$dir/said" 2>&1 & daemon=$!
    for _ in $(seq 1000); do
        if grep -q ready "$dir/said"; then return; fi
        kill -0 "$daemon" 2> /dev/null || { cat "$dir/said"; fail "the daemon ended by itself"; }
        sleep 0.01
    done
    fail "the daemon does not start"
}
same_answers() {
    local q n=0
    ids=$("$mail" --store "$1" list --json --limit 5 | grep -o '"message":[0-9]*' | cut -d: -f2)
    for q in accounts folders status "list --limit 200" "search faktura" "search is:unread --limit 100" $(for i in $ids; do echo "read_$i markdown_$i"; done); do
        n=$((n + 1))
        # shellcheck disable=SC2086
        "$mail" --store "$1" ${q//_/ } --json > "$dir/answers-$2/$n" 2>&1 || true
        # shellcheck disable=SC2086
        "$mail" --store "$1" ${q//_/ } > "$dir/answers-$2/$n.text" 2>&1 || true
    done
}

# Asks the daemon that runs, stops it, and asks again without it.
same_through() { # STORE NAME
    mkdir "$dir/answers-$2" "$dir/answers-$2-direct"
    same_answers "$1" "$2"
    stop_daemon
    same_answers "$1" "$2-direct"
    diff -r "$dir/answers-$2" "$dir/answers-$2-direct" > /dev/null || { diff -r "$dir/answers-$2" "$dir/answers-$2-direct" | head -5; fail "the daemon answers something else"; }
    grep -q '"thread"' "$dir/answers-$2-direct/4" || fail "the questions had no answers"
    echo "$(find "$dir/answers-$2" -type f | wc -l) answers are the same through the $2 and without the daemon"
}

do_sync() {
    fill alice "${MESSAGES:-10000}"
    start_daemon "$db"
    local start; start=$("$live" now)
    password alice | "$mail" --store "$db" account add work "$MAIL_TEST_URL" alice@example.test > /dev/null
    timeout 300 "$live" first "$db" "$start" 50
    echo "the daemon used $(($(awk '/VmHWM/ { print $2 }' "/proc/$daemon/status") / 1024)) MB at most, and $(($(awk '/VmRSS/ { print $2 }' "/proc/$daemon/status") / 1024)) MB now"
    same_through "$db" socket
    timeout 300 "$live" compare "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db"
}

do_port() {
    local new=
    if [ ! -e "$db" ]; then new=1; fill alice 500; fi
    start_daemon "$db" --loopback
    [ -f "$db.run/port" ] && [ ! -e "$db.run/socket" ] || fail "the daemon does not answer on a port"
    if [ -n "$new" ]; then password alice | "$mail" --store "$db" account add work "$MAIL_TEST_URL" alice@example.test > /dev/null; fi
    timeout 60 "$mail" --store "$db" sync > "$dir/port" || { cat "$dir/port"; fail "the daemon does not sync"; }
    same_through "$db" port
    [ ! -e "$db.run/port" ] || fail "the port is still written down"
    timeout 300 "$live" compare "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db"
}

do_push() {
    if [ ! -e "$db" ]; then
        password alice | "$mail" --store "$db" account add work "$MAIL_TEST_URL" alice@example.test > /dev/null
    fi
    start_daemon "$db"
    timeout 60 "$mail" --store "$db" sync > /dev/null
    timeout 120 "$live" push "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db" "${ROUNDS:-20}"
    stop_daemon
}

do_five() {
    local db=$dir/five.db i n=${MESSAGES:-10000}
    fill bob "$n"
    start_daemon "$db"
    for i in 1 2 3 4 5; do password bob | "$mail" --store "$db" account add "work$i" "$MAIL_TEST_URL" bob@example.test > /dev/null; done
    timeout 300 "$mail" --store "$db" sync > "$dir/five"
    [ "$(grep -c " $n messages" "$dir/five")" = 5 ] || { cat "$dir/five"; fail "not every account has all of it"; }
    echo "with five accounts and $((5 * n)) messages the daemon used $(($(awk '/VmHWM/ { print $2 }' "/proc/$daemon/status") / 1024)) MB at most"
    stop_daemon
}

do_kill() {
    local kills=${KILLS:-120} db=$dir/kill.db i n=0 other use wait_ms state fetching=0 unsent=0
    # Few enough that it is done with them on the way, so some kills hit only changes.
    fill bob 3000
    password bob | "$mail" --store "$db" account add work "$MAIL_TEST_URL" bob@example.test > /dev/null
    : > "$dir/log"
    RANDOM=${SEED:-1}
    for ((i = 0; i < kills; i++)); do
        # The daemon is killed at a random moment, also before it is ready.
        wait_ms=$((RANDOM % 450 + 20))
        "$mail" --store "$db" daemon > "$dir/said" 2>&1 & daemon=$!
        "$live" use "$db" "$i" 2000 >> "$dir/log" 2> "$dir/use.err" & use=$!
        # Every third round only this side makes changes, so there the daemon can come to rest.
        if ((i % 3 == 2)); then other=; else "$live" busy "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" bob "$i" "$wait_ms" > /dev/null 2> "$dir/busy.err" & other=$!; fi
        sleep "$(printf '0.%03d' "$wait_ms")"
        kill -0 "$daemon" 2> /dev/null || { cat "$dir/said"; fail "round $i: the daemon ended by itself"; }
        kill -KILL "$daemon"; { wait "$daemon"; } 2> /dev/null || true; daemon=
        n=$((n + 1))
        # Whoever used it notices that it is gone.
        kill "$use" 2> /dev/null || true; { wait "$use"; } 2> /dev/null || true
        [ -z "$other" ] || wait "$other" || { cat "$dir/busy.err"; fail "round $i: the other side"; }
        state=$("$mail" --store "$db" status --json)
        if [[ $state != *'"wanted":0'* || $state != *'"synced":'[1-9]* ]]; then fetching=$((fetching + 1)); fi
        if [[ $state != *'"outbox":0'* ]]; then unsent=$((unsent + 1)); fi
    done
    echo "$n kills: $fetching left mail to fetch, $unsent left changes to send"
    # Otherwise it was not killed in the middle of anything.
    [ $((fetching * 4)) -ge "$n" ] && [ $((unsent * 4)) -ge "$n" ] || fail "too few kills hit something under way"
    timeout 120 "$mail" --store "$db" sync > "$dir/end"
    head -n 1 "$dir/end"
    timeout 300 "$live" compare "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" bob "$db" "$dir/log"
}

for t in "${todo[@]}"; do
    case $t in sync | port | push | five | kill) echo "== $t"; at=$SECONDS; "do_$t"; echo "$t: ok ($((SECONDS - at)) s)" ;; *) fail "there is no test called $t" ;; esac
done
