#!/usr/bin/env bash
# Tries the program against a real mail server in a container (dev/server/server.sh). Not in CI.
# Usage: scripts/server-test.sh [sync] [port] [push] [bin] [five] [kill] [send] [later] [outside]. Without arguments it does all nine.
#   sync  10,000 messages: speed, memory, and that both sides have the same, byte for byte. Then the
#         same questions through the daemon and without it.
#   port  a daemon that answers on a port, as on Windows: it syncs, and the command line gives the same
#         answers through it as without it
#   push  a message archived on one side is seen on the other within 2 seconds, 20 times each way
#   bin   what is deleted here is in the bin on the server and comes back from it, what is deleted there is in the bin
#         here, and when the server empties its bin it is gone here too. 10 times
#   five  memory with five accounts at the same time, all of them with the same mail on the server
#   kill  the daemon is killed with SIGKILL 120 times, while it fetches and while both sides make
#         changes. In the last third it has first come to rest, so there the kills hit only changes and listening.
#         Afterwards both sides are the same, and nothing that was confirmed is gone.
#   send  200 messages are sent from one account to another while the daemon is killed with SIGKILL again and
#         again. Everybody gets each of them once, also who got a hidden copy, and nobody can see who that was
#         With SMTP nobody can know about a message whose last answer was lost. It is a draft again, the owner has been
#         told that it may have been sent, and everybody gets it once or not at all. All others came once
#   later the same as send, but each message has a time that was chosen for it, about two minutes ahead. The daemon is killed before
#         the first one leaves and until the last one has left, at least 160 times. None leaves before its time. Writing them has to
#         take less than that time, or it says that a message was not taken back: run at most two of these at the same time
#   outside  the test server takes nothing for another domain, so no test can write to a stranger. The program says who did not
#         get it, and the message is a draft again
# With OVER=imap the program uses IMAP, and SMTP to send. The other side still uses JMAP.
# MESSAGES, ROUNDS, KILLS, SENDS and SEED change the numbers. LONGEST is how many milliseconds the daemon in `kill` lives
# at most: a slow machine needs more than the usual 470 before something else than its start is hit.
# It has a server of its own, which is thrown away. scripts/closed.sh does the same without a container.
set -euo pipefail
cd "$(dirname "$0")/.."
over=${OVER:-jmap}
todo=("$@"); [ $# -gt 0 ] || { todo=(sync port push bin five kill send later outside); }
export BLOOD_MAIL_SERVER=test-$$
[ "$over" = jmap ] || export BLOOD_MAIL_PORTS=1
dir=$(mktemp -d)
daemon=
stop_daemon() { if [ -n "$daemon" ]; then kill "-${1:-TERM}" "$daemon" 2> /dev/null || true; wait "$daemon" 2> /dev/null || true; daemon=; fi; }
trap 'stop_daemon KILL; dev/server/server.sh stop; rm -rf "$dir"' EXIT
fail() { echo "FAILED: $*" >&2; exit 1; }
case $over in jmap | imap) ;; *) fail "OVER is jmap or imap" ;; esac

if [ -z "${BIN:-}" ]; then
    mkdir -p build/db
    BIN=$dir/bin; mkdir "$BIN"
    blood --db build/db/live build live --release -o "$BIN/live" > "$dir/live.log" 2>&1 || { cat "$dir/live.log"; exit 1; } &
    blood --db build/db/cli build cli --release -o "$BIN/mail" > "$dir/cli.log" 2>&1 || { cat "$dir/cli.log"; exit 1; } &
    wait
    [ -x "$BIN/live" ] && [ -x "$BIN/mail" ] || fail "it does not build"
