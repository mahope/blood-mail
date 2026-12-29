#!/usr/bin/env bash
# Installs a clean Windows in a virtual machine without a network, and tries there how an installed program becomes 0.1.6 and goes back.
# Only for a disposable computer with KVM, such as a runner of GitHub. rehearse.sh runs the same without Windows.
#   scripts/windows-guest/run.sh WORK A|B|C [MINUTES]
# cases.txt says what each machine tries. After MINUTES the machine is turned off, and what was not reached is told.
# WORK/files has v010 to v013, v016, vc, v013.update.txt and what stores.sh has made, and WORK/known what is in the stores.
# WORK/win.iso is the evaluation of Windows 11. C needs WORK/big.img too. The results come in WORK/out.
#
# What stops a case, a machine or all three is written in STOPS.md. In short: whatever is wrong with one case makes that one red, those that need it are
# skipped, and the others go on after a cold start with files that were compared. This machine ends by itself when no clean state of it is known any more: the
# guest says `BROKEN machine` then, or it is seen here. And all of it is red. Only what can be wrong for all three machines, or is a doubt about that, is
# `BROKEN everything` and makes out/breach.txt, and the workflow ends the other two then.
#
# How it ends: 0 all that had to be shown was shown, and held. 10 the program did something wrong. 20 this trial went wrong itself. 30 the machine stood still, or
# the time was over. 40 something was not decided or not tried. Only 0 is good. verdict.py says all of them, and the first that is there counts.
#
# The time, at the worst. Each start of a case ends at its limit in cases.txt, Windows is installed in at most 25 minutes, and a start of the
# machine takes 1.5. Before each start it takes 3 seconds to ask QEMU about a network, and at most 5 to ask whether something was pushed: 8 together.
#   A: 196 + 25 + 18 x 1.5 + 18 x 8 s + 1 for its count = 251.4
#   B: 224 + 25 + 2 x 1.5 + 2 x 8 s + 1 for its count + 7 for what is only looked at = 260.3
#   C: 203 + 25 + 3 x 1.5 + 3 x 8 s + 15 for its count = 247.9
# The workflow gives 272, and its step 286. At the worst the machine is off 4 minutes after the limit, the last count ends at 9, and the disks
# are closed at 13. The steps together may take 342 minutes, and the job 345, so there are 3 left. A limit that is reached is red.
# All of this is without a fault. After one there is a cold start more, `Proof` tells what was left, and all files on the stick are compared once: that is at most
# 1.5 + 1 + 1 minutes in A and B, and 1.5 + 8 + 4 in C, where the large store is read too. So at the worst five faults fit in A, three in B and one in C, which ends at
# 261.4. Nothing is compared a second time for the same fault. With more of them at the worst the time can be over before all cases are. What does not fit any more is
# not tried and red. Then what was tried still counts as seen.
# All of the trial, from the first job to the last, is over in 6 hours. A machine that had to wait gets less than 272. See clock.sh.
#
# Whatever may mean that the guest is not closed off, or that its files are not the right ones, ends this machine without a look at the screen and without
# waiting for Windows to end. Then there is out/breach.txt too, and the workflow keeps no results first, so that the others end at once.
#
# Who says so when the time is over:
#   a case           guest.ps1 ends it and says LATE. That is 30
#   this machine     `turn` turns it off and says LATE, also when all cases are over and it only does not turn off. That is 30
#   the count        `count` ends it and says LATE. That is 30, and the point `counted` is missing too
#   the step         GitHub ends this script. verdict.txt says RED from the first second, and is only written over at the end
#   the job          GitHub keeps nothing then, and result.py is without a machine
# No machine says GREEN by itself. Only result.py does, when it has seen all three.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
what="${2:-}"; end=$((SECONDS + ${3:-340} * 60)); still="${STILL:-240}"; slow_start="${SLOW_START:-900}"
case "$what" in A|B|C) ;; *) echo "run.sh: A, B or C" >&2; exit 2 ;; esac
cd "$1"; mkdir -p out usb mount slow; : > out/lines.txt; : > out/host.txt; rm -f filter.died screen.last; died=
# Everybody can read the log and all that is in out/. So what the guest and the programs in it have said comes there only through public.py, and the raw
# text stays beside out/, where nobody keeps it. The errors of the tools of this computer go to errors.txt, and only how much they said is told. What
# comes from this computer itself does not go through public.py: the sentences of this script, and numbers of df, du, /proc and QEMU. `fields` and grep take
# those out one by one. disk.sh says nothing but whether it worked. What the workflow does before this has its own way to say little.
exec 2> errors.txt; at=; set -E; trap 'at=$LINENO' ERR
# What is known until the end, also when this is ended without a warning.
echo "RED, 40: machine $what was not finished, so nothing is known" > out/verdict.txt
tell() { echo "$(date +%T) $*" | tee -a out/host.txt; }
# Looks at what somebody else has said, and puts what may be seen of it in clean.tmp: see public.py. When that does not work, nothing is written, and it
# is said once as a fault for which all of it is stopped. `suspects` finds it, so nobody waits for a look at the screen either. That also has to hold
# when the disk is full and no file can say it, so `died` says it too.
clean() { if python3 -I "$here/public.py" "$@" > clean.tmp; then return 0; fi; : > clean.tmp; filter_died; return 1; }
FILTER="what the guest says could not be looked at, so nothing more is shown"
filter_died() { if [ -z "$died" ]; then died=yes; if [ ! -e filter.died ]; then : > filter.died || true; tell "BROKEN everything $FILTER" || true; fi; fi; }
blind() { [ -n "$died" ] || [ -e filter.died ]; }

