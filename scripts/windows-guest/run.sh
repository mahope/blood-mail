#!/usr/bin/env bash
# Installs a clean Windows in a virtual machine without a network, and tries there how an installed program becomes a new version and
# goes back. The machine is turned off between the parts. Only for a disposable computer with KVM, such as a runner of GitHub.
#   scripts/windows-guest/run.sh WORK [chain|parts|large|lost] [MINUTES]
# After MINUTES the machine is turned off, and what was reached is told.
# `chain` is only the way from 0.1.3 to 0.1.4, back and forward again.
# `large` takes a store of 7.5 GB on a disk that gives 100 MB a second, and then 40 MB, as old hard disks do. It needs WORK/big.img.
# `lost` is only the trials that fail while the store is held or cannot be read. A machine that stands still in them is looked at, and started again.
# WORK/files has v010 to v014, vc and v013.update.txt. WORK/win.iso is the evaluation of Windows 11. The results come in WORK/out.
#
# Each script in the guest has a time of its own, and says what it did not reach. Here it gets 12 minutes more, for Windows to start and end.
# In minutes, `chain` can take 40 + 42 = 82, `parts` 40 + 42 + 3 * 32 + 57 + 37 = 272, `large` 40 + 52 + 72 + 102 = 266, and `lost` 40 + 75 = 115. It is far less when all goes well, so the workflow gives less, as MINUTES.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
what="${2:-parts}"; end=$((SECONDS + ${3:-600} * 60))
cd "$1"
mkdir -p out usb
cp "$here"/*.ps1 "$here/go.cmd" "$here/Autounattend.xml" files/
case "$what" in chain|parts) ;; large|lost) echo "$what" > "files/$what.txt" ;; *) echo "run.sh: chain, parts, large or lost" >&2; exit 2 ;; esac
truncate -s 900M fire.img; mkfs.fat -F 32 -n FIRE fire.img >/dev/null
sudo mount -o loop,uid="$(id -u)" fire.img usb; cp -r files/* usb/; sudo umount usb
# It takes no room before it is used. Windows 11 asks for a disk of 64 GB.
qemu-img create -q -f qcow2 hd.qcow2 80G
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
mon() { printf "%s\n" "$1" | nc -U -N -w 2 mon.sock >/dev/null 2>&1 || true; }
# Only text. The firmware writes to the first serial port too, with signs that move a cursor.
plain() { tr -cd '\11\12\40-\176'; }
# What QEMU answers to $1. It answers also when the guest stands still.
ask() { printf '%s\n' "$1" | timeout 10 nc -U -N -w 3 mon.sock 2>/dev/null | tr -d '\r' || true; }
# What can be seen from the outside of a guest that says nothing any more: twice, so that it shows whether its processors still move.
look_at() {
    picture "$1"
    {
        for n in 1 2; do
            echo "=== $n, $(date +%T)"; ask "info status"; ask "info cpus"; ask "info registers -a" | grep -E "^CPU#|RIP=|HLT="; ask "info blockstats"; ask "info pic" | head -40
            echo "--- the threads of QEMU"; top -b -H -n 1 -p "$2" | head -30
            sleep 20
        done
        echo "--- the host"; uptime; free -m; df -h / /mnt; sudo dmesg -T | tail -40 || true
        grep -s . /proc/pressure/* || true
        for f in exits halt_exits irq_injections nmi_injections hypercalls; do echo "$f $(sudo cat "/sys/kernel/debug/kvm/$f" 2>/dev/null || echo unknown)"; done
    } > "out/$1.txt" 2>&1 || true
}
# How much was read from the disc, in MB. Nothing when QEMU does not say.
read_from_disc() { printf 'info blockstats\n' | nc -U -N -w 2 mon.sock 2>/dev/null | tr -d '\r' | sed -n 's/^cd[ :].*rd_bytes=\([0-9]*\)[0-9]\{6\} .*/\1/p' | head -1 || true; }
picture() { mon "screendump $PWD/s.ppm"; sleep 1; [ -s s.ppm ] && convert s.ppm "out/$1.png" || true; }

# The last that is said, also when it ends early. What could not be tried is not hidden, and does not hide what went wrong.
summary() {
    # Before the end the lines are not in one file yet.
    if [ -s out/serial.txt ] && [ ! -e out/result-both.txt ]; then cp out/serial.txt out/result-serial.txt; fi
    if [ -s out/stood-still.txt ]; then echo "--- The machine did not go on by itself"; cat out/stood-still.txt; fi
    echo "--- What went wrong, or was not decided"
    grep -hE -A1 "RESULT (FAILED|UNDECIDED)" out/result-*.txt 2>/dev/null || echo "Nothing that was written down"
    echo "--- What was NOT TRIED, and is not known"
    grep -hE "RESULT NOT TRIED|NOT COVERED|RISK SEEN" out/result-*.txt 2>/dev/null || echo "Nothing that was written down"
}
trap summary EXIT

