#!/usr/bin/env bash
# Tries what is said of the screen, what happens when nothing can be written, what may be kept, and what of the steps before the trial ends one machine or all three:
# rehearse/kept.sh FOLDER WORK. FOLDER is scripts/windows-guest. It takes a few seconds, and needs neither PowerShell nor QEMU. The functions are those of run.sh, and the
# steps are those of the workflow, with programs in the place of git, gh, curl and sudo that only look like them.
set -uo pipefail
here="$(cd "$1" && pwd)"; mkdir -p "$2"; work="$(cd "$2" && pwd)/kept"; rm -rf "$work"; mkdir "$work"; cd "$work" || exit 1; umask 077
flow="$here/../../.github/workflows/windows-guest.yml"; wrong=0
right() { echo "right kept: $1"; }
bad() { wrong=$((wrong + 1)); echo "WRONG kept: $*"; }
picture_of() { python3 -I -c 'import sys; w, h = 1280, 800; b = bytearray(bytes([0, 120, 215]) * (w * h)); b[:int(sys.argv[2])] = bytes(int(sys.argv[2])); open(sys.argv[1], "wb").write(b"P6\n%d %d\n255\n" % (w, h) + b)' "$1" "$2"; }

# The functions of run.sh, with something that makes a picture where QEMU would.
{
    printf 'set -euo pipefail; here=%q; mkdir -p out; : > out/lines.txt; : > out/host.txt; : > quiet.raw; died=; exec 2> errors.txt; at=; set -E; trap "at=\\$LINENO" ERR\n' "$here"
    sed -n '/^tell() /,/^blind() /p;/^picture() {/,/^}/p;/^breach() /,/^suspects() /p;/^shown=0/,/^}/p' "$here/run.sh"
    echo 'raw=quiet.raw; sleep() { :; }; mon() { [ ! -e next.ppm ] || cp next.ppm screen.ppm; }'
} > parts.sh
at_all() { rm -rf out quiet.raw screen.* filter.died; bash -c ". ./parts.sh; $1" > said.txt; }

picture_of next.ppm 0; picture_of other.ppm 38400
at_all 'picture turn-1; picture turn-1; mv other.ppm next.ppm; picture still-1-1'; code=$?
wants='the screen turn-1: 1280 x 800, average colour 0 120 215, nothing to compare it with
the screen turn-1: 1280 x 800, average colour 0 120 215, 0 percent changed since the one before
the screen still-1-1: 1280 x 800, average colour 0 118 212, 2 percent changed since the one before'
if [ $code = 0 ] && [ "$(cut -c13- out/screen.txt)" = "$wants" ] && [ "$(cut -c13- said.txt)" = "$(tail -n 1 <<< "$wants")" ]; then right "the screen is told in numbers"; else bad "the screen: $code, $(cat out/screen.txt)"; fi
if [ -z "$(find . -name '*.png' -o -name 'screen.ppm')" ] && [ -z "$(find out -type f ! -name lines.txt ! -name host.txt ! -name screen.txt)" ]; then right "no picture is left"; else bad "a picture is left"; fi
# A name that nobody knows is not shown, one that is no picture says nothing, and neither stops anything.
at_all 'picture MARKED; echo MARKED > next.ppm; picture stuck-1; rm next.ppm; picture stuck-1; echo on'; code=$?
if [ $code = 0 ] && [ "$(cat said.txt)" = on ] && ! grep -rq MARKED out; then right "a fault in it stops nothing"; else bad "a fault in it: $code, $(cat said.txt)"; fi

# public.py does not work, and then no line can be written either, as on a full disk. A folder with the name of the file does the same. It is found all
# the same, before anybody waits.
mkdir broken; echo 'raise SystemExit(1)' > broken/public.py
for x in "" 'rm out/host.txt; mkdir out/host.txt; ln -s /none/such filter.died;'; do
    at_all "$x here=\$PWD/broken; echo MARKED > quiet.raw; if suspects; then echo found; fi; watch; echo on"; code=$?
    if [ $code = 1 ] && grep -qx found said.txt && ! grep -qx on said.txt && ! grep -rqs MARKED out said.txt && grep -q 'could not be looked at' out/breach.txt; then right "nothing is looked at any more, and all of it stops${x:+, also on a full disk}"; else bad "public.py does not work${x:+, on a full disk}: $code, $(cat said.txt)"; fi
