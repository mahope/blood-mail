#!/usr/bin/env bash
# Tries what the trial does on the host, with the real programs for Linux and without Windows: stores.sh, queued.py, letters.py, count.py, and what
# disk.sh can do without root. rehearse.sh has programs that only look like ours, so it cannot see whether these understand a real store.
#   scripts/windows-guest/rehearse-real.sh WORK MAIL-0.1.0 MAIL-0.1.1 MAIL-0.1.2 MAIL-0.1.3 MAIL-0.1.6 [UPDATE.TXT]
# WORK is a new or empty folder. Each MAIL is the program itself. UPDATE.TXT is the signed text of exactly that 0.1.6. When the programs were
# built with the keys for tests, it is signed with those. Without it, only the update by hand is tried.
# The large store is a small one, unless FULL=yes: then it is the one of 7.4 GB, and WORK needs 40 GB. Otherwise about 6 GB.
# After a fault it goes on with all that does not need what was wrong, so one time shows as many of them as it can.
# It ends with 0 when all of it held, 1 when something was wrong, and 3 when nothing was wrong but UPDATE.TXT was not given.
# It needs Python 3.9, jq, sfdisk and blkid. It uses no network, no root and no virtual machine.
set -euo pipefail
export PATH="$PATH:/usr/sbin:/sbin"
here="$(cd "$(dirname "$0")" && pwd)"
[ $# = 6 ] || [ $# = 7 ] || { sed -n '4,10s/^# \{0,1\}//p' "$0" >&2; exit 2; }
for x in python3 jq sfdisk blkid sha256sum; do command -v $x > /dev/null || { echo "rehearse-real.sh: $x is not here" >&2; exit 2; }; done
umask 077; mkdir -p "$1"; work="$(cd "$1" && pwd)"
[ -z "$(ls -A "$work")" ] || { echo "rehearse-real.sh: $work is not empty" >&2; exit 2; }
for f in "${@:2}"; do [ -f "$f" ] || { echo "rehearse-real.sh: $f is not a file" >&2; exit 2; }; done
update=; [ $# = 6 ] || update="$(readlink -f "$7")"

# The programs find nothing of whoever runs this, and nobody is asked for a newer version.
mkdir "$work/home" "$work/run"
export HOME="$work/home" XDG_CONFIG_HOME="$work/home/config" XDG_STATE_HOME="$work/home/state" XDG_DATA_HOME="$work/home/data" MAIL_UPDATE_FROM="http://127.0.0.1:9/update.txt"
versions=(0.1.0 0.1.1 0.1.2 0.1.3 0.1.6); n=0
for f in "${@:2:5}"; do
    v="${versions[$n]}"; to="$work/run/v${v//./}"; n=$((n + 1)); mkdir "$to"; cp "$f" "$to/mail"; chmod 700 "$to/mail"
    # What a release has beside the program, when it is there.
    for x in mail-app LICENSE.txt fonts; do if [ -e "$(dirname "$f")/$x" ]; then cp -r "$(dirname "$f")/$x" "$to/"; fi; done
    said="$("$to/mail" version)"; case "$said" in *"$v"*) ;; *) echo "WRONG the program that was given for $v says: $said"; exit 1 ;; esac
done
if [ -n "$update" ]; then cp "$update" "$work/run/v016/update.txt"; fi

wrong=0; untried=()
right() { echo "ok    $*"; }
bad() { echo "WRONG $*"; wrong=$((wrong + 1)); }

echo "=== The stores, from $(date +%T)"
if [ "${FULL:-}" = yes ]; then ORDINARY=20000 LARGE=815; else ORDINARY="${ORDINARY:-300}" LARGE="${LARGE:-5}"; fi
export ORDINARY LARGE
# One part after the other, so that a fault in one does not hide those in the others. The workflow makes all of them with the same functions.
for part in v010 v011 v012 v013 big; do
    if [ $part = big ] && [ ! -e "$work/files/v013.db" ]; then untried+=("the large store: it is made from that of 0.1.3, which could not be made"); continue; fi
    if "$here/stores.sh" "$work" $part > "$work/stores-$part.txt" 2>&1; then right "stores.sh made $part"; else
        bad "stores.sh ended with a fault in $part, so nothing is tried with it:"; tail -n 20 "$work/stores-$part.txt" | cut -c1-300
        # What is half done is not tried.
        rm -rf "$work/files/$part"* "$work/known/$part"* "$work/lin"; [ $part != big ] || rm -f "$work/big.db"; [ $part != v013 ] || rm -f "$work/files/leaves.txt"
    fi
