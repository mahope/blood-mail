#!/usr/bin/env bash
# Tries what is said of the screen, what happens when nothing can be written, and what may be kept: rehearse/kept.sh FOLDER WORK. FOLDER is
# scripts/windows-guest. It takes a few seconds, and needs neither PowerShell nor QEMU. The functions are those of run.sh, and the step is that of the workflow.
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

# The step of the workflow that looks at what will be kept, as it stands there.
awk -v n="      - name: Look at what will be kept" '$0 == n { f = 1; next } f && /^      - / { exit } f && /^        run: \|/ { r = 1; next } r && /^          / { print substr($0, 11); next } r && NF { exit }' "$flow" > keep.sh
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
if [ $wrong -gt 0 ]; then echo "$wrong things are wrong with what is kept, see $work"; exit 1; fi
cd /; rm -rf "$work"; echo "nothing but text is kept, and no picture is"