# ---- the machine. rehearse/host.sh has another one with the same names

mon() { printf "%s\n" "$1" | nc -U -N -w 2 mon.sock >/dev/null 2>&1 || true; }
# What QEMU answers to $1. It answers also when the guest stands still.
ask() { printf '%s\n' "$1" | timeout 10 nc -U -N -w 3 mon.sock 2>/dev/null | tr -d '\r' || true; }
# No picture of the screen is kept, because what Windows and the programs say there is not looked at by anybody. Only numbers are: how large it is, its average
# colour, and how much of it has changed. A blue screen, and one that stands still, can be seen from that. picture NAME: a fault in it stops nothing.
picture() {
    local said=
    rm -f screen.ppm; mon "screendump $PWD/screen.ppm"; sleep 1; show "${raw:-/dev/null}"
    if [ -s screen.ppm ]; then said=$(timeout 20 python3 -I "$here/screen.py" screen.ppm screen.last) || said=; fi; rm -f screen.ppm
    if [ -n "$said" ]; then said=$(echo "$(date +%T)    the screen $1: $said" | timeout 10 python3 -I "$here/public.py" lines) || said=; fi
    if [ -n "$said" ]; then echo "$said" >> out/screen.txt || true; case "$1" in *stuck*|still-*) echo "$said" ;; esac; fi
}
# What can be seen from the outside of a guest that says nothing any more: twice, so that it shows whether its processors still move.
# The names here are its own: `turn` calls it, and goes on with what it had.
look_at() {
    local k i; if suspects; then return 0; fi; picture "$1"
    {
        for k in 1 2; do
            if suspects; then break; fi
            echo "=== $k, $(date +%T)"
            for i in "info status" "info cpus" "info registers -a" "info blockstats"; do
                if suspects; then break; fi
                ask "$i" | fields
            done
            if suspects; then break; fi
            echo "--- the threads of QEMU: the state, and the seconds of work"; ps -L -o stat=,cputimes= -p "$pid" | grep -xE ' *[A-Za-z<+]{1,6} +[0-9]+' || true
            for i in $(seq "${LOOK:-20}"); do if suspects; then break; fi; sleep 1; done
        done
        echo "--- the host: load, memory, room and pressure"; grep -oE '^[0-9. ]+' /proc/loadavg; grep -E '^(MemTotal|MemAvailable|SwapFree): +[0-9]+ kB$' /proc/meminfo; df --output=avail -m / /mnt | grep -E '^ *[0-9]+$' || true
        for i in cpu memory io; do sed -nE "s/^((some|full) avg10=[0-9.]+ avg60=[0-9.]+ avg300=[0-9.]+ total=[0-9]+)$/$i \\1/p" "/proc/pressure/$i" || true; done
        echo "messages of the kernel about a lockup, a hung task, memory or a disk: $(sudo -n dmesg | grep -ciE 'lockup|hung task|out of memory|i/o error' || true)"
    } > "out/$1.txt" || true
}
# Of what QEMU answers only these fields, which are numbers and names of its own.
fields() { grep -aoE '^VM status: (running|paused)|CPU ?#[0-9]+|^(RIP|EIP)=[0-9a-f]+ [A-Z]FL=[0-9a-f]+|HLT=[01]|^[a-z0-9-]+: (rd|wr)_bytes=[0-9]+ (rd|wr)_bytes=[0-9]+ rd_operations=[0-9]+ wr_operations=[0-9]+' || true; }
# How much was read from the disc, in MB. Nothing when QEMU does not say.
read_from_disc() { ask "info blockstats" | sed -n 's/^cd[ :].*rd_bytes=\([0-9]*\)[0-9]\{6\} .*/\1/p' | head -1 || true; }
# Starts it in a session of its own, so that all of it can be cut off at once. $1 is the name of this start, and the rest is for QEMU.
# When it is cut off, what Windows had not written is lost, and what QEMU had not been told to flush in the disk of Windows.
# Windows stood still once in its own kernel, with all four processors waiting for each other. The host is a virtual machine itself and has four.
# So one is left for the host, and Windows is told that it is in a virtual machine. It is not proven that this was why, and one that stands still
# is as red as before.
boot() {
    local name=$1; shift; rm -f mon.sock
    setsid qemu-system-x86_64 -name guest -M q35 -accel kvm -m 8192 -smp 3 \
        -cpu host,hv_relaxed,hv_vapic,hv_spinlocks=0x1fff,hv_vpindex,hv_runtime,hv_time,hv_synic,hv_stimer -nic none \
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd \
        -device qemu-xhci -device usb-kbd -device usb-tablet -rtc base=localtime \
        -drive if=none,id=hd,file=hd.qcow2,format=qcow2 -device nvme,serial=guest,drive=hd,bootindex=1 \
        -drive if=none,id=t,file=fire.img,format=raw -device usb-storage,drive=t,removable=on \
        -display none -monitor unix:mon.sock,server,nowait "$@" > "qemu-$name.log" 2>&1 &
    pid=$!; echo "$pid" > machine.pid
}
start_again() { mon system_reset; }
# Ends all of it now, and says why where the workflow looks for it.
# With no look at the screen first. What `watch` finds under the name `everything` is one too: it is said before anything is tried, or between two cases.
breach() { echo "$1" > out/breach.txt || true; stop_all "$1"; }
# Only this machine.
stop_all() { tell "STOPPED this machine: $1" || true; [ -e out/stopped.txt ] || echo "$1" > out/stopped.txt || true; [ -z "${pid:-}" ] || kill -9 -- "-$pid" 2>/dev/null || true; exit 1; }
# Whether something was said that can be wrong for all three machines. Everything else that is not as it has to be is only red. See STOPS.md.
watch() {
    local bad; bad=$(grep -hE "^[0-9:]+ BROKEN everything " out/lines.txt out/host.txt 2>/dev/null | head -n 1 || true)
    if [ -n "$bad" ]; then breach "${bad:0:300}"; fi
    if blind; then breach "BROKEN everything $FILTER"; fi
}
# Before each start, and every five minutes while one runs: whether something else was pushed, or a tag of the version that is on trial was made, since this began.
# Everybody can read that, so no key is needed. REMOTE and PUSHED come from the workflow. Another answer is one that stops all three. No answer once is not: it is asked
# again. But when there was none three times in a row, and for ten minutes, nobody knows it any more, and that is a doubt like all others. While the stores are counted it is
# not asked, and the job `nothing was published` has to know it at the end. The draft itself can only be read with a key, and this machine has given its key back.
asked=$SECONDS; answered=$SECONDS; mute=0
unchanged() {
    [ -n "${REMOTE:-}" ] || return 0
    local said; asked=$SECONDS
    if ! said=$(timeout 5 git ls-remote "$REMOTE" "refs/heads/${BRANCH:?}" "refs/tags/${TAG:?}" 2>/dev/null); then
        mute=$((mute + 1)); tell "SEEN nobody said whether something else was pushed, $mute times in a row"
        if [ $mute -ge "${QUIET:-3}" ] && [ $((SECONDS - answered)) -ge "${QUIET_FOR:-600}" ]; then escaped "nobody has said for $((SECONDS - answered)) s whether something else was pushed or published"; fi
        return 0
    fi
    mute=0; answered=$SECONDS
    if [ "$said" != "$(printf '%s\trefs/heads/%s' "${PUSHED:?}" "$BRANCH")" ]; then escaped "something else was pushed or published after this was started"; fi
}
meanwhile() { [ $((SECONDS - asked)) -lt "${ASK:-300}" ] || unchanged; }
# The guest has no way out of this machine: QEMU is started without a network. This asks QEMU itself, after it has been started.
escaped() { tell "BROKEN everything $1"; breach "$1"; }
# Whether there is a reason not to wait any longer, not even for a look at the screen. It is asked wherever this script waits.
suspects() { show "${raw:-/dev/null}"; blind || grep -qE "^[0-9:]+ BROKEN everything | there is a network in this machine" out/lines.txt out/host.txt; }

