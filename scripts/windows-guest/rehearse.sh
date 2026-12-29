#!/usr/bin/env bash
# Tries the trial itself, on Linux and without Windows: the same guest.ps1, cases, run.sh, count.py and verdict.py, with programs that only look
# like ours. First all of it without a fault, which has to be green. Then one fault at a time, and each has to be red for the right reason.
#   scripts/windows-guest/rehearse.sh [WORK] [all|half1|half2|green|faults|words|kept|content|secret|pulse|clock|whole|outside|step|NAME]
# `words` is only what public.txt lets through, which takes seconds, and `kept` what may be kept and what stops, which takes five minutes. `secret` is all that has a marked link and a marked secret in it, and `pulse` is
# the line that says where the guest is. `half1` and `half2` are all of it in two parts, which can run at the same time when each has a WORK and its processes for itself.
# It needs pwsh 7 or newer, Python 3.9 and about 5 GB in WORK. It ends every program that is called mail.exe, so one at a time on a computer.
# In a container it needs something that takes in processes whose parent has ended, as `docker run --init` does.
# Whether stores.sh, queued.py, count.py and disk.sh understand real stores is for rehearse-real.sh, which needs the real programs for Linux.
# What this cannot show is what only Windows does: rights, files that are held, the runtime of Visual C++, windows, and real disks.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; work="${1:-$(mktemp -d)}"; only="${2:-all}"
for x in pwsh python3 setsid pgrep; do command -v $x > /dev/null || { echo "rehearse.sh: $x is not here" >&2; exit 2; }; done
umask 077; mkdir -p "$work"; work="$(cd "$work" && pwd)"
pwsh -NoProfile -NonInteractive -File "$here/rehearse/read.ps1" "$here"
rm -rf "$work/places"; mkdir "$work/places"; pwsh -NoProfile -NonInteractive -File "$here/rehearse/places.ps1" "$here" "$work/places"; rm -r "$work/places"
# What may be said, in the guest and on the host. It comes first, because nothing else is worth its time when this does not hold.
python3 -I "$here/rehearse/words.py" "$here"
rm -rf "$work/words"; mkdir "$work/words"; pwsh -NoProfile -NonInteractive -File "$here/rehearse/words.ps1" "$here" "$work/words" > "$work/words.txt" || { grep -vE '^[0-9:]{8} ' "$work/words.txt"; exit 1; }
tail -n 1 "$work/words.txt"; rm -r "$work/words" "$work/words.txt"
if [ "$only" = words ]; then exit 0; fi
# What is said of the screen, and what may be kept. And what stops a case, a machine and all three. One fault by its name does without these five minutes.
if [ "$only" = all ] || [ "$only" = half1 ] || [ "$only" = kept ]; then
    bash "$here/rehearse/kept.sh" "$here" "$work"
    bash "$here/rehearse/stops.sh" "$here" "$work"
fi
if [ "$only" = kept ]; then exit 0; fi

base="$work/base"; rm -rf "$base"; mkdir -p "$base/files" "$base/known"
for v in 0 1 2 3 6; do
    d="$base/files/v01$v"; mkdir "$d"; cp "$here/rehearse/fake.py" "$d/mail.exe"; chmod 700 "$d/mail.exe"; echo "0.1.$v" > "$d/version"
done
# Only the name of this one counts.
mkdir "$base/files/vc"; echo x > "$base/files/vc/vcruntime140.dll"
# The text of a release: here it is only the sum of the program.
sha256sum "$base/files/v016/mail.exe" | cut -d' ' -f1 > "$base/files/v016/update.txt"
sha256sum "$base/files/v013/mail.exe" | cut -d' ' -f1 > "$base/files/v013.update.txt"
python3 -I "$here/rehearse/stores.py" "$base/files" "$base/known" "$base/big.db"
# Whether the comparison of two stores finds what it has to find.
if [ "$only" = all ] || [ "$only" = half1 ] || [ "$only" = content ]; then python3 -I "$here/rehearse/content.py" "$base" "$here"; fi

