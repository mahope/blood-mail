#!/usr/bin/env bash
# Makes stores with invented mail for the trial in Windows, with the programs for Linux. No mail can leave: the server does not exist, and no
# password is known. That a message was sent is only written in the store, as the program does it after a server has taken the message.
#   scripts/windows-guest/stores.sh WORK OLD NEW [large]    OLD and NEW are mail of 0.1.3 and of 0.1.4
# WORK/files/queued.db   0.1.3: two messages, a draft, one that waits for its time, and one that was sent
# WORK/files/leaves.txt  when that one leaves
# WORK/files/after.db    0.1.4: the same later, with a new message and a new draft, and the one that waited was sent
# WORK/mid.db, big.db    with `large`: one of 700 MB that can get more mail, and the first with 7.4 GB of mail
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
old="$(readlink -f "$2")"; new="$(readlink -f "$3")"; large="${4:-}"
cd "$1"; mkdir -p files lin/data lin/after
letter() {
    printf 'From: Bo <bo@example.test>\r\nTo: me@example.test\r\nSubject: %s\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\nMessage-ID: <%s@example.test>\r\n\r\nHello from %s.\r\n' "$1" "$1" "$1" > "lin/$1.eml"
}
for n in first second third large; do letter $n; done
closed() { python3 "$here/queued.py" close "$1"; test ! -s "$1-wal"; }

a=lin/data/mail.db; m() { "$old" --store "$PWD/$a" "$@"; }
m import --account work --address me@example.test lin/first.eml lin/second.eml
for d in olddraft=Before queued=Waits earlier=Gone; do m write --account 1 --to bo@example.test --subject "${d%=*}" --body "${d#*=}"; done
python3 "$here/queued.py" server $a
m send 2 --at "in 30 days"; m send 3 --at "in 20 days"
python3 "$here/queued.py" sent $a earlier
m scheduled --json > lin/waits.json; jq -e '[.scheduled[].subject] == ["queued"]' lin/waits.json
jq -j '.scheduled[0].leaves' lin/waits.json > files/leaves.txt; grep -qE '^[0-9]{10}$' files/leaves.txt
m drafts --json | jq -e '[.drafts[].from_message.subject] == ["olddraft"]'
closed $a; cp $a files/queued.db

b=lin/after/mail.db; cp $a $b; n() { "$new" --store "$PWD/$b" "$@"; }
n list > /dev/null
n import --account later --address later@example.test lin/third.eml
n write --account 1 --to bo@example.test --subject newdraft --body After
python3 "$here/queued.py" sent $b queued
n list --json | jq -e '[.threads[].from_message.subject] | sort == ["first", "second", "third"]'
n drafts --json | jq -e '[.drafts[].from_message.subject] | sort == ["newdraft", "olddraft"]'
n scheduled --json | jq -e '.scheduled == []'
closed $b; cp $b files/after.db

[ "$large" = large ] || exit 0
mkdir lin/mid; "$old" --store "$PWD/lin/mid/mail.db" import --account work --address me@example.test lin/large.eml
python3 "$here/queued.py" fill lin/mid/mail.db "${FILL:-700}"; closed lin/mid/mail.db; mv lin/mid/mail.db mid.db
mkdir lin/big; cp $a lin/big/mail.db; g() { "$old" --store "$PWD/lin/big/mail.db" "$@"; }
g import --account large --address large@example.test lin/large.eml
python3 "$here/letters.py" lin/many "${ORDINARY:-20000}" "${LARGE:-815}" 6
g import --account bulk --address bulk@example.test lin/many | tail -1
rm -r lin/many
g list | grep large; closed lin/big/mail.db; mv lin/big/mail.db big.db; ls -l mid.db big.db