done
# A line of the guest that cannot be written down.
at_all 'rm out/lines.txt; mkdir out/lines.txt; echo "12:00:00 BEGINS letters turn 1" > quiet.raw; if suspects; then echo found; fi; watch; echo on'; code=$?
if [ $code = 1 ] && grep -qx found said.txt && ! grep -qx on said.txt; then right "a line that cannot be written down stops all of it"; else bad "a line that cannot be written down: $code, $(cat said.txt)"; fi

# The machine is cut off when the guest asks for it, by the real cutter.py. A cut counts when it was done, however long the script needs afterwards, and never because it
# was about to be done. cuts NAME SECONDS-BEFORE SECONDS-AFTER HOW WHY: the two are how long cutter.py waits before and after it ends the machine, and HOW is what the machine does.
sed -n '/^cutter=; cutter_off() /p;/^was_cut() {/,/^}/p' "$here/run.sh" >> parts.sh; grep -q '^was_cut() {' parts.sh || bad "was_cut was not found"
cuts() {
    mkdir slow; sed "s/^            cut()/            time.sleep($2); cut()/; s/^    sys.exit(0)/    time.sleep($3); sys.exit(0)/" "$here/cutter.py" > slow/cutter.py
    rm -f cut-* port; : > port
    at_all "unset -f sleep; setsid bash -c '$4' & pid=\$!; python3 slow/cutter.py port \$pid & cutter=\$!; echo '12:00:00 CUT cut-01-v013 changed' > port
        ended=0; wait \$pid 2>/dev/null || ended=\$?; was_cut 1 \$ended '$5'; cutter_off; [ -z \"\$landed\" ] || echo a cut"; code=$?
    rm -r slow; [ $code = 0 ] || bad "$1: it ended with $code, $(cat errors.txt)"
}
lands() { cuts "$@"; if grep -q ' PASS cut-01-v013 landed, .* at the step changed$' out/host.txt && grep -qx "a cut" said.txt; then right "$1"; else bad "$1: $(cat said.txt)"; fi; }
misses() { cuts "$@"; if ! grep -q landed out/host.txt said.txt && ! grep -qx "a cut" said.txt && grep -q ' was to be cut off, and it ended in another way' out/host.txt; then right "$1"; else bad "$1: $(cat said.txt)"; fi; }
lands "a cut counts" 0 0 'sleep 20' ''
lands "a cut counts, also when the script needs a second more" 0 1 'sleep 20' ''
misses "a mark is no cut when the machine has ended by itself" 1 0 'sleep 0.5' ''
misses "a mark is no cut when the machine has ended with a fault" 1 0 'sleep 0.5; exit 3' ''
misses "a mark is no cut when something else has ended the machine" 1 0 'sleep 0.5; kill -9 $$' ''
misses "a mark is no cut when the machine was turned off because the time was over" 0 0 'sleep 20' 'the time for all of it is over'

# The step of the workflow that looks at what will be kept, as it stands there.
script() { awk -v n="      - name: $1" '$0 == n { f = 1; next } f && /^      - / { exit } f && /^        run: \|/ { r = 1; next } r && /^          / { print substr($0, 11); next } r && NF { exit }' "$flow"; }
script "Look at what will be kept" > keep.sh
grep -q 'ok=yes' keep.sh || bad "the step of the workflow was not found"
# A computer without `file` gets something that is enough for this.
if ! command -v file > /dev/null; then
    mkdir tools; cat > tools/file <<'SH'
#!/usr/bin/env bash
shift 2; for f in "$@"; do if [ ! -s "$f" ]; then echo inode/x-empty; elif head -c 4 "$f" | grep -qa PNG; then echo image/png; elif LC_ALL=C grep -qaP '[^\x09\x0a\x0d\x20-\x7e]' "$f"; then echo application/octet-stream; else echo text/plain; fi; done
SH
    chmod 700 tools/file; export PATH="$work/tools:$PATH"
fi
look() { rm -f output; RUNNER_TEMP="$work/temp" GITHUB_OUTPUT="$work/output" bash -e keep.sh > look.txt 2>&1 && grep -qsx ok=yes output; }
fresh() { rm -rf temp; mkdir -p temp/w/out; o=temp/w/out; echo x | sha256sum | cut -d' ' -f1 > temp/w/closed; echo "12:00:00 ALL CASES DONE" > $o/lines.txt; : > $o/host.txt; }
refuse() { if look; then bad "$1 is kept"; else right "$1 is not kept"; fi; fresh; }
fresh; if look; then right "text is kept"; else bad "what has to be kept is not, so the rest shows nothing"; fi
printf '\x89PNG\r\n\x1a\n\0\0\0\rIHDR' > one.png; head -c 3000000 /dev/urandom > disk.img
cp one.png $o/turn-1.png; refuse "a picture"
cp one.png $o/turn-1.txt; refuse "a picture with the name of a text"
echo x > $o/some.txt; refuse "something of the draft"
cp disk.img $o/out.img; refuse "a disk"
cp disk.img $o/disk.txt; refuse "a disk with the name of a text"
ln -s "$work/disk.img" $o/out.img; refuse "a link to a disk"
ln -s "$work/said.txt" $o/more.txt; refuse "a link with the name of a text"
mkdir $o/more; refuse "a folder"
if [ "$(grep -cE '^          path: \$\{\{ runner\.temp \}\}/w/out$' "$flow")" = 1 ] && [ "$(grep -c 'uses: actions/upload-artifact@' "$flow")" = 1 ] && ! grep -qiE 'actions/cache|cache:' "$flow"; then right "only out is kept"; else bad "the workflow keeps something else"; fi

# The steps before the trial. before NAME LOCAL|ALL|GOES STEP [NAME=VALUE...]: LOCAL sets ENDED or fails without `doubt` in a step that may, and ALL fails.
mkdir fakes; cat > fakes/any <<'SH'
#!/usr/bin/env bash
me=$(basename "$0"); case " ${NOT:-} " in *" $me "*) exit 1 ;; esac
case "$me $*" in
    "date +%s") if [ -n "${DAY:-}" ]; then echo "$DAY"; else /usr/bin/date +%s; fi ;;
    "date "*|date) /usr/bin/date "$@" ;;
    "git fetch "*) case " ${NOT:-} " in *" fetch "*) exit 1 ;; esac ;;
    "git rev-parse HEAD") echo "${HEAD:-$GITHUB_SHA}" ;;
    "git ls-remote "*) printf '%s\trefs/heads/try/windows-guest\n' "$GITHUB_SHA" ;;
    "gh api "*/releases/latest*) echo "${NOW:-$LATEST}" ;;
    "gh api "*/git/ref/*) echo "$GITHUB_SHA" ;;
    "gh api -H "*) echo x ;;
    "gh api "*/releases/*) printf '{"draft":%s,"tag_name":"v0.1.6","published_at":null,"assets":[{"name":"mail-0.1.6-windows-x64.tar.gz","id":1},{"name":"mail-0.1.6-linux-x64.tar.gz","id":2},{"name":"update.txt","id":3}]}' "${HIDDEN:-true}" ;;
    "gh release download "*) case " ${NOT:-} " in *" public "*) exit 1 ;; esac; mkdir -p "${@: -1}"; for k in windows linux; do echo x > "${@: -1}/mail-${3#v}-$k-x64.tar.gz"; done; echo x > "${@: -1}/update.txt" ;;
    "jq -e "*) grep -q "\"draft\":true" "${@: -1}" ;;
    "jq -r "*) echo 1 ;;
    "sha256sum -c"*) cat > /dev/null; [ "${SUMS:-good}" = good ] ;;
    "sha256sum "*) for f in "${@:-}"; do echo "$(printf '%064d' 0)  $f"; done ;;
    "tar "*) d="${*: -1}"; mkdir -p "$d"; case "$d" in ../*) echo x > "$d/mail.exe" ;; *) mkdir "$d/m"; echo x > "$d/m/mail"; chmod 700 "$d/m/mail" ;; esac ;;
    "curl "*) for ((i = 1; i < $#; i++)); do case "${!i}" in -sfo) i=$((i + 1)); echo x > "${!i}" ;; esac; done ;;
esac
SH
chmod 700 fakes/any; for x in date git gh jq sha256sum tar curl unzip sudo ls sleep; do ln -s any fakes/$x; done
before() {
    local name=$1 want=$2 step=$3 at="$work/step" code=0 got; shift 3
    rm -rf "$at"; mkdir -p "$at/tree" "$at/temp/w"; : > "$at/env"; : > "$at/output"; script "$step" > "$at/step.sh"
    [ -s "$at/step.sh" ] || { bad "the step was not found: $step"; return; }
    (cd "$at/tree" && env PATH="$work/fakes:$PATH" GITHUB_ENV="$at/env" GITHUB_OUTPUT="$at/output" RUNNER_TEMP="$at/temp" GITHUB_SHA=$(printf '%040d' 1) GITHUB_RUN_ATTEMPT=1 GITHUB_WORKSPACE="$here/../.." GH_REPO=a/b MACHINE=B \
        BEGAN="$(date +%s)" DRAFT=1 LATEST=v0.1.3 SUM_WINDOWS="$(printf '%064d' 0)" SUM_LINUX="$(printf '%064d' 0)" SUM_UPDATE="$(printf '%064d' 0)" "$@" bash -e "$at/step.sh") > "$at/said.txt" 2>&1 || code=$?
    got=GOES; if grep -qx ENDED=yes "$at/env"; then got=LOCAL; fi
    if [ $code != 0 ]; then
        got=ALL; if awk -v n="      - name: $step" '$0 == n { f = 1; next } f && /^      - / { exit } f' "$flow" | grep -q 'continue-on-error: true' && ! grep -qx doubt=yes "$at/output"; then got=LOCAL; fi
    fi
    if [ "$got" = "$want" ]; then right "before the trial, $name: $got"; else bad "before the trial, $name: $got and not $want, with $code: $(tail -n 2 "$at/said.txt")"; fi
}
may="See that this may be tried"; get="Fetch the releases, and the draft of 0.1.6"
before "the mail is young enough" GOES "Say when this began" DAY=1801245599
before "the mail is too old" ALL "Say when this began" DAY=1801245600
if [ "$(sed -n 's/^LAST=//p' "$here/clock.sh")" = 1801245600 ] && "$here/clock.sh" day 1801245599 2>/dev/null && ! "$here/clock.sh" day 1801245600 2>/dev/null && [ "$(date -u -d @1801245600 "+%F %H")" = "2027-01-29 18" ]; then right "clock.sh has the same day"; else bad "clock.sh has another day than the workflow"; fi
before "all is well" GOES "$may"
before "it came too late" LOCAL "$may" BEGAN=$(($(date +%s) - 241 * 60))
before "something was published" ALL "$may" NOW=v0.1.6
before "a second attempt" ALL "$may" GITHUB_RUN_ATTEMPT=2
before "the source is there" GOES "Fetch the source"
before "the source could not be fetched" LOCAL "Fetch the source" NOT=fetch
before "the source is another" ALL "Fetch the source" HEAD=another
before "all files are there" GOES "$get"
before "a public release could not be fetched" LOCAL "$get" NOT=public
before "Python could not be fetched" LOCAL "$get" NOT=curl
before "a release could not be unpacked" LOCAL "$get" NOT=tar
before "a sum is another" ALL "$get" SUMS=bad
before "the draft is no draft" ALL "$get" HIDDEN=false
before "the draft could not be read" ALL "$get" NOT=gh
before "the machine is ready" GOES "Prepare the machine"
before "a package could not be installed" LOCAL "Prepare the machine" NOT=sudo
before "Windows could not be fetched" LOCAL "Prepare the machine" NOT=curl
before "Windows is another file" ALL "Prepare the machine" SUMS=bad
before "the stores could not be made" LOCAL "Make the stores with invented mail"
before "only this machine could not be prepared" LOCAL "See whether only this machine ends" DOUBT=
before "it can be wrong for all of them" ALL "See whether only this machine ends" DOUBT=yes
before "GitHub does not take the key back" ALL "Give the key back" NOT=sleep
# What comes after a machine that has ended is skipped, but for the key, which is given back always, and what looks for a guest.
left=$(awk '/^  guest:/ { g = 1; next } g && /^  [a-z]/ { exit } g && /^      - name: / { if (n != "" && !ok) print n; n = substr($0, 15); ok = 0 } g && /^        if: .*env\.ENDED != .yes./ { ok = 1 } END { if (!ok) print n }' "$flow")
if [ "$left" = "$(printf '%s\n' "$may" "Give the key back" "See that no guest runs any more")" ]; then right "what comes after a machine that has ended is skipped"; else bad "these steps go on after a machine has ended: $left"; fi
if [ $wrong -gt 0 ]; then echo "$wrong things are wrong with what is kept, see $work"; exit 1; fi
cd /; rm -rf "$work"; echo "nothing but text is kept, and no picture is"