wrong=0; nth=0
# Whether something that is marked came where somebody can see it. With `host` it was on the port itself, and with `guest` it may not even have come
# out of the guest: neither to the port, nor to its own file or the screen. It has to have been said at all, or this would show nothing.
hidden() {
    local places=("$1.txt" "$1/out") x
    [ -e "$1/home/marked" ] || said="nothing that is marked was ever said"
    if [ "$2" = guest ]; then places+=("$1/home/result.txt" "$1"/serial-*.raw "$1"/screen-*.log); fi
    for x in "${places[@]}"; do if [ ! -e "$x" ]; then said="$x is not there"; elif grep -raqE 'MARKED|files\.example' "$x"; then said="something that is marked can be seen in ${x#"$work/"}"; fi; done
}
# rehearse NAME MACHINE CASES CODE REASON [NAME=VALUE...]: CASES are words of grep, or - for all. The end has to be CODE, and REASON in what is said.
# With `never` before it, that may not be said. With `limit`, all of it has so many minutes. With `stop`, run.sh is ended from outside after so
# many seconds, with the signal `with`. With `hides` nothing that is marked may be seen: see `hidden`. `tells` is what host.txt has to have, and `counts` count.txt.
# `stays` is a file that has to be left on the disk of the large store.
rehearse() {
    local name=$1 machine=$2 cases=$3 want=$4 reason=$5 at stray code=0 limit="${limit:-120}" stop="${stop:-}" with="${with:-TERM}" never="${never:-}" end_it=(); shift 5
    local tells="${tells:-}" hides="${hides:-}" none="${none:-}" has="${has:-}" lacks="${lacks:-}" counts="${counts:-}" stays="${stays:-}" on= x said=
    # One fault at a time is to be told in full here, so both sides go on after it. What has to stop is tried by itself, further down.
    if [ "$want" != 0 ]; then on=yes; fi
    [ -z "$stop" ] || end_it=(timeout --preserve-status -s "$with" "$stop")
    nth=$((nth + 1))
    case "$only" in all|"$name") ;; half1) [ $((nth % 2)) = 1 ] || return 0 ;; half2) [ $((nth % 2)) = 0 ] || return 0 ;; secret) [ -n "$hides" ] || return 0 ;; pulse) [ -n "$tells" ] || return 0 ;; green) [ "$want" = 0 ] || return 0 ;; faults) [ "$want" != 0 ] || return 0 ;; *) return 0 ;; esac
    at="$work/$name"; rm -rf "$at"; cp -r "$base" "$at"
    # What only Windows can do is left out.
    awk -v m="$machine" -v c="$cases" '$1 == m && $4 !~ /windows/ && (c == "-" || $2 ~ c)' "$here/cases.txt" "$here/rehearse/three.txt" > "$at/files/cases.txt"
    echo "=== $name: $(wc -l < "$at/files/cases.txt") cases, from $(date +%T)"
    env REHEARSAL="$here/rehearse/host.sh" PAUSE=0.2 LOOK=1 STILL=20 SLOW_START=60 GUEST_MOST=20 HOST_GOES_ON=$on GUEST_GOES_ON=$on "$@" ${end_it[@]+"${end_it[@]}"} "$here/run.sh" "$at" "$machine" "$limit" > "$at.txt" 2>&1 || code=$?
    # What run.sh could not turn off itself.
    if [ -n "$stop" ] && [ -e "$at/machine.pid" ]; then kill -9 -- "-$(cat "$at/machine.pid")" 2>/dev/null || true; sleep 1; fi
    # A line that went to a file with another name than the right one, as when a function hides the name of the log.
    stray=$(find "$at" -maxdepth 1 -type f -size +0 | grep -E '/([0-9a-f]{64}|none)$' || true)
    # The workflow ends the other machines when there is this file. Only what can be wrong for all of them makes it.
    if [[ -z "$on" || " $* " == *" HOST_GOES_ON= "* ]] && [ "$(grep -qE '^[0-9:]+ BROKEN everything ' "$at/out/lines.txt" "$at/out/host.txt" 2>/dev/null && echo yes)" != "$([ -e "$at/out/breach.txt" ] && echo yes)" ]; then said="breach.txt is not there only when it has to be"; fi
    if [ -n "$has" ]; then while read -r -d '|' x; do grep -qF "$x" "$at/out/lines.txt" || said="nothing says: $x"; done <<< "$has|"; fi
    if [ -n "$lacks" ] && grep -qE "$lacks" "$at/out/lines.txt"; then said="it says $(grep -m1 -oE "$lacks" "$at/out/lines.txt")"; fi
    if [ -n "$none" ] && grep -qhE "$none" "$at"/out/still-*.txt; then said="the host went on looking"; fi
    if [ -n "$tells" ] && ! grep -qE "$tells" "$at/out/host.txt"; then said="the host does not say: $tells"; fi
    if [ -n "$counts" ] && ! grep -qE "$counts" "$at/out/count.txt"; then said="the count does not say: $counts"; fi
    if [ -n "$stays" ] && ! compgen -G "$at/disks/SLOW/data/$stays" > /dev/null; then said="$stays did not stay where it was"; fi
    if [ -n "$hides" ]; then hidden "$at" "$hides"; fi
    if [ -n "$said" ]; then wrong=$((wrong + 1)); echo "WRONG $name: $said. See $at.txt"
    elif [ -n "$stray" ]; then wrong=$((wrong + 1)); echo "WRONG $name: lines were written in $stray"
    elif [ -n "$never" ] && grep -qE "$never" "$at/out/verdict.txt"; then wrong=$((wrong + 1)); echo "WRONG $name: it says $(grep -m1 -oE "$never" "$at/out/verdict.txt"). See $at.txt"
    elif [ "$want" != 0 ] && grep -qE '^(HELD|GREEN)' "$at/out/verdict.txt"; then wrong=$((wrong + 1)); echo "WRONG $name: it says that it held. See $at.txt"
    elif [ "$code" != "$want" ] || ! grep -qE "$reason" "$at/out/verdict.txt"; then
        wrong=$((wrong + 1)); echo "WRONG $name: it ended with $code and not $want, or did not say: $reason. See $at.txt"; tail -n 60 "$at/out/verdict.txt" 2>/dev/null || tail -n 30 "$at.txt"
    else echo "right $name: $code, $(grep -m1 -oE "$reason" "$at/out/verdict.txt")"; rm -rf "$at"; fi
}
rehearse green-A A - 0 '^HELD, machine A: '
# The one known fault of the program is seen in leftover, and has to be named: that one, and no other.
rehearse green-B B - 0 '^HELD, machine B: every point that it has to show was shown and held, and with a known fault of the program: P3 in leftover\. '
# The folder with the file that the old programs need is not in the path of a case that has to be without it, and is in that of the others.
rehearse path B '^path$' 0 '^HELD, machine B: '
# A start on trial gets 5 seconds here, so that the slower disk needs two, as it does with 900 seconds and the real store.
rehearse green-C C - 0 '^HELD, machine C: ' FAKE_PROVING=5
# All of the mail is there, and something else in the store is another: a mark on a message, or a line of the log.
rehearse flag B '^letters$' 10 'FAIL letters counted letters: 1 wrong // OTHER messages: 1 rows have another flagged$' FAKE_FAULT=flag
rehearse gist B '^letters$' 10 'FAIL letters counted letters: 1 wrong // OTHER messages: 1 rows have another preview$' FAKE_FAULT=gist
rehearse seven B '^letters$' 10 'FAIL letters counted letters: 1 wrong // SCHEMA table drafts is another$' FAKE_FAULT=seven
# It refuses, and has changed a byte.
rehearse touches B '^room-v013$' 10 'FAIL room-v013 hand-refused' FAKE_FAULT=touches
# 0.1.0 leaves a log, and then the host says which bytes are right.
rehearse handlog B '^room-v010$' 0 '^HELD, machine B: '
rehearse flip B '^room-v010$' 10 'FAIL room-v010 counted hand-copy: 2 wrong // BYTES: 1 pages are another than when SQLite writes the log in the store: 1 // HEADER application is another$' FAKE_FAULT=flip
rehearse nolog B '^room-v010$' 10 'FAIL room-v010 counted hand-copy: 3 wrong // BYTES: 1 pages are another than when SQLite writes the log in the store: [0-9]+ // OTHER audit: 1 rows are new for drafts, and 2 have to be there // OTHER audit: 2 rows are new for list, and 3 have to be there$' FAKE_FAULT=nolog
# Both copies are wrong in the same way. The versions that leave no log are the ones where the guest knows the bytes itself, and it has to say so. For the other two it
# cannot know, and may not say it: there the host does. Without a log there is nothing to forget, so then the guest says nothing.
flips='2 wrong // BYTES: 1 pages are another than when SQLite writes the log in the store: 1 // HEADER application is another$'
nologs='3 wrong // BYTES: 1 pages are another than when SQLite writes the log in the store: [0-9]+ // OTHER audit: 0 rows are new for drafts, and 3 have to be there // OTHER audit: 0 rows are new for list, and 3 have to be there$'
has='FAIL direct-1 becomes v012: the copies are not what the store was|FAIL direct-1 becomes v013: the copies are not what the store was' lacks='FAIL direct-1 becomes v01[01]' counts="FAIL direct-1 counted v011-copy: $flips" \
    rehearse tried-flip A '^direct-1$' 10 "FAIL direct-1 counted v010-copy: $flips" FAKE_FAULT=tried-flip
