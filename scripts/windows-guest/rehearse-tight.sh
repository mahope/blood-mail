#!/usr/bin/env bash
# Tries what a disk with too little room does: the same guest.ps1, cases, run.sh, count.py and verdict.py as in Windows, with the real programs for Linux.
#   scripts/windows-guest/rehearse-tight.sh WORK MAIL-0.1.0 MAIL-0.1.3 MAIL-0.1.6 UPDATE.TXT
# WORK is a new or empty folder. Each MAIL is the program itself, and UPDATE.TXT is the signed text of exactly that 0.1.6.
#   machine C   large-100 and large-kill. The store has 545 MB, and its disk has as much room for each byte of it as that of C has: 28216664 for 7186612
#   machine B   leftover, room-v013, room-v010 and again, on a disk of 512 MB. 0.1.0 leaves a log, so only this shows which bytes the real 0.1.6 makes of it
#   sending     what cannot be tried in Windows, because there is no network: rehearse/send.py
# The disks are in memory and have an end, so nothing here needs root. What a program cannot write there, it really cannot write. It needs bwrap that
# knows --size, pwsh 7, Python 3.9, jq, 5 GB of free memory and 12 GB in WORK. There is no network but the one inside of this computer.
# A change of a large store is over in a moment on Linux, and an open file does not stop anybody there. So some steps of large-kill may not be hit, and
# only those: see LOOSE. They are named at the end as not tried here. In Windows they have to be hit.
# When something is red or not decided, all that was on the disks is kept in WORK. It ends with 0 when all of it held, and otherwise with 1.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
LOOSE='changing|changed|named|noted|swapped'

# ---- in the box: the stores, one machine, or the sending
if [ "${1:-}" = inside ]; then
    part=$2; work=$3; cd "$work"
    case "$part" in
        stores) "$here/stores.sh" "$work" v010; "$here/stores.sh" "$work" v013; "$here/stores.sh" "$work" big ;;
        send) python3 -I "$here/rehearse/send.py" "$work" "$here/count.py" "$work/disk-send" ;;
        B|C)
            code=0; REHEARSAL="$here/rehearse/tight-host.sh" PAUSE=0.5 LOOK=1 STILL=120 SLOW_START=60 "$here/run.sh" "$work/$part" "$part" 90 || code=$?
            # Nothing on these disks is there any more when this ends.
            if [ $code != 0 ]; then for d in "$part"/disks/SLOW "$part"/disks/SMALL; do if [ -d "$d/data" ]; then mkdir -p "$part/left"; cp -r "$d/data" "$part/left/${d##*/}"; fi; done; fi
            exit $code ;;
    esac
    exit
fi

