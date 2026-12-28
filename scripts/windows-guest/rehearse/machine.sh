#!/usr/bin/env bash
# One start of the machine of the rehearsal, from being turned on until it is off. It leads a group of processes, so that all of it can be cut off.
while :; do
    rm -f again
    # What another program held is not held any more when the machine was off.
    find home disks -name '*.held' -delete
    pwsh -NoProfile -NonInteractive -File files/guest.ps1
    [ -e again ] || break
done