lacks='FAIL direct-1 becomes' counts="FAIL direct-1 counted v011-copy: $nologs" rehearse tried-nolog A '^direct-1$' 10 "FAIL direct-1 counted v010-copy: $nologs" FAKE_FAULT=tried-nolog
rehearse writes B '^room-v010$' 10 'FAIL room-v010 counted hand-refused: 2 wrong // BYTES: 1 pages are another than when SQLite writes the log in the store: [0-9]+ // OTHER audit: 3 rows are new for list, and the trial gave 2$' FAKE_FAULT=writes
rehearse forget B '^letters$' 10 'FAIL letters counted .*OTHER audit: 1 rows are gone' FAKE_FAULT=forget
rehearse lost B '^letters$' 10 'FAIL letters counted .*LOST the message second' FAKE_FAULT=lost
rehearse twice B '^letters$' 10 'FAIL letters counted .*TWICE the message first' FAKE_FAULT=twice
rehearse missing A '^kill-v013$' 10 'FAIL kill-v013 store-there' FAKE_FAULT=missing
rehearse half A '^kill-v013$' 10 'FAIL kill-v013 undisturbed the two copies are not the same' FAKE_FAULT=half
rehearse nocopy B '^twice-v013$' 10 'FAIL twice-v013 undisturbed' FAKE_FAULT=nocopy
# The new version does not ask for room again when the version before was used in between.
rehearse noask B '^again$' 10 'FAIL again asks-again' FAKE_FAULT=noask
rehearse never A '^kill-v013$' 40 'UNSURE kill-v013 step-changing' FAKE_FAULT=never
# No answer in its time can be the program or the machine. It is red, and says so.
lacks='FAIL' rehearse hang B '^letters$' 40 'UNSURE letters answers .*did not answer in [0-9]+ s, and that can be the machine or the program' FAKE_FAULT=hang
rehearse standstill B '^letters$' 30 'STOOD STILL' FAKE_FAULT=standstill
# It is started again then, and everything else is tried. It once was turned off while it worked, because the host listened to the wrong file.
never='nothing came from Windows|the guest did not say that all cases are done|stood still two times' rehearse goeson B '^(letters|room-v013|room-v010|damaged|week|link)$' 30 'STOOD STILL' \
    FAKE_FAULT=standstill FAKE_PAUSE=0.5 SLOW_START=12
