# The machine of the rehearsal: not a Windows in QEMU, but guest.ps1 in PowerShell 7 beside this script, and folders for disks.
# Read by run.sh, which goes the same way through the cases with this as with the real one.
export GUEST_REHEARSAL=yes GUEST_HOME="$PWD/home" GUEST_DISKS="$PWD/disks"
picture() { :; }
# look_at is the real one, so that what it does to run.sh is tried too. There is only nobody here who answers as QEMU does.
ask() { echo "(qemu) info network"; echo "(qemu) "; [ "${HOST_FAULT:-}" != network ] || echo "e1000.0: index=0,type=nic,model=e1000"; }
stick() { mkdir -p home disks; }
from_stick() { :; }
room() { :; }
put_on_stick() { cp "$1" files/; case "${HOST_FAULT:-}" in spoiled) echo x >> files/v010.db ;; spoiledfile) echo x >> files/v013.update.txt ;; esac; if [ "${HOST_FAULT:-}" = spoiledbig ]; then echo x >> disks/BIG/big.db; fi; }
# To see all that is said about one fault, and not only the first of it.
if [ -n "${HOST_GOES_ON:-}" ]; then watch() { :; }; fi
# The disk of the large store has as much room for each byte of it as that of C has: 28216664 KB for a store of 7186612. The 67 MB that the new version wants
# besides are nothing there, and more than all of it here, so they are added.
install_windows() { tell "SEEN this is a rehearsal, with programs that only look like ours"; }
make_disks() { mkdir -p disks/OUT disks/SMALL disks/EXFAT disks/SLOW disks/BIG; if [ "$what" = C ]; then cp big.db disks/BIG/; echo $(($(stat -c %s big.db) * 28216664 / 7186612 + 67108864)) > disks/SLOW/.size; fi; if [ "${HOST_FAULT:-}" = left ]; then mkdir disks/SMALL/data; fi; }
choose_disks() {
    extra=(); echo "$1" > disks/SLOW/.speed
    # What the power cut has left in the store of cut-02 is not as the program left it: its first pages are gone, a message is, or it has another format. Or it is whole, and
    # only the note of the copy and its name are gone.
    if [ "$n" = 2 ] && [[ "${HOST_FAULT:-}" == cut* ]]; then
        local store=home/cut-02/data/mail.db more=
        case "$HOST_FAULT" in
            cuttorn) dd if=/dev/zero of="$store" bs=4096 count=4 conv=notrunc 2>/dev/null ;;
            cutlost) more="DELETE FROM messages WHERE subject = 'second'" ;;
            cutformat) more="PRAGMA user_version = 19" ;;
            cutbare) sed -i '/^copy /d; s/^trial [0-9]* /trial 2 /' home/cut-02/versions/state; rm "$store.before" ;;
        esac
        [ -z "$more" ] || python3 -I -c 'import sqlite3, sys; db = sqlite3.connect(sys.argv[1]); db.execute(sys.argv[2]); db.commit(); db.close()' "$store" "$more"
    fi
    # Before the second case: a second copy that no case has made, a file that nobody knows, or the copy of the first case with one byte another.
    if [ "$n" = 2 ]; then
        case "${HOST_FAULT:-}" in
            leftcopy) echo x > disks/SLOW/data/mail.db.original-0000000000000000 ;;
            leftfile) echo x > disks/SLOW/data/other.db ;;
            leftlock) : > disks/SLOW/data/mail.db.original-0000000000000000.lock ;;
            ownlock) : > "$(ls disks/SLOW/data/mail.db.original-????????????????).lock" ;;
            fulllock) echo x > "$(ls disks/SLOW/data/mail.db.original-????????????????).lock" ;;
            copysum) printf x | dd of="$(ls disks/SLOW/data/mail.db.original-????????????????)" bs=1 seek=5000 conv=notrunc 2>/dev/null ;;
        esac
    fi
}
make_look() { :; }
open_disk() { [ "${HOST_FAULT:-}:$1" != slowopen:slow ] && rmdir "$2" && ln -s "disks/${1^^}" "$2"; }
close_disk() { rm "$2" && mkdir "$2" && [ "${HOST_FAULT:-}:$1" != slowclose:slow ]; }
# What it is given are the two serial ports: -serial file:X -serial file:Y.
boot() {
    GUEST_SERIAL="$PWD/${3#file:}" GUEST_BEAT="$PWD/${5#file:}" setsid "$here/rehearse/machine.sh" > "screen-$1.log" 2>> guest-errors.txt &
    pid=$!; echo "$pid" > machine.pid
}
# This script is ended without a word, so nobody knows what it means.
if [ "${HOST_FAULT:-}" = gone ]; then make_disks() { kill -9 $$; }; fi
if [ "${HOST_FAULT:-}" = dead ]; then
    # It is turned on, and nothing ever comes from it.
    boot() { setsid sleep 3600 > /dev/null 2>&1 & pid=$!; echo "$pid" > machine.pid; }
fi
if [ "${HOST_FAULT:-}" = suspicion ]; then
    # While the host looks at a guest that stands still, something is said that nobody may wait with. To look at the screen takes a moment too.
    picture() { case "$1" in still-*) echo "$(date +%T) BROKEN everything there is a network in this machine, so nothing is tried" >> "$raw" ;; esac; }
fi
# All of the machine but the script that leads it, which begins it once more.
start_again() { touch again; for p in $(pgrep -g "$pid"); do if [ "$p" != "$pid" ]; then kill -9 "$p" 2>/dev/null || true; fi; done; }
turn_off() { kill -9 -- "-$pid" 2>/dev/null || true; }
# It cannot be started again, so nothing comes from it a second time.
if [ "${HOST_FAULT:-}" = stuck ]; then start_again() { :; }; fi
# What says how it went says nothing, or something else than the number that it ends with.
if [ "${HOST_FAULT:-}" = silent ]; then cp -r "$here" silent; echo 'raise SystemExit(40)' > silent/verdict.py; here="$PWD/silent"; fi
if [ "${HOST_FAULT:-}" = lies ]; then cp -r "$here" lies; printf 'import sys\nprint("HELD, machine B: x")\nsys.exit(30)\n' > lies/verdict.py; here="$PWD/lies"; fi
if [ "${HOST_FAULT:-}" = nocut ]; then
    # As if the host never saw what the guest asks for.
    cp -r "$here" nocut
    printf 'import time\ntime.sleep(3600)\n' > nocut/cutter.py; here="$PWD/nocut"
fi
if [ "${HOST_FAULT:-}" = slowcount ]; then
    cp -r "$here" slowcount; printf 'import time\ntime.sleep(3600)\n' > slowcount/count.py; here="$PWD/slowcount"
fi
if [ "${HOST_FAULT:-}" = latecut ]; then
    # Each machine is cut off, but long after it was at the step.
    cp -r "$here" late; sed -i 's/^            os\.killpg/            time.sleep(5); os.killpg/' late/cutter.py; grep -q 'sleep(5); os' late/cutter.py; here="$PWD/late"
fi
if [ "${HOST_FAULT:-}" = blind ]; then
    # public.py ends in the middle, when it has written what nobody may see.
    cp -r "$here" blind; here="$PWD/blind"; touch home/marked 2>/dev/null || { mkdir -p home; touch home/marked; }
    printf 'print("12:00:00 SEEN MARKED-SECRET", flush=True)\nraise SystemExit(1)\n' > blind/public.py
fi
# A file of the trial itself is not there.
if [ "${HOST_FAULT:-}" = nostore ]; then rm files/v013.db; fi
