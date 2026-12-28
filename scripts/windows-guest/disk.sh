#!/usr/bin/env bash
# Disks for the guest, in files: GPT with one partition for data from 1 MiB, as Windows makes them itself.
#   scripts/windows-guest/disk.sh make FILE SIZE LABEL [exfat]   makes one with NTFS or exFAT, and writes over FILE
#   scripts/windows-guest/disk.sh open FILE FOLDER               to put something in one with NTFS, or to read it
#   scripts/windows-guest/disk.sh close FILE FOLDER
set -euo pipefail
file="$(readlink -f "$2")"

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
        truncate -s 0 "$file"; truncate -s "$3" "$file"
        printf 'label: gpt\nstart=2048, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7\n' | sfdisk -q "$file"
        trap detach EXIT
        part="$(attach)"
        if [ "${5:-ntfs}" = exfat ]; then sudo mkfs.exfat -L "$4" "$part" > /dev/null; else sudo mkfs.ntfs -q -Q -p 2048 -H 255 -S 63 -L "$4" "$part"; fi ;;
    open)
        part="$(attach)" || { detach; exit 1; }
        sudo mount -t ntfs-3g -o "uid=$(id -u),gid=$(id -g),umask=077,allow_other" "$part" "$3" || { detach; exit 1; } ;;
    close) sudo umount "$3"; detach ;;
    *) echo "disk: make, open or close" >&2; exit 2 ;;
esac