rehearse slow B '^letters$' 30 'LATE letters it was not done after 3 s' GUEST_CASE=3 FAKE_PAUSE=2
# Windows refuses to make the link itself. That is not red, and its words are in the result. But any other way to be without a link is, and so is a
# link that was made and not refused by the program.
rehearse linkrefused B '^link$' 0 'NOT TRIED link file-refused Windows itself refused to make the link, with 1: // You do not have sufficient privilege' GUEST_LINK=refused
rehearse linkother B '^link$' 40 'UNSURE link file-refused .*The system cannot find the path' GUEST_LINK=other
rehearse linklost B '^link$' 40 'UNSURE link unchanged there is no link' GUEST_LINK=lost
rehearse linkwrong B '^link$' 10 'FAIL link file-refused' FAKE_FAULT=link
# The time for all of it is over in the middle of the cases.
limit=1 rehearse overtime A - 30 'LATE the (start [0-9]+: the time for all of it is over|time was over after the start)'
# All was shown and nothing was wrong, but the machine is never off.
limit=1 rehearse endless B '^letters$' 30 'LATE the start 1: the time for all of it is over' HOST_FAULT=endless
# Nothing ever comes from the machine.
rehearse dead B '^letters$' 30 'LATE the start 1: nothing came from Windows' HOST_FAULT=dead
# The count would never end.
limit=1 rehearse slowcount B '^letters$' 30 'LATE the count was not done after' HOST_FAULT=slowcount GRACE=1
# What GitHub does at the limit of the step: first it asks, and then it ends it without a word.
stop=40 rehearse stopped A - 30 'LATE everything: this script was ended from outside'
stop=40 with=KILL rehearse killed A - 137 '^RED, 40: machine A was not finished'
# Every random kill comes when the update is over, so none of them says anything.
rehearse late A '^kill-v013$' 40 'UNSURE kill-v013 kills only 0 of 60' GUEST_LATE=9000
# And here every one comes before the new version is started.
rehearse early A '^kill-v013$' 40 'UNSURE kill-v013 kills only 0 of' GUEST_LATE=-9000
# Every one comes when the new version runs, and before anything of the update can be seen.
rehearse atstart A '^kill-v013$' 40 'UNSURE kill-v013 kills only 0 of [0-9]+ ended an update at a step' FAKE_FAULT=waits GUEST_SOON=yes
# Everything that was to be ended had ended by itself.
rehearse miss A '^kill-v013$' 40 'UNSURE kill-v013 step-copying' GUEST_MISS=yes GUEST_LATE=9000
rehearse missheld B '^held-(log|store)-v013$' 40 'UNSURE held-store-v013 held' GUEST_MISS=yes
# It is held, and that is in the way of nothing.
for x in log store; do lacks="PASS held-$x-v013 held" rehearse loose-$x B "^held-$x-v013\$" 40 "UNSURE held-$x-v013 held fails: the $x was held, and nothing shows" GUEST_LOOSE=yes; done
# The log is held, and the program gives up before it does anything with it. So the log is there only because this trial holds it, and that is no sign.
lacks='PASS held-log-v013 held' rehearse held-early B '^held-log-v013$' 40 'UNSURE held-log-v013 held fails: the log was held, and nothing shows' FAKE_FAULT=early
# One start is enough for the large store, so nobody sees the second.
rehearse onestart C '^large-40$' 40 'UNSURE large-40 second-start'
# The log is emptied where nobody can see it. That alone is not red, and it is said. Without 20 kills it is red too.
rehearse emptied A '^kill-v013$' 0 'kill-v013 step-emptied: not hit in Windows; every file operation was cut off one by one on Linux' FAKE_FAULT=noempty
rehearse emptied-late A '^kill-v013$' 40 'kill-v013 did not show: kills step-emptied' FAKE_FAULT=noempty GUEST_LATE=9000
# Every power cut comes too late.
rehearse latecut A '^cut' 40 'UNSURE cuts enough-before' HOST_FAULT=latecut
# What the cut has left is wrong. There is a whole second copy each time, and that is no excuse. Only one state is not decided, and it has its name.
for x in "cuttorn DAMAGED: SQLite cannot read it" "cutlost LOST the message second" "cutformat FORMAT 19, and it was 17"; do
    lacks='(PASS|UNSURE) cut-02-v013 mail-whole' has='FAIL cut-02-v013 mail-whole' rehearse "${x%% *}" A '^cut-02-v013$' 10 "FAIL cut-02-v013 counted found: .*${x#* }" "HOST_FAULT=${x%% *}"
