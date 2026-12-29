#!/usr/bin/env bash
# What guest.ps1 says to the host, without PowerShell and without any program: for stops.sh. It goes through files/cases.txt as that does, and each case
# only waits a moment. STOPS says what goes wrong, as CASE:WORD with a space between more of them:
#   FAIL UNSURE BROKEN LATE   the case says this, as when something was wrong in it
#   stands                    nothing comes any more in the middle of the case, also no sign of life. The host starts the machine again
#   cutoff                    the machine is off in the middle of the case, and nobody asked for it
#   network sums              said in place of the case, and wrong for all machines: the guest has a network, or a file that all of them have is another than before
#   programs stores           the same, and wrong for this machine alone: two cases are not apart, or a store that was made here is another than before
#   unknown                   a line that has none of the words that the host knows
# LOOKS is the same for the start after all cases, for what is only looked at: `sums`, or nothing for one in which all is well.
# SILENT has the numbers of the starts in which Windows is there, and no case is begun.
set -uo pipefail
say() { echo "$(date +%T) $*" >> "$GUEST_SERIAL"; }
( while :; do echo "$(date +%T) alive, 5000 MB free, mail: 0" >> "$GUEST_BEAT"; sleep 0.5; done ) & beat=$!
off() { kill "$beat" 2>/dev/null; exit; }
echo x >> home/starts; if [[ " ${SILENT:-} " == *" $(wc -l < home/starts) "* ]]; then sleep 1; off; fi
mapfile -t cases < <(grep -E '^[ABC] ' files/cases.txt | grep -v ' look$')
if grep -q ' look$' files/cases.txt && [ "$(cat home/turn-* 2>/dev/null | grep -c '^9$')" = ${#cases[@]} ]; then
    say "ALL CASES DONE"; sleep 1; if [ "${LOOKS:-}" = sums ]; then say "BROKEN everything v013.update.txt is not what it was before the fault"; else say "SEEN only looked at: ENDED owners"; fi; off
fi
for i in "${!cases[@]}"; do
    read -r _ name _ flags points <<< "${cases[$i]}"; mark="home/turn-$name"; next=nothing
    [ -e "$mark" ] && [ "$(cat "$mark")" = 9 ] && continue
    if [ $((i + 1)) -lt ${#cases[@]} ]; then next=$(cut -d' ' -f2 <<< "$(tr -s ' ' <<< "${cases[$((i + 1))]}")"); fi
    over() { echo 9 > "$mark"; if [ "$1" = fault ]; then touch "home/fault-$name"; fi; if [ "$next" != nothing ] && { [ "$1" = fault ] || [[ ",$flags," == *,off,* ]]; }; then say "NEXT $next"; off; fi; }
    need=$(tr , '\n' <<< "$flags" | sed -n 's/^needs://p')
    if [ -n "$need" ] && { [ -e "home/fault-$need" ] || grep -qsx "$need" files/failed.txt; }; then say "SKIPPED $name, because it needs $need, and that did not hold"; touch "home/fault-$name"; echo 9 > "$mark"; continue; fi
    if [ -e "$mark" ]; then say "LATE $name the machine stood still or was cut off in it 1 times, so it is not tried again"; over fault; continue; fi
    what=$(tr ' ' '\n' <<< "${STOPS:-}" | sed -n "s/^$name://p")
    case "$what" in
        network) say "BROKEN everything there is a network in this machine, so nothing is tried"; off ;;
        sums) say "BROKEN everything v013.update.txt is not what it was before the fault"; off ;;
        programs) say "BROKEN machine 2 programs of ours still run between two cases"; off ;;
        stores) say "BROKEN machine v013.db is not what it was before the fault"; off ;;
    esac
    echo 1 > "$mark"; say "BEGINS $name turn 1"; sleep "${EACH:-1}"
    case "$what" in
        FAIL|UNSURE) say "$what $name names it has:"; say "STOPPED $name at its first fault"; over fault ;;
        BROKEN) say "BROKEN $name there is a second copy that this trial did not cause:"; over fault ;;
        LATE) say "LATE $name it was not done after 3 s, and was ended"; over fault ;;
        stands) kill "$beat"; sleep 3600 ;;
        cutoff) kill "$beat"; exit ;;
        *) for p in $points; do say "PASS $name $p, 1 times"; done; say "ENDED $name"; over good ;;
    esac
done
say "ALL CASES DONE"; off