fi
live=$BIN/live mail=$BIN/mail
echo "$(date -u +%F), $(uname -sm), $(nproc) cores,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-), over $over"
eval "$(dev/server/server.sh start | grep '^MAIL_TEST_')"
# The address of the program's own account.
if [ "$over" = imap ]; then account=$MAIL_TEST_IMAP; else account=$MAIL_TEST_URL; fi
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
        if grep -q ready "$dir/said"; then
            # It holds passwords, so its memory may not end in a core dump.
            grep -qE '^Max core file size +0 +0 ' "/proc/$daemon/limits" || fail "the daemon allows core dumps"
            # It belongs to root then. In scripts/closed.sh there is no root, and it belongs to nobody that is known there.
            [[ " 0 $(cat /proc/sys/kernel/overflowuid) " == *" $(stat -c %u "/proc/$daemon/environ") "* ]] || fail "the memory of the daemon can be dumped"
            return
        fi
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
    password alice | "$mail" --store "$db" account add work "$account" alice@example.test > /dev/null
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
    if [ -n "$new" ]; then password alice | "$mail" --store "$db" account add work "$account" alice@example.test > /dev/null; fi
    timeout 60 "$mail" --store "$db" sync > "$dir/port" || { cat "$dir/port"; fail "the daemon does not sync"; }
    same_through "$db" port
    [ ! -e "$db.run/port" ] || fail "the port is still written down"
    timeout 300 "$live" compare "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db"
}

do_push() {
    if [ ! -e "$db" ]; then
        password alice | "$mail" --store "$db" account add work "$account" alice@example.test > /dev/null
    fi
    start_daemon "$db"
    timeout 60 "$mail" --store "$db" sync > /dev/null
    timeout 120 "$live" push "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db" "${ROUNDS:-20}"
    stop_daemon
}

do_bin() {
    if [ ! -e "$db" ]; then
        password alice | "$mail" --store "$db" account add work "$account" alice@example.test > /dev/null
    fi
    # Before the first sync there is nothing to say which folder is the bin.
    start_daemon "$db"
    timeout 60 "$mail" --store "$db" sync > /dev/null
    timeout 120 "$live" bin "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" alice "$db" "${ROUNDS:-10}"
    stop_daemon
}

do_five() {
    local db=$dir/five.db i n=${MESSAGES:-10000}
    fill bob "$n"
    start_daemon "$db"
    # The same account is not added twice. To the server these five names are one.
    for i in bob Bob bOb boB BOB; do password bob | "$mail" --store "$db" account add "work $i" "$account" "$i@example.test" > /dev/null; done
    timeout 300 "$mail" --store "$db" sync > "$dir/five"
    [ "$(grep -c " $n messages" "$dir/five")" = 5 ] || { cat "$dir/five"; fail "not every account has all of it"; }
    echo "with five accounts and $((5 * n)) messages the daemon used $(($(awk '/VmHWM/ { print $2 }' "/proc/$daemon/status") / 1024)) MB at most"
    stop_daemon
}

do_kill() {
    local kills=${KILLS:-120} longest=${LONGEST:-470} db=$dir/kill.db i n=0 other use wait_ms state fetching=0 unsent=0 calm=0 rested alone
    # So many that the first kills come while they are fetched. The last third waits until all of them are here.
    fill bob 3000
    password bob | "$mail" --store "$db" account add work "$account" bob@example.test > /dev/null
    : > "$dir/log"
    RANDOM=${SEED:-1}
    for ((i = 0; i < kills; i++)); do
        # The daemon is killed at a random moment, also before it is ready.
        wait_ms=$((RANDOM % (longest - 20) + 20))
        rested=
        if ((i >= kills - kills / 3)); then
            rested=1
            start_daemon "$db"
            timeout 120 "$mail" --store "$db" sync > "$dir/rest" || { cat "$dir/rest"; fail "round $i: it does not come to rest"; }
            # It has started, so there is nothing to wait for. What is new is on its way soon.
            wait_ms=$((RANDOM % 450 + 20))
        else
            "$mail" --store "$db" daemon > "$dir/said" 2>&1 & daemon=$!
        fi
        "$live" use "$db" "$i" $((longest + 1530)) >> "$dir/log" 2> "$dir/use.err" & use=$!
        # Every third round only this side makes changes, and every second one at the end, so nothing new comes to be fetched.
        if [ -n "$rested" ]; then alone=$((i % 2)); else alone=$((i % 3 == 2)); fi
        if [ "$alone" = 1 ]; then other=; else "$live" busy "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" bob "$i" "$wait_ms" > /dev/null 2> "$dir/busy.err" & other=$!; fi
        sleep "$((wait_ms / 1000)).$(printf %03d $((wait_ms % 1000)))"
        kill -0 "$daemon" 2> /dev/null || { cat "$dir/said"; fail "round $i: the daemon ended by itself"; }
        kill -KILL "$daemon"; { wait "$daemon"; } 2> /dev/null || true; daemon=
        n=$((n + 1))
        # Whoever used it notices that it is gone.
        kill "$use" 2> /dev/null || true; { wait "$use"; } 2> /dev/null || true
        [ -z "$other" ] || wait "$other" || { cat "$dir/busy.err"; fail "round $i: the other side"; }
        state=$("$mail" --store "$db" status --json)
        if [[ $state != *'"wanted":0'* || $state != *'"synced":'[1-9]* ]]; then fetching=$((fetching + 1)); elif [ -n "$rested" ]; then calm=$((calm + 1)); fi
        if [[ $state != *'"outbox":0'* ]]; then unsent=$((unsent + 1)); fi
    done
    echo "$n kills: $fetching left mail to fetch, $unsent left changes to send, $calm hit a daemon that had come to rest and had nothing to fetch"
    # Otherwise it was not killed in the middle of anything.
    [ $((fetching * 4)) -ge "$n" ] && [ $((unsent * 4)) -ge "$n" ] || fail "too few kills hit something under way"
    # Over IMAP the server tells about the changes that this side has made too, so there is nearly always something to fetch.
    [ $((calm * $([ "$over" = imap ] && echo 24 || echo 8))) -ge "$n" ] || fail "too few kills hit a daemon with only changes"
    timeout 120 "$mail" --store "$db" sync > "$dir/end"
    head -n 1 "$dir/end"
    timeout 300 "$live" compare "$MAIL_TEST_URL" "$MAIL_TEST_PASSWORDS" bob "$db" "$dir/log"
}