done
lacks='(PASS|FAIL) cut-02-v013 mail-whole' counts='PASS cut-02-v013 counted, 2 times' rehearse cutbare A '^cut-02-v013$' 40 'UNSURE cut-02-v013 mail-whole the changed store is there after the cut at swapped without a noted copy' HOST_FAULT=cutbare
# The first two times that a line is said, the port does not work. And then all three times.
rehearse deaf A '^cut-01-v013$' 0 '^HELD, machine A: ' GUEST_DEAF=2
rehearse deafer B '^letters$' 30 'LATE the start 1 ended, and no case was begun in it' GUEST_DEAF=3
# A disk that is too slow for the large store is no fault of the program.
rehearse slowdisk C '^large-kill$' 40 'UNSURE large-kill becomes it was not done in its time' GUEST_MOST=1 FAKE_PAUSE=1
rehearse nocut A '^cut-01-v013$' 40 'UNSURE cut-01-v013 landed' HOST_FAULT=nocut
# The disk of the large store is too small for a copy that nobody uses. This trial once left one there itself, and said nine times that the program was wrong. Now it
# says once that it is wrong itself. And when there is room and the program says that there is not, it is the program.
lacks='FAIL|UNSURE' rehearse roomleft C '^large-kill$' 20 'BROKEN large-kill this trial left [0-9]+ bytes free before try [0-9]+' GUEST_KEEPS=yes
# A second copy that a red case has left. Only one that this case has noted as its own goes before the next case, by its name, size and sum. Any other stays where it is,
# the cases that need the disk are not decided, and nothing of the large store is touched.
strict="HOST_GOES_ON= GUEST_GOES_ON="; not_begun='UNSURE large-(40|kill) becomes it was not begun, because there is something beside the store that no case has noted as its own'
has='large-100 has made a second copy, with|it was left by the case large-100|ENDED large-40' lacks='stays where it is' rehearse owncopy C '^large-(100|40)$' 10 'FAIL large-100 copies' GUEST_FAILS=large-100 FAKE_PROVING=5 $strict
has='large-100 has made a second copy, with|a second copy stays where it is' lacks='is removed before a case begins' stays='mail.db.original-????????????????' rehearse copysum C '^large-' 10 "$not_begun" GUEST_FAILS=large-100 HOST_FAULT=copysum $strict
has='a second copy stays where it is' lacks='is removed before a case begins' stays=mail.db.original-0000000000000000 rehearse leftcopy C '^large-' 40 "$not_begun" HOST_FAULT=leftcopy $strict
has='a file stays where it is, because nobody knows it' lacks='is removed before a case begins' stays=other.db rehearse leftfile C '^large-' 40 "$not_begun" HOST_FAULT=leftfile $strict
# The program can leave an empty lock beside a copy. It goes with a copy that a case has noted. One that is not empty, or that belongs to no such copy, stays.
has='it was left by the case large-100|the empty lock of that copy is removed with it|ENDED large-40' lacks='stays where it is' rehearse ownlock C '^large-(100|40)$' 10 'FAIL large-100 copies' GUEST_FAILS=large-100 HOST_FAULT=ownlock FAKE_PROVING=5 $strict
has='large-100 has made a second copy, with|a file stays where it is, because nobody knows it' lacks='is removed before a case begins' stays='mail.db.original-????????????????.lock' rehearse fulllock C '^large-' 10 "$not_begun" GUEST_FAILS=large-100 HOST_FAULT=fulllock $strict
has='a file stays where it is, because nobody knows it' lacks='is removed before a case begins' stays=mail.db.original-0000000000000000.lock rehearse leftlock C '^large-' 40 "$not_begun" HOST_FAULT=leftlock $strict
# The room of what was removed is free only some seconds later.
has='s for room on the disk, and then' rehearse slowroom C '^large-(100|kill)$' 0 '^HELD, machine C: ' GUEST_SLOWROOM=3
# The program was ended between its copy and the note of it. That state stays as it is, and what the program says to it is not hidden.
has='The copy stays, and the program goes on from there' lacks='BROKEN|FAIL' rehearse orphan C '^large-kill$' 40 'UNSURE large-kill becomes it was refused, because a copy that it did not note is there: the known fault P3' GUEST_ORPHAN=yes
# But a copy like that is no excuse. When the program says something else then, or asks for more than the known fault does, it is the program.
has='The copy stays, and the program goes on from there' lacks='UNSURE large-kill becomes|BROKEN' rehearse unreadable C '^large-kill$' 10 'FAIL large-kill becomes it did not go on, and nothing shows that this is the known fault P3' GUEST_ORPHAN=yes FAKE_FAULT=unreadable
has='The copy stays, and the program goes on from there' lacks='UNSURE large-kill becomes|BROKEN' rehearse dear C '^large-kill$' 10 'FAIL large-kill becomes it did not go on, and nothing shows that this is the known fault P3' GUEST_ORPHAN=yes FAKE_FAULT=dear
# Nor when it has changed one byte of that copy, and not its size.
has='The copy stays, and the program goes on from there' lacks='UNSURE large-kill becomes|BROKEN' rehearse scratch C '^large-kill$' 10 'FAIL large-kill becomes it did not go on, and nothing shows that this is the known fault P3' GUEST_ORPHAN=yes FAKE_FAULT=scratch
# But not when something else has filled the disk after there was room.
lacks='FAIL large-100 room' rehearse taken C '^large-100$' 40 'UNSURE large-100 room something outside of the program has taken the room' FAKE_FAULT=taken
rehearse greedy C '^large-100$' 10 'FAIL large-100 room there was room, and it was refused' FAKE_FAULT=greedy
# The known fault has to be seen. And when it is, it is named.
rehearse known B '^leftover$' 0 '^    KNOWN P3 leftover '
rehearse unknown B '^leftover$' 40 'UNSURE leftover hand-refused it was not refused, so the known fault P3 is not there' FAKE_FAULT=reuse
# What a fault stops, and what goes on. Here nothing goes on that would not in Windows. The case after it is independent, and is tried.
has='STOPPED link at its first fault|ENDED path' lacks='(PASS|FAIL) link folder-works' rehearse nextgoes B '^(link|path)$' 10 'FAIL link file-refused' FAKE_FAULT=link $strict
has='SKIPPED chain-2,|SKIPPED chain-3,|SKIPPED chain-4,|BEGINS cut-01-v013' lacks='BEGINS chain-[234]' rehearse skips A '^(chain-.|cut-01-v013)$' 10 'chain-4 does not count, because it needs chain-3' \
    FAKE_FAULT=lost $strict