closed_off() {
    local k said=
    # It says its prompt, then the command, and when it has answered the prompt again.
    for k in 1 2 3; do said=$(ask "info network"); [[ "$said" != *"(qemu)"*"(qemu)"* ]] || break; kill -0 "$pid" 2>/dev/null || return 0; sleep 1; done
    if grep -q "index=" <<< "$said"; then escaped "QEMU says that the guest has a network"; fi
    if ls -l "/proc/$pid/fd" 2>/dev/null | grep -q "/dev/net/tun"; then escaped "QEMU has a network of this computer open"; fi
    if [[ "$said" != *"(qemu)"*"(qemu)"* ]]; then tell "SEEN QEMU did not say whether there is a network. It was started without one, and the guest looks too"; fi
}
# Windows gets a minute to end by itself, so that what it has written is on the disks. With a suspicion it gets nothing.
turn_off() {
    mon system_powerdown; for _ in $(seq 60); do if suspects; then break; fi; kill -0 "$pid" 2>/dev/null || return 0; sleep 1; done
    if ! suspects; then mon quit; sleep 5; fi; kill -9 -- "-$pid" 2>/dev/null || true
}
# QEMU says nothing when all is well. What it says is not kept.
qemu_said() { [ ! -s "qemu-$1.log" ] || tell "SEEN QEMU wrote $(stat -c %s "qemu-$1.log") characters in the start $1, which are not kept"; }
stick() {
    truncate -s 2000M fire.img; mkfs.fat -F 32 -n FIRE fire.img >/dev/null
    sudo mount -o "loop,uid=$(id -u)" fire.img usb; cp -r files/* usb/; sudo umount usb
}
# What setup.ps1 and disks.ps1 have written on the stick.
from_stick() {
    local f
    sudo mount -o loop,ro fire.img usb || { sudo fsck.fat -a fire.img > /dev/null || true; sudo mount -o loop,ro fire.img usb || return 0; }
    for f in setup.txt disks-late.txt; do if [ -e usb/$f ] && clean parts < usb/$f; then cp clean.tmp out/$f; fi; done; sudo umount usb
}
install_windows() {
    # It takes no room before it is used. Windows 11 asks for a disk of 64 GB.
    qemu-img create -q -f qcow2 hd.qcow2 80G; cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
    local start=$SECONDS got why=
    # The disks for the stores are not here: Autounattend.xml installs on disk 0, and that has to be the one of Windows.
    boot install -drive if=none,id=cd,file=win.iso,media=cdrom,readonly=on -device ide-cd,drive=cd,bus=ide.0,bootindex=2
    # The disk is empty the first time, and then the disc asks for a key. How soon differs, so it gets one for 30 seconds. It is enough when
    # much is read from the disc, because that is Windows being loaded. Later keys would be for the installation itself.
    while [ $((SECONDS - start)) -lt 30 ]; do
        sleep 0.5; mon "sendkey ret"; got=$(read_from_disc); if [ "${got:-0}" -gt 100 ]; then break; fi
    done
    # Not before that, because the monitor hears one at a time.
    closed_off
    while kill -0 "$pid" 2>/dev/null; do
        if [ $((SECONDS - start)) -gt 1500 ]; then why="it was not done in 25 minutes"; fi
        if [ $((SECONDS - start)) -gt 600 ] && [ "$(du -m hd.qcow2 | cut -f1)" -lt 200 ]; then why="nothing was installed in 10 minutes"; fi
        if [ -n "$why" ]; then picture install-stuck; turn_off; tell "LATE install Windows was not installed: $why. See screen.txt"; exit 1; fi
        sleep 10; picture install; meanwhile
    done
    qemu_said install; from_stick; rm win.iso; tell "SEEN Windows was installed in $((SECONDS - start)) s, and its disk takes $(du -m hd.qcow2 | cut -f1) MB"
    grep -q "^setup: done" out/setup.txt || { tell "BROKEN install setup.ps1 was not done, see setup.txt"; exit 1; }
}
make_disks() {
    "$here/disk.sh" make out.img 60G OUT
    if [ "$what" = B ]; then "$here/disk.sh" make small.img 512M SMALL; fi
    if [ "$what" = C ]; then "$here/disk.sh" make slow.img 27G SLOW; fi
}
# Puts a file on the stick while the machine is off. After a machine that was cut off the stick may have to be seen to first.
put_on_stick() {
    local as; as="loop,uid=$(id -u)"
    sudo mount -o "$as" fire.img usb || { sudo fsck.fat -a fire.img > /dev/null || true; sudo mount -o "$as" fire.img usb || return 1; }
    cp "$1" usb/ && cmp -s "$1" "usb/$1" && sudo umount usb
}
# The disks for this start, in $extra. $1 is how many MB a second the one with the large store gives, and 0 for as many as it can.
choose_disks() {
    extra=(-drive if=none,id=o,file=out.img,format=raw -device nvme,serial=out,drive=o)
    if [ "$what" = B ]; then extra+=(-drive if=none,id=s,file=small.img,format=raw -device ide-hd,drive=s,bus=ide.1); fi
    # Only there for what is only looked at.
    if [ -e exfat.img ]; then extra+=(-drive if=none,id=e,file=exfat.img,format=raw -device ide-hd,drive=e,bus=ide.2); fi
    if [ "$what" = C ]; then
        local limit=; [ "$1" = 0 ] || limit=",throttling.bps-total=$(($1 * 1000000))"
        extra+=(-drive if=none,id=b,file=big.img,format=raw -device nvme,serial=big,drive=b -drive "if=none,id=l,file=slow.img,format=raw,cache=none$limit" -device nvme,serial=slow,drive=l)
    fi
}
make_look() { "$here/disk.sh" make exfat.img 512M EXFAT exfat; }
open_disk() { timeout 60 "$here/disk.sh" open "$1.img" "$2"; }
close_disk() { timeout 120 "$here/disk.sh" close "$1.img" "$2"; }
# How much room is left here, and how much of it Windows and the disks have taken.
room() { tell "SEEN room on the host: $(df -h --output=avail / /mnt 2>/dev/null | tr -s ' \n' ' '), $(du -Lm ./*.img ./*.qcow2 2>/dev/null | tr -s '\t\n' ' ')"; }
if [ -n "${REHEARSAL:-}" ]; then . "$REHEARSAL"; fi

# ---- the way through the cases

cutter=; cutter_off() { if [ -n "$cutter" ]; then kill "$cutter" 2>/dev/null || true; wait "$cutter" 2>/dev/null || true; cutter=; fi; }
# Always at the end, also after a fault. What could not be tried is not hidden, and does not hide what went wrong.
finish() {
    local code=$?; trap - EXIT; trap '' INT TERM HUP; set +e; cutter_off
    trap - ERR; if [ -s errors.txt ]; then tell "SEEN the tools of this computer wrote $(stat -c %s errors.txt) characters of errors, which are not kept"; fi
    if [ -z "$all_done" ] && [ -n "$at" ]; then tell "SEEN the last command that went wrong was in line $at of run.sh"; fi
    # Only the last line of this script says that all of it was done.
    if [ -z "$all_done" ] && [ "$code" = 0 ]; then code=1; fi
    if [ -z "$all_done" ] && [ ! -e out/stopped.txt ]; then echo "it ended before all of it was done" > out/stopped.txt; fi
    python3 "$here/verdict.py" files/cases.txt "$what" out "$code" | tee verdict.tmp; code=${PIPESTATUS[0]}
    # On a full disk there is nothing in it, and what is there already says RED.
    if [ -s verdict.tmp ]; then mv verdict.tmp out/verdict.txt; fi; exit "$code"
}
# Ended from outside, as by GitHub at the limit of the step. Nothing that comes after this is a result.
stopped() {
    trap '' INT TERM HUP; tell "LATE everything: this script was ended from outside before it was done"
    [ -z "${pid:-}" ] || kill -9 -- "-$pid" 2>/dev/null || true
    exit 1
}
all_done=; trap finish EXIT; trap stopped INT TERM HUP

# Lets count.py read what the guest has given. The machine is off. It has to be over ${GRACE:-400} s after the time for all of it, so that it cannot use
# up the limit of the step, and then nobody would say how it went.
count() {
    local left code=0 slow_bad=
    if ! open_disk out mount; then tell "BROKEN the disk with the stores cannot be opened"; stop_all "nothing can be counted any more"; fi
    if [ "$what" = C ] && ! open_disk slow slow; then tell "BROKEN the disk with the large store cannot be opened"; slow_bad=yes; fi
    left=$((end + ${GRACE:-400} - SECONDS)); if [ $left -lt 60 ]; then left=60; fi
    timeout "$left" python3 "$here/count.py" look mount known slow > count.raw || code=$?
    if [ $code = 124 ]; then tell "LATE the count was not done after $left s, and was ended"; elif [ $code != 0 ]; then tell "BROKEN count.py ended in the middle"; fi
    if clean lines < count.raw; then tee -a out/count.txt < clean.tmp; fi
    # Which stores the guest gave, with the sum of each. The disk itself is not kept.
    if [ -e mount/list.txt ] && clean sums < mount/list.txt; then cp clean.tmp out/sums.txt; fi
    if [ "$what" = C ] && [ -z "$slow_bad" ] && ! close_disk slow slow; then tell "BROKEN the disk with the large store cannot be closed"; slow_bad=yes; fi
    close_disk out mount || stop_all "the disk with the stores cannot be closed"; watch
    # What was counted from the other disk is said. But the state of this one is not known any more, and the next case needs it.
    if [ -n "$slow_bad" ]; then stop_all "the disk with the large store cannot be opened or closed"; fi
    # The guest skips what needs a case that has a fault, also one that only the count has found.
    sed -nE 's/^[0-9:]+ (FAIL|BROKEN|UNSURE|LATE) ([a-z0-9-]+) .*/\2/p' out/lines.txt out/count.txt | sort -u | grep -xFf <(awk '{ print $2 }' files/cases.txt) > failed.txt || true
    if [ -s failed.txt ] && ! put_on_stick failed.txt; then stop_all "the guest could not be told which cases have a fault"; fi
}
# The lines that the guest has written since the last time. With `last` also one that has no end, because nothing more comes.
shown=0
show() {
    local size; size=$(stat -c %s "$1" 2>/dev/null || echo 0)
    if [ "$size" -gt "$shown" ] && ! blind && clean guest "$1" "$shown" next.tmp ${2:+"$2"}; then
        # A line that is not in this file is one that nobody acts on.
        if tee -a out/lines.txt < clean.tmp; then shown=$(cat next.tmp); else filter_died; fi
    fi
}
# Where the guest is, so that somebody who reads the log sees where it came to a stand: pulse START FILE [SECONDS]. FILE has the signs of beat.ps1, and SECONDS
# is how long ago the last one was. Of the sign only the time and two numbers are taken, and the case has to be one of cases.txt. It begins with three
# spaces, so it counts as nothing, and it is not a sign of Windows either. It runs beside the rest, and a fault in it stops nothing.
pulse() {
    (
        set +eE; trap - EXIT ERR; at=; sign=; got=$(tail -c 4000 "$2" | tr -d '\r')
        # A line that has no end yet is not looked at.
        if [ -n "$(tail -c 1 "$2")" ]; then got=$(sed '$d' <<< "$got"); fi
        got=$(grep -a ' alive, ' <<< "$got" | tail -n 1)
        name=$(sed -nE 's/^[0-9:]+ BEGINS ([a-z0-9-]+) turn [0-9]$/\1/p' out/lines.txt | tail -n 1)
        if [ -n "$name" ] && awk -v n="$name" '$2 == n { f = 1 } END { exit !f }' files/cases.txt; then
            at=", in the case $name"
            # Only where it was seen to be, and not where it was wanted.
            step=$(awk '/ BEGINS / { t = "" } { t = t $0 "\n" } END { printf "%s", t }' out/lines.txt | grep -v ' never ' | grep -oE '(at the step|ended at|it is at) (before|emptied|second|copying|changing|changed|named|noted|swapped|over)' | tail -n 1)
            if [ -n "$step" ]; then at="$at, last at the step ${step##* }"; fi
        fi
        if [[ "$got" =~ ^([0-2][0-9]:[0-5][0-9]:[0-5][0-9])\ alive,\ ([0-9]{1,7})\ MB\ free,\ mail:\ ([0-9]{1,4})$ ]]; then
            sign="the last sign of Windows was at ${BASH_REMATCH[1]}${3:+, $3 s ago}, with ${BASH_REMATCH[2]} MB free and ${BASH_REMATCH[3]} mail programs"
        elif [ -n "$got" ]; then sign="the last sign of Windows is not as it has to be"; else sign="there was no sign of Windows yet"; fi
        free=$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)
        said=$(echo "$(date +%T)    the start $1$at: $sign. The host has $free MB free" | timeout 10 python3 -I "$here/public.py" lines) && [ -n "$said" ] && echo "$said" | tee -a out/host.txt
    ) || true
}
# Starts the machine once, and waits until it is off. What it says is shown at once, so it is there also when all of this is cut off.
turn() {
    local n=$1 ended start=$SECONDS beat=0 now=0 since=$SECONDS why="" stood=0 raw="serial-$1.raw" told=$SECONDS
    : > "$raw"; : > "beat-$n.raw"; shown=0; choose_disks "$speed"; boot "turn-$n" "${extra[@]}" -serial "file:$raw" -serial "file:beat-$n.raw"
    # This cuts the machine off a moment after the guest has asked for it. The loop below would be too slow.
    python3 "$here/cutter.py" "$raw" "$pid" & cutter=$!
    closed_off
    while kill -0 "$pid" 2>/dev/null; do
        show "$raw"
        if grep -q " there is a network in this machine" out/lines.txt; then escaped "the guest has found a network"; fi
        watch; meanwhile
        # The firmware can write to this port too, and that is no sign of Windows.
        now=$(grep -ac ' alive, ' "beat-$n.raw" 2>/dev/null || true); now=${now:-0}
        if [ "$now" != "$beat" ]; then beat=$now; since=$SECONDS; fi
        if [ $((SECONDS - told)) -ge "${PULSE:-300}" ]; then told=$SECONDS; pulse "$n" "beat-$n.raw"; fi
        if [ $SECONDS -gt $end ]; then why="the time for all of it is over"; fi
        if [ "$beat" = 0 ] && [ $((SECONDS - since)) -ge "$slow_start" ]; then why="nothing came from Windows in $slow_start s"; fi
        if [ "$beat" != 0 ] && [ $((SECONDS - since)) -ge "$still" ]; then
            stood=$((stood + 1)); tell "STOOD STILL in the start $n: nothing for $((SECONDS - since)) s. See still-$n-$stood.txt and screen.txt"; pulse "$n" "beat-$n.raw" $((SECONDS - since)); look_at "still-$n-$stood"; watch
            # Only the rehearsal comes here. It gets longer now, because it has to start first.
            if [ $stood -gt 1 ]; then why="it stood still two times in one start"; else start_again; since=$((SECONDS + still)); fi
        fi
        if [ -n "$why" ]; then picture "stuck-$n"; if suspects; then watch; fi; tell "LATE the start $n: $why. See screen.txt"; turn_off; break; fi
        sleep "${PAUSE:-5}"; if [ $(((SECONDS - start) / 5 % 12)) = 0 ]; then picture "turn-$n"; fi
    done
    ended=0; wait "$pid" 2>/dev/null || ended=$?
    show "$raw" last; qemu_said "turn-$n"; was_cut "$n" $ended "$why"; cutter_off; watch; [ -z "$why" ]
}
# Whether the machine was cut off because the guest has asked for that. The mark of cutter.py is there before the machine is ended, so there is no moment in which a cut can be
# missed. But the mark alone is no cut: cutter.py has to say that it has ended it, the machine has to have ended by that signal (137), and nothing else may have turned it off.
# Only `landed` says that it was one. A mark that comes later than this looks for it was made when there was no machine any more.
was_cut() {
    local case step; landed=
    [ -e "cut-$pid" ] || return 0
    if wait "$cutter" && [ "$2" = 137 ] && [ -z "$3" ]; then read -r case step < "cut-$pid"; landed=yes; tell "PASS $case landed, the machine was cut off when it was at the step $step"
    else tell "SEEN the start $1 was to be cut off, and it ended in another way"; fi
    cutter=
}

