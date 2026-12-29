#!/usr/bin/env bash
# Disks for the guest, in files: GPT with one partition for data from 1 MiB, as Windows makes them itself.
#   scripts/windows-guest/disk.sh make FILE SIZE LABEL [exfat]   makes one with NTFS or exFAT, and writes over FILE
#   scripts/windows-guest/disk.sh open FILE FOLDER               to put something in one with NTFS, or to read it
#   scripts/windows-guest/disk.sh close FILE FOLDER
# These need sudo. The two parts of `make` can be tried without it, and rehearse-real.sh does that:
#   scripts/windows-guest/disk.sh layout FILE SIZE               only the partition, with nothing in it
#   scripts/windows-guest/disk.sh plain FILE SIZE LABEL [exfat]  the same NTFS or exFAT, in a file without partitions
set -euo pipefail
# Everybody can read the log, so what the tools write is shown to nobody.
if [ -z "${DISK_QUIET:-}" ]; then
    code=0; DISK_QUIET=yes "$BASH" "$0" "$@" > /dev/null 2>&1 || code=$?
    [ $code = 0 ] || echo "disk: this did not work, and ended with $code" >&2
    exit $code
fi
file="$(readlink -f "$2")"

layout() {
    truncate -s 0 "$file"; truncate -s "$1" "$file"
    printf 'label: gpt\nstart=2048, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7\n' | sfdisk -q "$file"
}
# $1 is where, $2 the label and $3 the kind. What comes after that is put before the command. A file that is no device has to be forced.
fill() {
    local at=$1 label=$2 kind=$3 force=(); shift 3; [ -b "$at" ] || force=(-F)
    if [ "$kind" = exfat ]; then "$@" mkfs.exfat -L "$label" "$at" > /dev/null; else "$@" mkfs.ntfs -q -Q ${force[@]+"${force[@]}"} -p 2048 -H 255 -S 63 -L "$label" "$at"; fi
}
# Connects the file, and gives the name of its partition when the system has made that.
attach() {
    local loop
    loop="$(sudo losetup -fP --show "$file")"
    for _ in $(seq 50); do [ ! -b "${loop}p1" ] || { echo "${loop}p1"; return; }; sleep 0.2; done
    echo "disk: ${loop}p1 did not come" >&2; return 1
}
detach() { sync; sudo losetup -n -O NAME -j "$file" | while read -r loop; do sudo losetup -d "$loop"; done; }

case "$1" in
    make)
        layout "$3"
        trap detach EXIT
        part="$(attach)"
        fill "$part" "$4" "${5:-ntfs}" sudo ;;
    layout) layout "$3" ;;
    plain) truncate -s 0 "$file"; truncate -s "$3" "$file"; fill "$file" "$4" "${5:-ntfs}" env ;;
    open)
        part="$(attach)" || { detach; exit 1; }
        sudo mount -t ntfs-3g -o "uid=$(id -u),gid=$(id -g),umask=077,allow_other" "$part" "$3" || { detach; exit 1; } ;;
    close) sudo umount "$3"; detach ;;
    *) echo "disk: make, open, close, layout or plain" >&2; exit 2 ;;
esac