# Only the host finds this fault, when the machine is off.
has='ENDED chain-1|SKIPPED chain-2,|SKIPPED chain-4,' lacks='BEGINS chain-[234]' rehearse countskips A '^chain-.$' 10 'FAIL chain-1 counted' FAKE_FAULT=quiet $strict
# What a case with a fault has left on the small disk is kept, and the next one begins with an empty disk.
# And before that it is told: each file with its size and its sum, and by the host what in its stores is another.
counts='SEEN again left: // [0-9]+ things are another // ' has='SEEN again has left |files that again left on the small disk are moved to the disk OUT|ENDED room-v013|ENDED damaged' rehearse leaves B '^(again|room-v013|damaged)$' 10 'FAIL again asks-again' FAKE_FAULT=noask $strict
# A program that hangs ends its case, also where the script wanted only one word of what it says.
has='STOPPED chain-2 at its first fault|SKIPPED chain-3,|SKIPPED chain-4,' lacks='2000-01-01|FAIL' rehearse hangday A '^chain-.$' 40 'UNSURE chain-2 answers' FAKE_FAULT=hangday $strict
lacks='BEGINS' rehearse left B '^letters$' 20 'BROKEN machine data is left on the small disk' HOST_FAULT=left $strict
# What is no fault of the program is red too, and ends only its own case. One in which the machine stood still is not tried again. See STOPS.md.
has='BEGINS path|ENDED path' rehearse unsuregoes B '^(link|path)$' 40 'UNSURE link file-refused' GUEST_LINK=other $strict
has='LATE letters the machine stood still|BEGINS week|ENDED week' lacks='BEGINS letters turn 2' rehearse stillgoes B '^(letters|week)$' 30 'STOOD STILL' FAKE_FAULT=standstill $strict
has='BEGINS week' rehearse lategoes B '^(letters|week)$' 30 'LATE letters it was not done after 3 s' GUEST_CASE=3 FAKE_PAUSE=2 $strict
# The large store is looked at after a fault too, and the next case begins when it is as it was.
has='files are as they were before the fault|BEGINS large-40' rehearse nextlarge C '^large-(100|40)$' 10 'FAIL large-100 counted' FAKE_FAULT=quiet FAKE_PROVING=5 $strict
has='big.db is not what it was before the fault' lacks='BEGINS large-40' rehearse spoiledbig C '^large-(100|40)$' 10 'BROKEN machine big.db is not' FAKE_FAULT=quiet HOST_FAULT=spoiledbig $strict
has='v010.db is not what it was before the fault' lacks='BEGINS path' rehearse spoiled B '^(link|path)$' 10 'BROKEN machine v010.db is not' FAKE_FAULT=link HOST_FAULT=spoiled $strict
# This one was given to all three machines.
has='v013.update.txt is not what it was before the fault' lacks='BEGINS path' rehearse spoiledfile B '^(link|path)$' 10 'BROKEN everything v013.update.txt is not' FAKE_FAULT=link HOST_FAULT=spoiledfile $strict
lacks='BEGINS' rehearse network B '^letters$' 20 'BROKEN everything QEMU says that the guest has a network' HOST_FAULT=network $strict
lacks='BEGINS' rehearse netguest B '^letters$' 20 'BROKEN everything (the guest has found|there is) a network' GUEST_NET=yes $strict
# It looks for 2 x 30 s at a guest that stands still, but not when there is a suspicion. Then there is nothing of the second look.
none='=== [12],' lacks='BEGINS week' rehearse suspicion B '^(letters|week)$' 20 'BROKEN everything there is a network in this machine' FAKE_FAULT=standstill HOST_FAULT=suspicion LOOK=30 $strict
rehearse trial B '^letters$' 20 'BROKEN letters' HOST_FAULT=nostore