# Starts the machine, and waits until it turns itself off. $1 is a name, $2 for how many minutes at most, and what is left is for QEMU.
# The disks for the stores are not here: Autounattend.xml installs on disk 0, and that has to be the one of Windows.
turn() {
    local name=$1 most=$2 why=; shift 2
    rm -f mon.sock
    qemu-system-x86_64 -name guest -M q35 -accel kvm -cpu host -smp 4 -m 8192 -nic none \
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd \
        -device qemu-xhci -device usb-kbd -device usb-tablet -rtc base=localtime \
        -drive if=none,id=hd,file=hd.qcow2,format=qcow2 -device nvme,serial=guest,drive=hd,bootindex=1 \
        -drive if=none,id=t,file=fire.img,format=raw -device usb-storage,drive=t,removable=on \
        -display none -monitor unix:mon.sock,server,nowait "$@" > "out/qemu-$name.log" 2>&1 &
    local pid=$! start=$SECONDS beat=0 now=0 shown=0 since=$SECONDS again=0
    # The disk is empty the first time, and then the disc asks for a key. How soon differs, so it gets one for 30 seconds. It is enough when
    # much is read from the disc, because that is Windows being loaded. Later keys would be for the installation itself.
    if [ "$name" = install ]; then
        local got
        while [ $((SECONDS - start)) -lt 30 ]; do
            sleep 0.5; mon "sendkey ret"; got=$(read_from_disc)
            if [ "${got:-0}" -gt 100 ]; then break; fi
        done
        echo "install: the last key after $((SECONDS - start)) s, with ${got:-an unknown number of} MB read"
    fi
    while kill -0 $pid 2>/dev/null; do
        if [ $((SECONDS - start)) -gt $((most * 60)) ]; then why="still on after $most minutes"; fi
        if [ $SECONDS -gt $end ]; then why="the time for all of it is over"; fi
        if [ "$name" = install ] && [ $((SECONDS - start)) -gt 600 ] && [ "$(du -m hd.qcow2 | cut -f1)" -lt 200 ]; then why="nothing was installed in 10 minutes"; fi
        # Only once it has said something, and longer than Windows needs to turn itself off. It is started again two times at most.
        if [ "$name" = lost ]; then
            now=$(stat -c %s serial.raw 2>/dev/null || echo 0)
            # What it says is shown here at once, so it is there also when all of this is cut off.
            if [ "$now" -gt "$shown" ]; then tail -c "+$((shown + 1))" serial.raw | head -c $((now - shown)) | plain; shown=$now; fi
            # The firmware can write to this port too, and that is no sign of Windows.
            now=$(grep -ac ' alive, ' beat.raw 2>/dev/null || true); now=${now:-0}
            if [ "$now" != "$beat" ]; then beat=$now; since=$SECONDS; fi
            if [ "$beat" -gt 0 ] && [ $((SECONDS - since)) -ge 240 ]; then
                again=$((again + 1)); echo "STOOD STILL $again: nothing from Windows for $((SECONDS - since)) s, after $((SECONDS - start)) s. See still-$again.txt and .png" | tee -a out/stood-still.txt
                tail -n 3 beat.raw | plain; look_at "still-$again" $pid
                if [ $again -gt 2 ]; then why="it stood still three times"; else mon system_reset; since=$((SECONDS + 420)); fi
            fi
        fi
        if [ -n "$why" ]; then
            picture "$name-stuck"; echo "$name: $why. See $name-stuck.png" >&2
            # Windows gets a minute to end by itself, so that what it has written is on the disks.
            if [ "$name" != install ]; then
                mon system_powerdown
                for _ in $(seq 12); do kill -0 $pid 2>/dev/null || break; sleep 5; done
            fi
            mon quit; sleep 5; kill $pid 2>/dev/null || true; wait $pid || true; results; return 1
        fi
        sleep 10; picture "$name"
    done
    wait $pid || { cat "out/qemu-$name.log"; results; return 1; }
    echo "$name: off after $((SECONDS - start)) s"
    results
}
# Also after a machine that was cut off. What is missing then is found by `reached`, so nothing here ends the script.
results() {
    local f; for f in serial beat; do if [ -e $f.raw ]; then plain < $f.raw > out/$f.txt; fi; done
    if ! sudo mount -o loop,ro fire.img usb; then
        sudo fsck.fat -a fire.img || true
        sudo mount -o loop,ro fire.img usb || { echo "the results cannot be read from fire.img" >&2; return 0; }
    fi
    cp usb/*.txt out/ 2>/dev/null || true
    # A file that was being written when the machine was cut off can have zeros in it, and then it is not text to anybody who looks.
    for f in out/*.txt; do if plain < "$f" > plain.tmp; then cat plain.tmp > "$f"; fi; done
    sudo umount usb || sudo umount -l usb || true
}
# Goes on only when this was reached, because the next part would begin where this one was.
reached() { grep -q "$1" "$2" || { echo "$2 does not say: $1" >&2; cat "$2" out/result-disks.txt 2>/dev/null || true; return 1; }; }
# Whether nothing in this file is wrong or undecided. Only the window and the runtime may be left out, and update.ps1 says when.
is_clean() { [ -s "$1" ] && ! grep -qE "RESULT (FAILED|UNDECIDED)" "$1" && ! grep -qP "RESULT NOT TRIED (?!the window: |without the runtime: )" "$1"; }

# A part that did not end does not stop the next one, unless there is no time left. It is still wrong.
stuck=""
late() { stuck="$stuck $1"; echo "$1 did not end by itself" >&2; [ $SECONDS -lt $end ] || { echo "the time is over at $1" >&2; exit 1; }; }

turn install 40 -drive if=none,id=cd,file=win.iso,media=cdrom,readonly=on -device ide-cd,drive=cd,bus=ide.0,bootindex=2
cat out/setup.txt; reached "^setup: done" out/setup.txt; rm win.iso
if [ "$what" = lost ]; then
    # Its lines come by a serial port while it runs, and also on the stick. A line that is only in one of them counts too.
    turn lost 75 -serial file:serial.raw -serial file:beat.raw || late lost
    touch out/result-lost.txt; cat out/serial.txt out/result-lost.txt | tr -d '\r' | sort -u > out/result-both.txt; rm out/result-lost.txt
    cat out/result-both.txt; [ -z "$stuck" ]; reached "ALL CASES DONE" out/result-both.txt
    for n in $(seq 12); do reached " CASE $n v01[0-3] [a-z]* ENDED, 0 failed$" out/result-both.txt; done
    is_clean out/result-both.txt
elif [ "$what" != large ]; then
    # A small disk, for the store that has no room for a copy of itself.
    "$here/disk.sh" make small.img 256M SMALL
    turn update 42 -drive if=none,id=s,file=small.img,format=raw -device ide-hd,drive=s,bus=ide.1
    reached "=== Conditions" out/result-update.txt; cat out/result-update.txt
    # What went wrong here is told at the end, so that the parts are tried too.
    exact() { [ "$(grep -c 'RESULT PASSED EXACT' out/result-update.txt)" = 10 ] || { echo "not every step was counted" >&2; return 1; }; }
    if [ "$what" = chain ]; then
        exact
        reached "^[0-9:]* DONE, 0 failed" out/result-update.txt
        is_clean out/result-update.txt; exit
    fi
    part=0
    for most in 32 32 32 57 37; do
        part=$((part + 1))
        turn "old-$part" "$most" || late "old-$part"; reached "=== PART $part," out/result-old.txt
    done
    cat out/result-old.txt; [ -z "$stuck" ]; exact
    for part in 1 2 3 4 5; do reached "DONE PART $part, 0 failed" out/result-old.txt; done
    reached "ALL PARTS DONE" out/result-old.txt; reached "^[0-9:]* DONE, 0 failed" out/result-update.txt
    is_clean out/result-update.txt && is_clean out/result-old.txt
else
    "$here/disk.sh" make slow.img 27G SLOW
    part=0
    for speed in 200 100 40; do
        part=$((part + 1)); most=52; [ $part != 2 ] || most=72; [ $part != 3 ] || most=102
        turn "large-$part" "$most" -drive if=none,id=b,file=big.img,format=raw -device nvme,serial=big,drive=b \
            -drive "if=none,id=l,file=slow.img,format=raw,cache=none,throttling.bps-total=$((speed * 1000000))" -device nvme,serial=slow,drive=l || late "large-$part"
        reached "=== PART $part," out/result-large.txt
    done
    cat out/result-large.txt; [ -z "$stuck" ]
    for part in 1 2 3; do reached "DONE PART $part, 0 failed" out/result-large.txt; done
    reached "ALL PARTS DONE" out/result-large.txt; is_clean out/result-large.txt
fi
