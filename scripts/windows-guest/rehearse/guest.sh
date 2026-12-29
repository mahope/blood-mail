#!/usr/bin/env bash
# What guest.ps1 says to the host, without PowerShell and without any program: for stops.sh. It goes through files/cases.txt as that does, and each case
# only waits a moment. STOPS says what goes wrong, as CASE:WORD with a space between more of them:
#   FAIL UNSURE BROKEN LATE   the case says this, as when something was wrong in it
#   stands                    nothing comes any more in the middle of the case, also no sign of life. The host starts the machine again
#   cutoff                    the machine is off in the middle of the case, and nobody asked for it
#   network everything sums   said in place of the case, as when the guest has a network, when two cases are not apart, or a file is another than before
#   unknown                   a line that has none of the words that the host knows
set -uo pipefail
say() { echo "$(date +%T) $*" >> "$GUEST_SERIAL"; }
( while :; do echo "$(date +%T) alive, 5000 MB free, mail: 0" >> "$GUEST_BEAT"; sleep 0.5; done ) & beat=$!
off() { kill "$beat" 2>/dev/null; exit; }
mapfile -t cases < <(grep -E '^[ABC] ' files/cases.txt)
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
        everything) say "BROKEN everything 2 programs of ours still run between two cases"; off ;;
        sums) say "BROKEN everything v013.db is not what it was before the fault"; off ;;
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