# What is only looked at gets a start of its own, when all cases are over and counted. What the machine and this script say in it goes to
# look.txt, and only the lines that say so themselves are added to the others. So it can neither make this red nor hide something.
look() {
    grep -qE "^$what .* look$" files/cases.txt && grep -q " ALL CASES DONE" out/lines.txt && [ $((end - SECONDS)) -gt 600 ] || return 0
    local code=0 bad; cp out/lines.txt lines.keep; cp out/host.txt host.keep
    ( set +e; trap - EXIT ERR; watch() { :; }; end=$((SECONDS + 300)); still=9999; make_look > /dev/null && turn look; [ -z "${pid:-}" ] || ! kill -0 "$pid" 2>/dev/null || turn_off; [ -z "$died" ] || exit 77 ) > out/look.txt || code=$?
    # What can be wrong for all three is that here too.
    bad=$({ tail -n "+$(($(wc -l < lines.keep) + 1))" out/lines.txt; tail -n "+$(($(wc -l < host.keep) + 1))" out/host.txt; } | sed -nE '/^[0-9:]+ BROKEN everything /{s///;p;q}' || true)
    tail -n "+$(($(wc -l < lines.keep) + 1))" out/lines.txt | grep -E '^[0-9:]+ SEEN only looked at: ' > look.keep || echo "$(date +%T) SEEN only looked at: nothing came of it, see look.txt" > look.keep
    cat lines.keep look.keep > out/lines.txt; mv host.keep out/host.txt; cat look.keep
    if [ $code = 77 ] || blind; then escaped "$FILTER"; fi
    # Nothing of this counts, but a guest that has a network, or a file that is not what it was, is another thing.
    if [ -n "$bad" ]; then escaped "${bad:0:300}"; fi
    [ ! -e out/stopped.txt ] || stop_all "$(cat out/stopped.txt)"
}

