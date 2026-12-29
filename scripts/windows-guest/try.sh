#!/usr/bin/env bash
# What the workflow runs, so that no guest is left running when GitHub ends a step.
#   try.sh WORK A|B|C MINUTES   run.sh, and what the end of it means for the other two machines: see STOPS.md
#   try.sh off WORK             turns off whatever is left. The workflow does this before it keeps anything, however the trial ended
# GitHub tells only the first process of a step that it has to end, and waits for no other. So this one passes it on.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
off() {
    local p k
    # First the script and all that it has started, so that nothing of it starts the machine again. Each of the two leads a group of its own.
    for k in run machine; do
        p=$(cat "$1/$k.pid" 2>/dev/null || true); [[ "$p" =~ ^[0-9]+$ ]] || continue
        kill -9 -- "-$p" 2>/dev/null || true
    done
    # The rehearsal has none, and leaves those of others alone.
    [ -z "${REHEARSAL:-}" ] || return 0
    # One that was just started has not said its number yet. Nothing else on this computer is called so.
    pkill -9 -f '^qemu-system-x86_64 ' 2>/dev/null || true
    for k in $(seq 50); do pgrep -f '^qemu-system-x86_64 ' > /dev/null || return 0; sleep 0.1; done
    echo "a machine still runs"; return 1
}
if [ "${1:-}" = off ]; then off "$2"; exit; fi
work=$1; rm -f "$work/run.pid" "$work/machine.pid"
setsid "$here/run.sh" "$@" & run=$!; echo "$run" > "$work/run.pid"
ended() { trap '' INT TERM HUP; echo "this step was ended from outside, so the machine is turned off"; off "$work"; exit 1; }
trap ended INT TERM HUP
code=0; wait "$run" || code=$?
# When this fails, the workflow ends the other two machines at once. That is for what can mean that the ground under all of them is not sure, and for every end
# that is not one of those that run.sh and verdict.py have together.
all_stop() { echo "::error::machine $2 ends all three: $1"; echo "breach=yes" >> "${GITHUB_OUTPUT:-/dev/null}"; exit 1; }
if [ -e "$work/out/breach.txt" ]; then all_stop "something is wrong that can be wrong for all of them. See its log" "$2"; fi
last=$(tail -n 1 "$work/out/verdict.txt" 2>/dev/null || true)
case "$code" in
    0) [[ "$last" == "HELD, machine $2: "* ]] || all_stop "it ended with 0, and does not say that it held" "$2" ;;
    # This one is red, and so is all of the trial, because result.py wants three that held. The others are independent, and go on.
    10|20|30|40) [[ "$last" == "RED, $code: "* && "$last" != *"was not finished"* ]] || all_stop "it ended with $code, and says something else" "$2"; echo "::error::machine $2 is $last" ;;
    *) all_stop "it ended with $code, and nobody knows what that means" "$2" ;;
esac
