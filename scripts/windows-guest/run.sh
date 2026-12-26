#!/usr/bin/env bash
# Installs a clean Windows in a virtual machine without a network, and tries there how an installed program becomes a new version and
# goes back. The machine is turned off between the parts. Only for a disposable computer with KVM, such as a runner of GitHub.
#   scripts/windows-guest/run.sh WORK [parts|large]
# `large` takes a store of 7.5 GB on a disk that gives 100 MB a second, and then 40 MB, as old hard disks do. It needs WORK/big.img.
# WORK/files has v010 to v014, vc and v013.update.txt. WORK/win.iso is the evaluation of Windows 11. The results come in WORK/out.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
what="${2:-parts}"
cd "$1"
mkdir -p out usb
cp "$here"/*.ps1 "$here/go.cmd" "$here/Autounattend.xml" files/
if [ "$what" = large ]; then echo large > files/large.txt; fi
truncate -s 900M fire.img; mkfs.fat -F 32 -n FIRE fire.img >/dev/null
sudo mount -o loop,uid="$(id -u)" fire.img usb; cp -r files/* usb/; sudo umount usb
# A small disk, for the store that has no room for a copy of itself.
truncate -s 256M small.img; mkfs.ntfs -F -Q -L SMALL small.img >/dev/null
qemu-img create -q -f qcow2 hd.qcow2 60G
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
mon() { printf "%s\n" "$1" | nc -U -N -w 2 mon.sock >/dev/null 2>&1 || true; }
picture() { mon "screendump $PWD/s.ppm"; sleep 1; [ -s s.ppm ] && convert s.ppm "out/$1.png" || true; }

# Starts the machine, and waits until it turns itself off. $1 is a name, $2 for how many minutes at most, and what is left is for QEMU.
turn() {
    local name=$1 most=$2; shift 2
    rm -f mon.sock
    qemu-system-x86_64 -name guest -M q35 -accel kvm -cpu host -smp 4 -m 8192 -nic none \
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd \
        -device qemu-xhci -device usb-kbd -device usb-tablet -rtc base=localtime \
        -drive if=none,id=hd,file=hd.qcow2,format=qcow2 -device nvme,serial=guest,drive=hd,bootindex=1 \
        -drive if=none,id=s,file=small.img,format=raw -device ide-hd,drive=s,bus=ide.1 \
        -drive if=none,id=t,file=fire.img,format=raw -device usb-storage,drive=t,removable=on \
        -display none -monitor unix:mon.sock,server,nowait "$@" > "out/qemu-$name.log" 2>&1 &
    local pid=$! start=$SECONDS
    # The disk is empty the first time, and then the installation asks for a key.
    if [ "$name" = install ]; then for _ in $(seq 25); do sleep 1; mon "sendkey ret"; done; fi
    while kill -0 $pid 2>/dev/null; do
        if [ $((SECONDS - start)) -gt $((most * 60)) ]; then picture "$name-stuck"; echo "$name: still on after $most minutes" >&2; mon quit; sleep 5; kill $pid 2>/dev/null || true; wait $pid || true; results; return 1; fi
        sleep 10; picture "$name"
    done
    wait $pid || { cat "out/qemu-$name.log"; return 1; }
    echo "$name: off after $((SECONDS - start)) s"
    results
}
results() { sudo mount -o loop,ro fire.img usb; cp usb/*.txt out/ 2>/dev/null || true; sudo umount usb; }

turn install 60 -drive if=none,id=cd,file=win.iso,media=cdrom,readonly=on -device ide-cd,drive=cd,bus=ide.0,bootindex=2
cat out/setup.txt; rm win.iso
if [ "$what" = parts ]; then
    turn update 40; cat out/result-update.txt
    for part in 1 2 3 4 5; do turn "old-$part" 40; done
    cat out/result-old.txt
    for part in 1 2 3 4 5; do grep -q "DONE PART $part, 0 failed" out/result-old.txt; done
    grep -q "ALL PARTS DONE" out/result-old.txt && grep -q "^[0-9:]* DONE, 0 failed" out/result-update.txt && ! grep -hE "RESULT (FAILED|UNDECIDED)" out/result-*.txt
else
    truncate -s 27G slow.img; mkfs.ntfs -F -Q -L SLOW slow.img > /dev/null
    part=0
    for speed in 200 100 40; do
        part=$((part + 1))
        turn "large-$part" 80 -drive if=none,id=b,file=big.img,format=raw -device nvme,serial=big,drive=b \
            -drive "if=none,id=l,file=slow.img,format=raw,cache=none,throttling.bps-total=$((speed * 1000000))" -device nvme,serial=slow,drive=l
        cat out/result-large.txt
    done
    for part in 1 2 3; do grep -q "DONE PART $part, 0 failed" out/result-large.txt; done
    grep -q "ALL PARTS DONE" out/result-large.txt && ! grep -hE "RESULT (FAILED|UNDECIDED)" out/result-large.txt
fi