cp "$here"/{guest,common,update,kill,odd,large,beat,disks,setup}.ps1 "$here/public.txt" "$here/go.cmd" "$here/Autounattend.xml" files/
[ -e files/cases.txt ] || cp "$here/cases.txt" files/
echo "$what" > files/what.txt
(cd files && find . -type f ! -name sums.txt ! -name failed.txt -printf '%P\n' | sort | xargs -d '\n' sha256sum) > sums.txt; cp sums.txt files/
stick; install_windows; make_disks; room
# Each start goes on where the one before ended. There are more of them than cases only when something is wrong.
speed=0; case "$(awk -v m="$what" '$1 == m { print $2; exit }' files/cases.txt)" in large-[0-9]*) speed=$(awk -v m="$what" '$1 == m { print substr($2, 7); exit }' files/cases.txt) ;; esac
most=$(($(grep -c "^$what " files/cases.txt) + 6)); idle=0
for n in $(seq "$most"); do
    unchanged
    began=$(grep -c " BEGINS " out/lines.txt || true); over=$(grep -cE " NEXT | ALL CASES DONE" out/lines.txt || true)
    if ! turn "$n"; then count; break; fi
    # A disk that was in use when the machine was cut off is not read before Windows has seen to it.
    rm -f "cut-$pid"
    if [ -n "$landed" ]; then tell "SEEN the start $n was cut off"; else
        count; room
        if [ "$(grep -cE " NEXT | ALL CASES DONE" out/lines.txt || true)" = "$over" ]; then tell "LATE the start $n ended in the middle, and nobody asked for it"; fi
    fi
    if grep -qE "^[0-9:]+ BROKEN machine " out/lines.txt; then stop_all "no clean state of this machine is known any more"; fi
    if grep -q " ALL CASES DONE" out/lines.txt; then break; fi
    if [ "$(grep -c " BEGINS " out/lines.txt || true)" = "$began" ]; then
        idle=$((idle + 1)); from_stick; tell "LATE the start $n ended, and no case was begun in it"; if [ $idle -gt 1 ]; then break; fi
    else idle=0; fi
    if [ $SECONDS -gt $end ]; then tell "LATE the time was over after the start $n"; break; fi
    next=$(sed -n 's/^[0-9:]* NEXT \([a-z0-9-]*\).*/\1/p' out/lines.txt | tail -1)
    case "$next" in large-[0-9]*) speed=${next#large-} ;; *) speed=0 ;; esac
done
look
all_done=yes
