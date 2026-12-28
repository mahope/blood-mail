#!/usr/bin/env bash
# Makes stores with invented mail for the trial in Windows, with the programs for Linux. No mail can leave: the server does not exist, and no
# password is known. What waits in the stores of 0.1.0 to 0.1.2 is put there by queued.py, because they cannot wait for a time.
#   scripts/windows-guest/stores.sh WORK [large]    WORK/run/v010 to v013 have a program that is called `mail`
# For each of them, in WORK/files, with what is in it in WORK/known:
#   v01x.db                two messages, a draft, and one that waits
#   v01x-kill.db           the same and four messages with something large, so that a copy takes a moment
#   v01x-kill-log.db .wal  the same, and a log that is not in it yet: the draft has another text there
#   v013-kill-again.db     as v013-kill, with free pages, so that a draft more does not make it longer
# WORK/files/leaves.txt    when the one of 0.1.3 leaves
# WORK/big.db, files/big.sum   with `large`: the first of 0.1.3 with 7.4 GB of mail
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"; large="${2:-}"
cd "$1"; mkdir -p files known lin
letter() { printf 'From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: %s\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <%s@example.test>\r\n\r\nHello from %s.\r\n' "$1" "$1" "$1" > "lin/$1.eml"; }
for n in first second large; do letter $n; done
for n in 1 2 3 4; do python3 "$here/letters.py" one lin/killed$n.eml killed$n "${KILLED:-10}"; done
closed() { python3 "$here/queued.py" close "$1"; test ! -s "$1-wal"; }
known() { python3 "$here/count.py" know "$1" "known/$2.json"; }
# What the program itself says is in a store: messages, and drafts with their text.
has() {
    "$mail" --store "$PWD/$1" list --json | jq -e --arg w "$2" '[.threads[].from_message.subject] | sort | join(",") == $w' > /dev/null || { echo "$1 has other messages than $2" >&2; return 1; }
    "$mail" --store "$PWD/$1" drafts --json | jq -e --arg w "$3" '[.drafts[].from_message | "\(.subject)=\(.body | rtrimstr("\n"))"] | sort | join(",") == $w' > /dev/null || { echo "$1 has other drafts than $3" >&2; return 1; }
}

for v in v010 v011 v012 v013; do
    mail="$PWD/run/$v/mail"; mkdir "lin/$v"; s="lin/$v/mail.db"; m() { "$mail" --store "$PWD/$s" "$@"; }
    m import --account work --address me@example.test lin/first.eml lin/second.eml
    for d in olddraft=Before queued=Waits; do m write --account 1 --to bo@example.test --subject "${d%=*}" --body "${d#*=}"; done
    if [ $v = v013 ]; then
        python3 "$here/queued.py" server $s; m send 2 --at "in 30 days"
        m scheduled --json > lin/waits.json; jq -e '[.scheduled[].subject] == ["queued"]' lin/waits.json
        jq -j '.scheduled[0].leaves' lin/waits.json > files/leaves.txt; grep -qE '^[0-9]{10}$' files/leaves.txt
    else
        python3 "$here/queued.py" wait $s queued
    fi
    has $s first,second olddraft=Before; closed $s; cp $s files/$v.db; known files/$v.db $v
    m import --account work --address me@example.test lin/killed[1-4].eml
    has $s first,killed1,killed2,killed3,killed4,second olddraft=Before; closed $s; cp $s files/$v-kill.db; known files/$v-kill.db $v-kill
    python3 "$here/queued.py" log $s "files/$v-kill-log"; test -s files/$v-kill-log.wal
    # The log is a part of the store for this program too, and the store without it is the one from before.
    cp files/$v-kill-log.db lin/$v/log.db; cp files/$v-kill-log.wal lin/$v/log.db-wal
    has lin/$v/log.db first,killed1,killed2,killed3,killed4,second "olddraft=In the log"; closed lin/$v/log.db; known lin/$v/log.db $v-kill-log
    cp files/$v-kill-log.db lin/$v/without.db; has lin/$v/without.db first,killed1,killed2,killed3,killed4,second olddraft=Before
    more=
    if [ $v = v013 ]; then
        more=$v-kill-again; cp files/$v-kill.db lin/$v/again.db; python3 "$here/queued.py" space lin/$v/again.db; test ! -s lin/$v/again.db-wal
        cp lin/$v/again.db files/$more.db; known files/$more.db $more
    fi
    # One post each, and nothing has been sent.
    for f in $v $v-kill $v-kill-log $more; do jq -e '.posts == ["queued=Waits to bo@example.test"] and (.drafts | length) == 1 and .spare == 0' known/$f.json > /dev/null || { echo "$f is not as it has to be" >&2; exit 1; }; done
done
ls -l files/*.db files/*.wal

[ "$large" = large ] || { rm -r lin; exit 0; }
mail="$PWD/run/v013/mail"; mkdir lin/big; cp files/v013.db lin/big/mail.db; g() { "$mail" --store "$PWD/lin/big/mail.db" "$@"; }
g import --account large --address large@example.test lin/large.eml
python3 "$here/letters.py" many lin/many "${ORDINARY:-20000}" "${LARGE:-815}" 6
g import --account bulk --address bulk@example.test lin/many | tail -1
rm -r lin/many
g list | grep large; closed lin/big/mail.db; mv lin/big/mail.db big.db; known big.db big
sha256sum big.db | cut -d' ' -f1 > files/big.sum; ls -l big.db; rm -r lin
