#!/usr/bin/env bash
# One start of the machine of the rehearsal, from being turned on until it is off. It leads a group of processes, so that all of it can be cut off.
# Something in the guest writes on the port by itself, and not through `Log`: a whole line, one with a time, and one that is broken off.
if [ "${HOST_FAULT:-}" = serial ]; then
    mark="https://files.example.test/draft?sig=MARKED-LINK&token=MARKED-SECRET"
    ( for _ in 1 2 3; do sleep 1; printf '%s\n' "$mark" "$(date +%T) SEEN $mark" "$(date +%T) BEGINS $mark" >> "$GUEST_SERIAL"; done; touch home/marked ) > /dev/null 2>&1 &
fi
while :; do
    rm -f again
    # Signs of life as Windows gives them, with the memory and the programs, which beat.ps1 does not say here. With `pulsesecret` more stands behind them.
    if [[ "${HOST_FAULT:-}" == pulse* ]]; then
        beat="${signs:=$GUEST_BEAT}"; export GUEST_BEAT="$PWD/beat-other.txt"; more=; if [ "$HOST_FAULT" = pulsesecret ]; then more=" https://files.example.test/draft?sig=MARKED-LINK&token=MARKED-SECRET"; touch home/marked; fi
        ( while :; do echo "$(date +%T) alive, 5012 MB free, mail: 2$more" >> "$beat"; sleep 1; done ) > /dev/null 2>&1 & sign=$!
    fi
    # What another program held is not held any more when the machine was off.
    find home disks -name '*.held' -delete
    # What it writes here is the screen. go.cmd keeps the errors away from that too.
    if [ -n "${GUEST_BASH:-}" ]; then bash "$GUEST_BASH"; else pwsh -NoProfile -NonInteractive -File files/guest.ps1; fi
    if [ -n "${sign:-}" ]; then kill "$sign" 2>/dev/null; fi
    [ -e again ] || break
done
if [ "${HOST_FAULT:-}" = serial ]; then wait; printf '%s' "$mark" >> "$GUEST_SERIAL"; fi
# With this fault the guest has done all of it, and its beat goes on, but the machine is never off.
while [ "${HOST_FAULT:-}" = endless ]; do echo "$(date +%T) alive, and not off" >> "$GUEST_BEAT"; sleep 1; done