# A marked link and a marked secret in what is said, and how it ends has to be the same as without them: first the two faults without, and then all.
rehearse fault B '^letters$' 10 'FAIL letters becomes ' FAKE_FAULT=fault
rehearse notjson B '^letters$' 20 'BROKEN letters ' FAKE_FAULT=notjson
hides=guest rehearse secret-answer B '^letters$' 0 '^HELD, machine B: ' FAKE_SAYS=answer
hides=guest rehearse secret-stderr B '^letters$' 0 '^HELD, machine B: ' FAKE_SAYS=stderr
hides=guest rehearse secret-json B '^letters$' 0 '^HELD, machine B: ' FAKE_SAYS=json
hides=guest rehearse secret-fault B '^letters$' 10 'FAIL letters becomes .*an answer that is not on the list' FAKE_FAULT=fault FAKE_SAYS=fault
# A fault in the script of the guest itself, with some of the answer in the words of PowerShell.
hides=guest rehearse secret-notjson B '^letters$' 20 'BROKEN letters an answer that is not on the list.* // it is a ' FAKE_FAULT=notjson FAKE_SAYS=notjson
# On the port, but not through `Log`. The host does not show it, and goes on.
hides=host rehearse secret-serial B '^letters$' 0 '^HELD, machine B: ' HOST_FAULT=serial
# When public.py itself does not work, nothing at all is shown, and all of it stops.
hides=host lacks='.' rehearse secret-blind B '^letters$' 20 'BROKEN everything what the guest says could not be looked at' HOST_FAULT=blind $strict

# Where the guest is, when its signs end in the middle of the second case. The line has that case, and changes nothing. And when there is more in a sign
# than there has to be, nothing of it is shown.
tells='^[0-9:]{8}    the start 1, in the case week: the last sign of Windows was at [0-9:]{8}, [0-9]+ s ago, with 5012 MB free and 2 mail programs\. The host has [0-9]+ MB free$' \
    rehearse pulse-still B '^(letters|week|path)$' 30 'STOOD STILL in the start 1' FAKE_FAULT=standstill FAKE_WHERE=/week/ HOST_FAULT=pulse PULSE=2 $strict
tells='the last sign of Windows is not as it has to be' hides=host rehearse pulse-secret B '^letters$' 0 '^HELD, machine B: ' HOST_FAULT=pulsesecret PULSE=1