# How often each subject is in what a search found, as "2 times 7", for those that are not there once. Those in the file
# may be missing.
not_once() { # STORE COUNT FILE
    timeout 120 "$mail" --store "$1" sync > /dev/null
    "$mail" --store "$1" search "subject:numbered" --limit 500 --json > "$dir/got"
    { grep -o '"subject":"numbered [0-9]*"' "$dir/got" | grep -o '[0-9]*' || true; seq "$2"; } | sort -n | uniq -c | awk 'NR == FNR { may[$1] = 1; next } $1 != 2 && !($1 == 1 && $2 in may) { print $1 - 1, "times", $2 }' "$3" -
}

# What has not left yet, those that wait for their time included.
waiting() { # STORE STATUS
    echo $(($(grep -o '"outbox":[0-9]*' <<< "$2" | cut -d: -f2) + $("$mail" --store "$1" scheduled --json | grep -o '"draft":' | wc -l)))
}

do_later() { do_send later; }

do_send() { # [later]
    local later=${1:-} n=${SENDS:-200} from=$dir/from${1:-}.db to=$dir/to${1:-}.db copy=$dir/copy${1:-}.db at=() first=0 early= who=alice who_to=bob who_copy=carol i d kills=0 most=100 many=6 before=0 left state wrong told unknown=0 came=0
    # Others than in `send`, so that both can be done with the same server. More of them leave in one life when the lives are long.
    if [ -n "$later" ]; then at=(--at "in 2 minutes") who=dave who_to=erin who_copy=frank many=3 n=${SENDS:-300}; fi
    if [ "$over" = imap ]; then
        { password $who; password $who; } | "$mail" --store "$from" account add work "$account" $who@example.test --send-url "$MAIL_TEST_SEND" > /dev/null
    else
        password $who | "$mail" --store "$from" account add work "$account" $who@example.test > /dev/null
    fi
    timeout 60 "$mail" --store "$from" sync > /dev/null
    if [ "$over" = jmap ]; then
        # That the server did not send something is only believed when it still knows of something older. So there is one.
        d=$("$mail" --store "$from" write --account 1 --to "$who@example.test" --subject "the first" --body "Text" --json | grep -o '"draft":[0-9]*' | cut -d: -f2)
        "$mail" --store "$from" send "$d" > /dev/null 2>&1
        for _ in $(seq 60); do
            timeout 60 "$mail" --store "$from" sync > /dev/null
            [ "$(waiting "$from" "$("$mail" --store "$from" status --json)")" != 0 ] || break
            sleep 0.5
        done
        [ "$(waiting "$from" "$("$mail" --store "$from" status --json)")" = 0 ] || fail "the first message does not leave"
        sleep 2
    fi
    [ -z "$later" ] || first=$(($(date +%s) + 120))
    for i in $(seq "$n"); do
        d=$("$mail" --store "$from" write --account 1 --to "Bo <$who_to@example.test>" --bcc $who_copy@example.test --subject "numbered $i" --body "Text $i, æøå" --json | grep -o '"draft":[0-9]*' | cut -d: -f2)
        "$mail" --store "$from" send "$d" "${at[@]}" > "$dir/said" 2>&1 || { cat "$dir/said"; fail "message $i cannot be sent"; }
    done
    # The last one can be taken back, and is then sent again.
    "$mail" --store "$from" undo > /dev/null
    [ "$(waiting "$from" "$("$mail" --store "$from" status --json)")" = $((n - 1)) ] || fail "a message was not taken back"
    "$mail" --store "$from" send "$d" "${at[@]}" > /dev/null 2>&1
    if [ -z "$later" ]; then sleep 10; else
        password $who_to | "$mail" --store "$to" account add work "$account" $who_to@example.test > /dev/null
        [ "$(date +%s)" -lt $((first - 8)) ] || fail "this machine is so slow that the first message leaves already"
        while [ "$(date +%s)" -lt $((first - 8)) ]; do sleep 0.2; done
    fi
    RANDOM=${SEED:-1}
    while :; do
        state=$("$mail" --store "$from" status --json)
        left=$(waiting "$from" "$state")
        if [ -n "$later" ] && [ -z "$early" ] && [ "$(date +%s)" -ge $((first - 3)) ]; then
            timeout 60 "$mail" --store "$to" sync > /dev/null
            [ "$left" = "$n" ] && [ "$(date +%s)" -lt "$first" ] && [[ $("$mail" --store "$to" status --json) == *'"messages":0,'* ]] || fail "something left before its time"
            early=$kills
        fi
        [ "$left" != 0 ] || break
        [ "$kills" -lt 2000 ] || fail "$left messages are still here after $kills kills"
        # Long enough to get somewhere, and not to the end, however fast the machine is.
        if [ "$left" = "$before" ]; then most=$((most < 900 ? most + 30 : most)); elif [ $((before - left)) -gt $many ]; then most=$((most > 60 ? most - 20 : most)); fi
        before=$left
        "$mail" --store "$from" daemon > "$dir/said" 2>&1 & daemon=$!
        sleep "$(printf '0.%03d' $((RANDOM % most + 20)))"
        kill -KILL "$daemon" 2> /dev/null || { cat "$dir/said"; fail "the daemon ended by itself"; }
        { wait "$daemon"; } 2> /dev/null || true; daemon=
        kills=$((kills + 1))
    done
    timeout 120 "$mail" --store "$from" sync > /dev/null
    "$mail" --store "$from" status
    # Over SMTP these are the ones that nobody can know about, and the owner has been told.
    "$mail" --store "$from" drafts --json | grep -o '"subject":"numbered [0-9]*"' | grep -o '[0-9]*' > "$dir/unknown" || true
    unknown=$(wc -l < "$dir/unknown")
    if [ "$over" = jmap ]; then
        [ "$unknown" = 0 ] || { "$mail" --store "$from" drafts | head; fail "some are drafts again"; }
    else
        told=$("$mail" --store "$from" status --json | grep -o '"action":"[a-z-]*"' || true)
        [ -z "$(grep -v '"sent-unknown"' <<< "$told" | grep . || true)" ] || fail "the owner was told something else: $told"
        [ "$(grep -c . <<< "$told" || true)" = "$unknown" ] || fail "$unknown are drafts again, and the owner was not told about each of them"
        # One for each kill is the most there can be, and then nothing was tried.
        [ $((unknown * 2)) -le "$n" ] || fail "nobody knows about $unknown messages"
    fi
    [ $((kills * 8)) -ge "$n" ] || fail "too few kills hit something under way"
    if [ -n "$later" ]; then
        echo "$early of the $kills kills were before the first one left, and nobody had anything then"
        [ "$kills" -ge "${LATER_KILLS:-160}" ] || fail "only $kills kills. Set SENDS higher"
    else
        password $who_to | "$mail" --store "$to" account add work "$account" $who_to@example.test > /dev/null
    fi
    password $who_copy | "$mail" --store "$copy" account add work "$account" $who_copy@example.test > /dev/null
    # What was sent last can take a moment.
    for i in $(seq 30); do
        timeout 60 "$mail" --store "$to" sync > /dev/null; timeout 60 "$mail" --store "$copy" sync > /dev/null
        [[ $("$mail" --store "$to" status --json)$("$mail" --store "$copy" status --json) != *"\"messages\":$n,"*"\"messages\":$n,"* ]] || break
        # With some that nobody knows about there is no number to wait for.
        [ "$unknown" = 0 ] || [ "$i" -lt 5 ] || break
        sleep 1
    done
    for i in "$to" "$copy" "$from"; do
        wrong=$(not_once "$i" "$n" "$dir/unknown")
        [ -z "$wrong" ] || { head -5 <<< "$wrong"; fail "$(wc -l <<< "$wrong") messages are not there once in $(basename "$i")"; }
    done
    if "$mail" --store "$to" list --json --limit 500 | grep -qi $who_copy; then fail "it can be seen who got a hidden copy"; fi
    "$mail" --store "$from" folders
    [ "$("$mail" --store "$from" folders --json | grep -o '"role":"drafts","total":[0-9]*')" = '"role":"drafts","total":0' ] || fail "there are drafts left on the server"
    if [ "$unknown" -gt 0 ]; then
        "$mail" --store "$to" search subject:numbered --limit 500 --json > "$dir/got"
        for i in $(cat "$dir/unknown"); do if grep -q "\"subject\":\"numbered $i\"" "$dir/got"; then came=$((came + 1)); fi; done
        echo "nobody can know about $unknown of them, and $came of those did come, once"
    fi
    echo "$((n - unknown)) messages came once to each of 2 people, through $kills kills"
}