[ $# = 5 ] || { sed -n '3,4s/^# \{0,1\}//p' "$0" >&2; exit 2; }
for x in bwrap pwsh python3 jq setsid pgrep fallocate; do command -v $x > /dev/null || { echo "rehearse-tight.sh: $x is not here" >&2; exit 2; }; done
bwrap --help 2>&1 | grep -q -- --size || { echo "rehearse-tight.sh: this bwrap does not know --size" >&2; exit 2; }
umask 077; mkdir -p "$1"; work="$(cd "$1" && pwd)"
[ -z "$(ls -A "$work")" ] || { echo "rehearse-tight.sh: $work is not empty" >&2; exit 2; }
[ "$(awk '/MemAvailable/ { print int($2 / 1024) }' /proc/meminfo)" -gt 5000 ] || { echo "rehearse-tight.sh: there is less than 5 GB of free memory" >&2; exit 2; }
[ "$(df -Pm "$work" | awk 'NR == 2 { print $4 }')" -gt 12000 ] || { echo "rehearse-tight.sh: there is less than 12 GB in $work" >&2; exit 2; }
shell="$(dirname "$(readlink -f "$(command -v pwsh)")")"
mkdir -p "$work"/run/{v010,v013,v016} "$work/home"
cp "$2" "$work/run/v010/mail"; cp "$3" "$work/run/v013/mail"; cp "$4" "$work/run/v016/mail"; cp "$5" "$work/run/v016/update.txt"; chmod 700 "$work"/run/*/mail
for v in 0 3 6; do n=$((v / 3 + 2)); for x in mail-app LICENSE.txt fonts; do if [ -e "$(dirname "${!n}")/$x" ]; then cp -r "$(dirname "${!n}")/$x" "$work/run/v01$v/"; fi; done; done

# box PART [MORE...]: a part with nothing of this computer but its programs, and WORK. MORE are the disks.
box() {
    local part=$1; shift
    bwrap --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/sbin /sbin \
        --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$shell" /pwsh --ro-bind "$here" "$here" --bind "$work" "$work" "$@" --unshare-all --die-with-parent --clearenv \
        --setenv PATH /pwsh:/usr/bin:/bin:/usr/sbin --setenv HOME "$work/home" --setenv TMPDIR /tmp --setenv LANG C.UTF-8 --setenv MAIL_UPDATE_FROM http://127.0.0.1:9/update.txt \
        --setenv XDG_CONFIG_HOME "$work/home/config" --setenv XDG_STATE_HOME "$work/home/state" --setenv XDG_DATA_HOME "$work/home/data" \
        --setenv POWERSHELL_TELEMETRY_OPTOUT 1 --setenv POWERSHELL_UPDATECHECK Off --setenv DOTNET_SYSTEM_GLOBALIZATION_INVARIANT 1 --setenv PYTHONDONTWRITEBYTECODE 1 \
        --setenv ORDINARY 1500 --setenv LARGE 60 --setenv KILLED 18 bash "$here/rehearse-tight.sh" inside "$part" "$work"
}
wrong=0; untried=
bad() { echo "WRONG $*"; wrong=$((wrong + 1)); }
# judge MACHINE CODE: whether all that is not as it has to be is a step of large-kill that is over too soon on Linux.
judge() {
    local out="$work/$1/out" said missing
    [ -s "$out/verdict.txt" ] || { bad "machine $1 has no result"; return; }
    said=$(cat "$out"/{lines,host,count}.txt 2>/dev/null | grep -E '^[0-9:]+ (FAIL|BROKEN|LATE|STOOD STILL|SKIPPED|UNSURE) ' | grep -vE "^[0-9:]+ UNSURE large-kill step-($LOOSE) " || true)
    missing=$(grep -E ' (did not show|did not come to its end|does not count|did not say that all)' "$out/verdict.txt" | sed -E "/^ *large-kill did not show:/ { s/ step-($LOOSE)\b//g; / did not show:\$/d }" || true)
    if [ -n "$said$missing" ]; then bad "machine $1: see $work/$1/out"; printf '%s\n' "$said" "$missing" | sed '/^$/d; s/^/      /' | cut -c1-400 | head -n 30; return; fi
    case "$2" in
        0) ;;
        40) [ "$1" = C ] || { bad "machine $1 ended with 40, and nothing says why"; return; }
            untried=$(grep -hoE "UNSURE large-kill step-($LOOSE) " "$out/lines.txt" | sed 's/UNSURE large-kill step-//' | sort -u | tr -d '\n')
            [ -n "$untried" ] || { bad "machine $1 ended with 40, and nothing says why"; return; } ;;
        *) bad "machine $1 ended with $2, and nothing says why"; return ;;
    esac
    echo "ok    machine $1: $(grep -cE '^[0-9:]+ PASS ' "$out/lines.txt") points in $(grep -cE '^[0-9:]+ ENDED ' "$out/lines.txt") cases, and the count"
}
# give MACHINE CASES: a folder for it, as the workflow makes one.
give() {
    mkdir -p "$work/$1"/{files,known,disks/SLOW,disks/SMALL}; cp -r "$work"/run/{v010,v013,v016} "$work"/files/. "$work/$1/files/"; cp "$work"/known/* "$work/$1/known/"
    awk -v m="$1" -v c="$2" '$1 == m && $2 ~ c' "$here/cases.txt" > "$work/$1/files/cases.txt"
}

echo "=== The stores, from $(date +%T)"
if ! box stores > "$work/stores.txt" 2>&1; then tail -n 5 "$work/stores.txt"; echo "This rehearsal is RED: stores.sh ended with a fault. See $work"; exit 1; fi
size=$(stat -c %s "$work/big.db"); disk=$((size * 28216664 / 7186612 / 4096 * 4096))
echo "      the large store has $size bytes, and its disk $disk"
[ "$disk" -lt 2800000000 ] || { echo "rehearse-tight.sh: the disk would take too much memory" >&2; exit 2; }

echo "=== Machine C on a disk with the same room as in Windows, from $(date +%T)"
give C '^large-(100|kill)$'; ln "$work/big.db" "$work/C/big.db"
code=0; box C --size "$disk" --tmpfs "$work/C/disks/SLOW" > "$work/C.txt" 2>&1 || code=$?; judge C $code
grep -hoE '(before try [0-9]+: .*|KNOWN P[0-9]+ .*|a second copy is removed between two tries.*)' "$work/C/out/lines.txt" | cut -c1-330 | sed 's/^/      /' || true
# Both numbers have to be there for each try, and no try was begun with less than what was asked for.
tries=$(grep -c ' wanted [a-z]*, ended at ' "$work/C/out/lines.txt" || true); measured=$(grep -cE ' SEEN before try [0-9]+: [0-9]+ bytes are free, and the new version asks for [0-9]+' "$work/C/out/lines.txt" || true)
# One for the update of large-100, and one for the last update of large-kill.
if [ "$tries" -gt 0 ] && [ "$measured" = $((tries + 2)) ]; then echo "ok    the room was measured before each of $tries tries and both whole updates"; else bad "the room was measured $measured times for $tries tries and two updates"; fi

echo "=== Machine B on a disk of 512 MB, from $(date +%T)"
give B '^(leftover|room-v013|room-v010|again)$'
code=0; box B --size 536870912 --tmpfs "$work/B/disks/SMALL" > "$work/B.txt" 2>&1 || code=$?; judge B $code
if grep -hE ' KNOWN P3 leftover ' "$work/B/out/lines.txt" | cut -c1-330; then echo "ok    the known fault P3 was seen, and has its name. It is no pass"; else bad "the known fault P3 was not seen"; fi

if ! grep -qE '^room-v010.hand-refused.* emptied:[0-9a-f]{64}:[0-9a-f]{64} ' "$work/B/out/sums.txt"; then bad "0.1.0 left no log, or was not refused, so nobody has seen which bytes come of it"
elif grep -qE ' PASS room-v010 counted, ' "$work/B/out/count.txt"; then echo "ok    0.1.6 writes the log of 0.1.0 in the store as SQLite does, byte for byte, before it refuses"; else bad "the bytes after a refusal, with the log of 0.1.0: $(grep -hoE 'BYTES: .*' "$work/B/out/count.txt" | head -n 3 | cut -c1-300)"; fi

echo "=== Sending by 0.1.3 after a refusal, from $(date +%T)"
mkdir "$work/disk-send"
if box send --size 536870912 --tmpfs "$work/disk-send" 2>&1 | tee "$work/send.txt"; then echo "ok    sending"; else bad "sending: see $work/send.txt and $work/sends"; fi

echo "=== NOT TRIED here"
if [ -n "$untried" ]; then echo "      an update of the large store that is ended at these steps, which were over too soon: $untried"; fi
echo "      everything in Windows: rights, files that are held, how fast a real disk is, and a second start that goes on from the first after 15 minutes"
if [ $wrong -gt 0 ]; then echo "This rehearsal is RED: $wrong things were wrong. All of it is kept in $work"; exit 1; fi
echo "This rehearsal is GREEN"