# The word for all three machines, with results that are written by hand. whole CODE REASON ENDED A B C: `none` is a machine that gave nothing.
whole() {
    local want=$1 reason=$2 ended=$3 m code=0; shift 3
    case "$only" in all|half2|faults|whole) ;; *) return 0 ;; esac
    rm -rf "$work/whole"; mkdir "$work/whole"
    for m in A B C; do
        if [ "$1" != none ]; then mkdir "$work/whole/results-$m"; printf 'something before\n%s\n' "$1" > "$work/whole/results-$m/verdict.txt"; fi; shift
    done
    python3 -I "$here/result.py" "$work/whole" "$ended" ${took-200} > "$work/whole.txt" || code=$?
    if [ $code != "$want" ] || ! tail -n 1 "$work/whole.txt" | grep -qE "$reason" || { [ "$want" != 0 ] && grep -q '^GREEN' "$work/whole.txt"; }; then
        wrong=$((wrong + 1)); echo "WRONG whole: it ended with $code and not $want, or did not say: $reason"; cat "$work/whole.txt"
    else echo "right whole: $code, $(tail -n 1 "$work/whole.txt")"; fi
}
a="HELD, machine A: x"; b="HELD, machine B: x"; c="HELD, machine C: x"
whole 0 '^GREEN: ' success "$a" "$b" "$c"
whole 1 '^RED: 2 of 3 ' success "$a" none "$c"
whole 1 '^RED: 2 of 3 ' failure "$a" "$b" "RED, 40: machine C was not finished, so nothing is known"
whole 1 '^RED: 2 of 3 ' success "$a" "$a" "$c"
# All of them held, but a job did not end well, as when something was published meanwhile.
whole 1 '^RED: 3 of 3 .*failure' failure "$a" "$b" "$c"
whole 1 '^RED: 3 of 3 .*cancelled' cancelled "$a" "$b" "$c"
# Longer than 6 hours is red too, and so is it when nobody knows.
took=360 whole 0 '^GREEN: ' success "$a" "$b" "$c"
took=361 whole 1 '^RED: .* took 361' success "$a" "$b" "$c"
took= whole 1 '^RED: .* nobody knows' success "$a" "$b" "$c"
# How long a machine gets: clock WANT BEGAN NOW. `no` is that it may not begin.
clock() {
    case "$only" in all|half2|faults|clock) ;; *) return 0 ;; esac
    local got; got=$("$here/clock.sh" "$2" "$3" 2>/dev/null) || got=no
    if [ "$got" = "$1" ]; then echo "right clock: $got"; else wrong=$((wrong + 1)); echo "WRONG clock: $got and not $1, for $2 and $3"; fi
}
t=1800000000
clock 272 $t $t; clock 272 $t $((t + 57 * 60)); clock 271 $t $((t + 57 * 60 + 1)); clock 60 $t $((t + 269 * 60)); clock no $t $((t + 269 * 60 + 1))
clock no $t $((t - 1)); clock no "" $t; clock no 0 $t; clock no "$t;ls" $t
# What the workflow does when a machine is ended because of another one: it tells only the first process. SIGNAL is what comes to that one. With
# KILL it can pass nothing on, and then the step after it has to find the machine.
outside() {
    case "$only" in all|half2|faults|outside) ;; *) return 0 ;; esac
    local at="$work/outside" first pid run k said=; rm -rf "$at"; cp -r "$base" "$at"; grep -E '^B +letters ' "$here/cases.txt" > "$at/files/cases.txt"
    env REHEARSAL="$here/rehearse/host.sh" PAUSE=0.2 HOST_FAULT=endless "$here/try.sh" "$at" B 5 > "$at.txt" 2>&1 & first=$!
    for k in $(seq 300); do [ ! -s "$at/machine.pid" ] || ! grep -q ' BEGINS ' "$at/out/lines.txt" || break; sleep 0.2; done
    pid=$(cat "$at/machine.pid" 2>/dev/null || true); run=$(cat "$at/run.pid" 2>/dev/null || true)
    if [ -z "$pid" ] || ! pgrep -g "$pid" > /dev/null; then said="the machine was never on"; fi
    kill -s "$1" "$first"; k=0; wait "$first" 2>/dev/null || k=$?
    if [ "$1" = KILL ]; then
        if ! pgrep -g "${pid:-1}" > /dev/null; then said="${said:-the machine was off by itself, so this shows nothing}"; fi
        REHEARSAL=yes "$here/try.sh" off "$at" || said="${said:-off did not turn it off}"
    fi
    sleep 0.5
    if [ $k = 0 ]; then said="${said:-it ended with 0}"; fi
    if pgrep -g "${pid:-1}" > /dev/null; then said="${said:-the machine still runs}"; kill -9 -- "-$pid" 2>/dev/null || true; fi
    if pgrep -g "${run:-1}" > /dev/null; then said="${said:-something of run.sh still runs}"; kill -9 -- "-$run" 2>/dev/null || true; fi
    if grep -qE '^(HELD|GREEN)' "$at/out/verdict.txt"; then said="${said:-it says that it held}"; fi
    if [ -n "$said" ]; then wrong=$((wrong + 1)); echo "WRONG outside $1: $said. See $at.txt"; else echo "right outside $1: $k, and nothing runs any more"; rm -rf "$at"; fi
}
outside TERM; outside HUP; outside KILL
# What the end of run.sh means for the step: step CODE BREACH CASE [NAME=VALUE...].
step() {
    local want=$1 breach=$2 name=$3 at code=0 got; shift 3
    case "$only" in all|half2|faults|step) ;; *) return 0 ;; esac
    at="$work/step-$name"; rm -rf "$at"; cp -r "$base" "$at"; grep -E "^B +$name " "$here/cases.txt" > "$at/files/cases.txt"
    env REHEARSAL="$here/rehearse/host.sh" PAUSE=0.2 LOOK=1 STILL=20 GITHUB_OUTPUT="$at/output" "$@" "$here/try.sh" "$at" B 20 > "$at.txt" 2>&1 || code=$?
    got=$(cat "$at/output" 2>/dev/null || true)
    if [ $code = "$want" ] && [ "$got" = "$breach" ]; then echo "right step $name: $code ${got:-and nothing more}"; rm -rf "$at"
    else wrong=$((wrong + 1)); echo "WRONG step $name: $code and not $want, with '$got' and not '$breach'. See $at.txt"; fi
}
step 0 "" letters; step 0 "" link FAKE_FAULT=link; step 0 "" letters HOST_FAULT=left; step 1 breach=yes letters HOST_FAULT=network; step 0 "" letters GUEST_CASE=3 FAKE_PAUSE=2; step 1 breach=yes damaged HOST_FAULT=gone
if [ $wrong -gt 0 ]; then echo "The rehearsal is RED: $wrong went another way than they had to"; exit 1; fi
echo "The rehearsal is GREEN"
