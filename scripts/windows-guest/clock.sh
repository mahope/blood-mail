#!/usr/bin/env bash
# Says how many minutes run.sh may take on this machine, so that the whole trial is over 6 hours after it began, also when a machine had to wait
# for its turn: clock.sh BEGAN [NOW], both in seconds since 1970. It fails when too little is left for a start of Windows to mean something.
#
# The machines have to be done 350 minutes after the trial began. Then 10 are left for the two jobs that look at what came of it. After the limit
# of run.sh come at most 14 minutes until its step is over, with a look at the screen and with turning the machine off, and 7 to see that it is off and to keep the results.
# So 350 - 14 - 7 = 329. What is done before this takes at most 48, so a machine that began at once has all of its 272.
set -euo pipefail
began="${1:-}"; now="${2:-$(date +%s)}"
[[ "$began" =~ ^[0-9]{10}$ && "$now" =~ ^[0-9]{10}$ ]] || { echo "clock.sh: nobody said when the trial began" >&2; exit 1; }
[ "$now" -ge "$began" ] || { echo "clock.sh: the trial began after now" >&2; exit 1; }
left=$((329 - (now - began + 59) / 60)); if [ $left -gt 272 ]; then left=272; fi
[ $left -ge 60 ] || { echo "clock.sh: only $left minutes are left of the time for the whole trial" >&2; exit 1; }
echo "$left"
