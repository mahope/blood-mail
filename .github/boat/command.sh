# One of three fixed parts of the job `check` in ci.yml. All three must be green for the same commit. Every step runs, also after a red one.
T0=$(date +%s)
set -uo pipefail
# Only the programs of the system, so what else a machine has on its path is not part of the test.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
v=; for x in 20 19 18 17 16; do command -v clang-$x >/dev/null && v=$x && break; done
if [ -z "$v" ]; then sudo apt-get update -qq; for x in 19 18 17 16; do sudo apt-get install -y -qq --no-install-recommends clang-$x lld-$x libc6-dev >/dev/null 2>&1 && v=$x && break; done; fi
[ -n "$v" ] || { echo "no clang"; exit 9; }
export BLOOD_CC=$(command -v clang-$v) BLOOD_JOBS=6 BLOOD_CACHE_MB=8000 BLOOD_ALL_MB=30000 RUNNER_TEMP=$HOME/tmp TERM=dumb; mkdir -p "$RUNNER_TEMP"
umask 022; ulimit -c 0
"$BLOOD_CC" --version | head -1; nproc; free -g | sed -n 2p
# This machine has the headers of a desktop, and the one in CI does not. With them, ui emits inline assembly that the test compiler refuses.
sudo mv /usr/include/wayland-client.h /usr/include/xkbcommon /usr/include/xcb /usr/include/fontconfig /var/tmp/ 2>/dev/null || true
p=$(bash scripts/install-blood.sh) || exit 9; export PATH="$p:$PATH"; blood --version
f=0; t() { n=$1; shift; s=$(date +%s); rc=0; "$@" >"$UD/$n.txt" 2>&1 || rc=$?; echo "$n exit $rc ($(( $(date +%s) - s )) s)"; [ $rc = 0 ] || { f=1; tail -40 "$UD/$n.txt" | cut -c1-300; }; }
echo "install exit 0 ($(( $(date +%s) - T0 )) s)"
# The split follows measured time. A package that is in no part, or in two, is an error in every part.
P1="sync place terminal actions hub mcp aside devices engine drawn"
P2="app look store daemon editor"
P3="core safe extract upload tray compose imap smtp net jmap oauth own vault share update keep desk movein spell bloodpdf pdf seal program sound"
want=$(sed -n 's/^    packages=(\(.*\))$/\1/p' scripts/test.sh | tr ' ' '\n' | sort); have=$(printf '%s\n' $P1 $P2 $P3 | sort)
[ -n "$want" ] && [ "$want" = "$have" ] || { echo "the parts are not the packages in scripts/test.sh:"; diff <(echo "$want") <(echo "$have"); exit 8; }
mine=P$PART; mine=${!mine}; [ -n "$mine" ] || exit 8
t fetch blood pkg fetch
if [ "$PART" = 3 ]; then
t check blood check
t lock git diff --exit-code package.lock
t disk scripts/disk-test.sh
t labels scripts/labels-test.sh
t release scripts/release-test.sh
t windows-imports python3 scripts/windows-imports.py --test
lint=$(sed -n 's/^    lint=(\(.*\))$/\1/p' scripts/test.sh); [ -n "$lint" ] || exit 8
t lint blood lint $lint
fi
t packages scripts/test.sh $mine; grep -E "^(ok|FAIL) " "$UD/packages.txt" | grep -vE "^(ok|FAIL) +(check|lint) " | tee "$UD/parts.txt" || true
cp build/db/*.log "$UD/" 2>/dev/null || true
[ "$(grep -c "^ok " "$UD/parts.txt")" = "$(echo $mine | wc -w)" ] || { echo "not every package of part $PART is ok"; f=1; }
if [ "$PART" = 3 ]; then
t cli blood build cli --dev -o build/mail
t agent python3 scripts/agent-test.py build/mail
t patched scripts/patched-source.sh "$RUNNER_TEMP/patched"
cd "$RUNNER_TEMP/patched" || exit 1
t patched-check blood check
t patched-app blood test app; grep -oE "passed=[0-9]+" "$UD/patched-app.txt" | tail -1 || true
fi
echo "part $PART done in $(( $(date +%s) - T0 )) s"; exit $f
