#!/usr/bin/env bash
# Makes stores with invented mail for the trial in Windows, with the programs for Linux. No mail can leave: the server does not exist, and no
# password is known. What waits in the stores of 0.1.0 to 0.1.2 is put there by queued.py, because they cannot wait for a time.
#   scripts/windows-guest/stores.sh WORK            WORK/run/v010 to v013 have a program that is called `mail`
#   scripts/windows-guest/stores.sh WORK large      the large store too
#   scripts/windows-guest/stores.sh WORK PART       only v010, v011, v012, v013 or big, which needs that of v013. For rehearse-real.sh
# For each of them, in WORK/files, with what is in it in WORK/known:
#   v01x.db                two messages, a draft, and one that waits
#   v01x-kill.db           the same and four messages with something large, so that a copy takes a moment
#   v01x-kill-log.db .wal  the same, and a log that is not in it yet: the draft has another text there
#   v013-kill-again.db     as v013-kill, with free pages, so that a draft more does not make it longer
# WORK/files/leaves.txt    when the one of 0.1.3 leaves
# WORK/big.db, files/big.sum   the first of 0.1.3 with 7.4 GB of mail
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"; part="${2:-}"
case "$part" in ""|large|v010|v011|v012|v013|big) ;; *) echo "stores.sh: there is no part $part" >&2; exit 2 ;; esac
"$here/clock.sh" day
cd "$1"; rm -rf lin; mkdir -p files known lin
# A day and not `in 30 days`, so that it is the same moment in each store, also when midnight is between them. Without an hour it is at 8.
day="$(date -d '+30 days' +%F)"
letter() { printf 'From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: %s\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <%s@example.test>\r\n\r\nHello from %s.\r\n' "$1" "$1" "$1" > "lin/$1.eml"; }
closed() { python3 "$here/queued.py" close "$1"; test ! -s "$1-wal"; }
known() { python3 "$here/count.py" know "$1" "known/$2.json"; }
m() { "$mail" --store "$PWD/$s" "$@"; }
# What the program itself says is in a store: messages, and drafts with their text.
has() {
    "$mail" --store "$PWD/$1" list --json | jq -e --arg w "$2" '[.threads[].from_message.subject] | sort | join(",") == $w' > /dev/null || { echo "${1#lin/} has other messages than it has to have" >&2; return 1; }
    "$mail" --store "$PWD/$1" drafts --json | jq -e --arg w "$3" '[.drafts[].from_message | "\(.subject)=\(.body | rtrimstr("\n"))"] | sort | join(",") == $w' > /dev/null || { echo "${1#lin/} has other drafts than it has to have" >&2; return 1; }
}
# The store with the name $1 from the version $v, with the letters $2, and with $3 as what `has` says of them. All mail comes before the server
# does: no version adds mail to an account that has one (store/add.blood).
fill() {
    local d files=() s="lin/$1/mail.db"; mkdir "lin/$1"
    for d in $2; do files+=("lin/$d.eml"); done
    m import --account work --address me@example.test "${files[@]}"
    for d in olddraft=Before queued=Waits; do m write --account 1 --to bo@example.test --subject "${d%=*}" --body "${d#*=}"; done
    if [ "$v" = v013 ]; then
        python3 "$here/queued.py" server "$s"; m send 2 --at "$day"
        m scheduled --json > lin/waits.json; jq -e '[.scheduled[].subject] == ["queued"]' lin/waits.json
        jq -j '.scheduled[0].leaves' lin/waits.json > lin/leaves.txt; grep -qE '^[0-9]{10}$' lin/leaves.txt
        [ -e files/leaves.txt ] || cp lin/leaves.txt files/leaves.txt
        cmp lin/leaves.txt files/leaves.txt || { echo "the message in $1 leaves at another time than that in the store before" >&2; return 1; }
    else
        python3 "$here/queued.py" wait "$s" queued
    fi
    has "$s" "$3" olddraft=Before; closed "$s"; cp "$s" "files/$1.db"; known "files/$1.db" "$1"
}
# All stores of one version.
version() {
    local f n more= s kill="first,killed1,killed2,killed3,killed4,second"; v=$1; mail="$PWD/run/$v/mail"
    for n in first second; do letter $n; done
    for n in 1 2 3 4; do python3 "$here/letters.py" one lin/killed$n.eml killed$n "${KILLED:-10}"; done
    fill "$v" "first second" first,second
    fill "$v-kill" "first second killed1 killed2 killed3 killed4" "$kill"
    s="lin/$v-kill/mail.db"; python3 "$here/queued.py" log "$s" "files/$v-kill-log"; test -s "files/$v-kill-log.wal"
    # What is in it is written down from a copy that no program has had open, because each question to one is a line in `audit`.
    mkdir "lin/$v-log"; for f in known log; do cp "files/$v-kill-log.db" "lin/$v-log/$f.db"; cp "files/$v-kill-log.wal" "lin/$v-log/$f.db-wal"; done
    known "lin/$v-log/known.db" "$v-kill-log"
    # The log is a part of the store for this program too, and the store without it is the one from before.
    has "lin/$v-log/log.db" "$kill" "olddraft=In the log"
    cp "files/$v-kill-log.db" "lin/$v-log/without.db"; has "lin/$v-log/without.db" "$kill" olddraft=Before
    if [ "$v" = v013 ]; then
        more=$v-kill-again; f="lin/$v-log/again.db"; cp "files/$v-kill.db" "$f"; python3 "$here/queued.py" space "$f"; test ! -s "$f-wal"
        cp "$f" "files/$more.db"; known "files/$more.db" "$more"
    fi
    # One post each, and nothing has been sent.
    for f in $v $v-kill $v-kill-log $more; do jq -e '.posts == ["queued=Waits to bo@example.test"] and (.drafts | length) == 1 and .spare == 0 and .sound == true' "known/$f.json" > /dev/null || { echo "$f is not as it has to be" >&2; return 1; }; done
    # And what is known of each is exactly what is in the files that the guest gets.
    for f in $v $v-kill $v-kill-log $more; do python3 "$here/count.py" same "files/$f" "known/$f.json"; done
    echo "the stores of $v are made"
}
# The size and the sum of each, so that whoever reads the log can see which file a case has left.
told() { local f; for f in "$@"; do echo "$f has $(stat -c %s "$f") bytes and the sum $(sha256sum "$f" | cut -d' ' -f1)"; done; }
# The mail comes to accounts of its own, because that of v013.db has a server.
big() {
    local s=lin/big/mail.db; mail="$PWD/run/v013/mail"; mkdir lin/big; cp files/v013.db "$s"; letter large
    m import --account large --address large@example.test lin/large.eml
    python3 "$here/letters.py" many lin/many "${ORDINARY:-20000}" "${LARGE:-815}" 6
    m import --account bulk --address bulk@example.test lin/many
    rm -r lin/many
    m list | grep large > /dev/null; closed "$s"; mv "$s" big.db; known big.db big
    sha256sum big.db | cut -d' ' -f1 > files/big.sum; echo "big.db has $(stat -c %s big.db) bytes and the sum $(cat files/big.sum)"; echo "the large store is made"
}

case "$part" in
    ""|large) for x in v010 v011 v012 v013; do version $x; done; told files/*.db files/*.wal; if [ "$part" = large ]; then big; fi ;;
    big) big ;;
    *) version "$part" ;;
esac
rm -r lin