do_outside() {
    local store=$dir/outside.db to=$dir/inside.db d state
    if [ "$over" = imap ]; then
        { password carol; password carol; } | "$mail" --store "$store" account add work "$account" carol@example.test --send-url "$MAIL_TEST_SEND" > /dev/null
    else
        password carol | "$mail" --store "$store" account add work "$account" carol@example.test > /dev/null
    fi
    timeout 60 "$mail" --store "$store" sync > /dev/null
    # One to a stranger only, and one to a stranger and to somebody here.
    for d in "somebody@outside.test" "somebody@outside.test, dave@example.test"; do
        d=$("$mail" --store "$store" write --account 1 --to "$d" --subject "outside of here" --body "Text" --json | grep -o '"draft":[0-9]*' | cut -d: -f2)
        "$mail" --store "$store" send "$d" > /dev/null 2>&1
    done
    # A message waits a little, so that it can be taken back.
    for _ in $(seq 60); do
        timeout 60 "$mail" --store "$store" sync > /dev/null
        state=$("$mail" --store "$store" status --json)
        [ "$(waiting "$store" "$state")" != 0 ] || break
        sleep 0.5
    done
    [ "$(waiting "$store" "$state")" = 0 ] || fail "something still waits to leave"
    [ "$(grep -o 'somebody@outside.test: 550' <<< "$state" | wc -l)" = 2 ] || { echo "$state"; fail "the server did not refuse the stranger both times"; }
    [ "$("$mail" --store "$store" drafts --json | grep -o '"subject":"outside of here"' | wc -l)" = 1 ] || fail "the message that nobody got is not a draft again"
    password dave | "$mail" --store "$to" account add work "$account" dave@example.test > /dev/null
    for _ in $(seq 30); do
        timeout 60 "$mail" --store "$to" sync > /dev/null
        d=$("$mail" --store "$to" search "subject:outside" --json | grep -o '"subject":"outside of here"' | wc -l) || true
        [ "$d" = 0 ] || break
        sleep 0.5
    done
    [ "$d" = 1 ] || fail "the one who is here got $d messages"
    echo "the stranger was refused both times with 550, and the other one got the message once"
}

for t in "${todo[@]}"; do
    case $t in sync | port | push | bin | five | kill | send | later | outside) echo "== $t"; at=$SECONDS; "do_$t"; echo "$t: ok ($((SECONDS - at)) s)" ;; *) fail "there is no test called $t" ;; esac
done