done

echo "=== The disks, without root"
# The sizes are those of run.sh and the workflow. The files take no room before something is in them.
for size in 60G 512M 27G 9G; do
    f="$work/disk.img"
    if "$here/disk.sh" layout "$f" $size && sfdisk -J "$f" | jq -e --argjson all $(($(stat -c %s "$f") / 512)) '.partitiontable | .label == "gpt" and (.partitions | length) == 1 and (.partitions[0] | .start == 2048 and .type == "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7" and .start + .size < $all and .size > $all * 0.98)' > /dev/null
    then right "disk.sh layout, $size: one partition for data from 1 MiB to the end"; else bad "disk.sh layout, $size"; fi
    rm -f "$f"
done
is() { blkid -p -o export "$1" | grep -qx "TYPE=$2" && blkid -p -o export "$1" | grep -qx "LABEL=$3"; }
for kind in ntfs exfat; do
    if ! command -v mkfs.$kind > /dev/null; then untried+=("disk.sh plain with $kind: mkfs.$kind is not here"); continue; fi
    if "$here/disk.sh" plain "$work/disk.img" 512M "${kind^^}" $kind && is "$work/disk.img" $kind "${kind^^}"; then right "disk.sh plain: $kind with its label"; else bad "disk.sh plain with $kind"; fi
    rm -f "$work/disk.img"
done
if command -v mkfs.fat > /dev/null; then
    truncate -s 2000M "$work/disk.img"
    if mkfs.fat -F 32 -n FIRE "$work/disk.img" > /dev/null && is "$work/disk.img" vfat FIRE; then right "the stick: FAT with its label"; else bad "the stick"; fi
    rm -f "$work/disk.img"
else untried+=("the stick with FAT: mkfs.fat is not here"); fi
echo "      files/ takes $(du -sm "$work/files" | cut -f1) MB of the 2000 MB of the stick, and the programs for Windows come besides"

echo "=== The count, before and after a real update"
code=0; python3 -I "$here/rehearse/real.py" "$work" "$here/count.py" $((ORDINARY + LARGE + 3)) || code=$?
[ $code = 0 ] || bad "the count or the update"

[ -n "$update" ] || untried+=("the update by the installed version, two starts that fail, and going back to the copy: UPDATE.TXT was not given")
echo "=== NOT TRIED here"
for x in ${untried[@]+"${untried[@]}"} \
    "too little room, also when it is asked for again after the version before was used in between: a disk that is that small needs root. The case \`again\` of machine B tries it" \
    "disk.sh make, open and close: losetup, a partition as a device, mkfs on it, and mount with ntfs-3g and allow_other. They need root" \
    "the loop mount of the stick, and fsck.fat on it. They need root" \
    "run.sh with QEMU: KVM, the firmware, qemu-img, the installation, the serial ports, what is said of the screen, the limit of the disk, and being cut off" \
    "everything in Windows: setup.ps1, disks.ps1, Autounattend.xml, icacls, files that are held, mail.exe and mail-app.exe" \
    "whether Windows and Linux agree about a NTFS that the other has written" \
    "the workflow: what it fetches, the draft and its sums, and what it keeps"; do echo "      $x"; done
if [ $wrong -gt 0 ]; then echo "This rehearsal is RED: $wrong things were wrong. See $work"; exit 1; fi
if [ -z "$update" ]; then echo "Nothing was wrong, but not all of it was tried"; exit 3; fi
echo "This rehearsal is GREEN"
