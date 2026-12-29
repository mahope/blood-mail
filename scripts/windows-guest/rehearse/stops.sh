#!/usr/bin/env bash
# Tries both ways to stop that STOPS.md has: rehearse/stops.sh FOLDER WORK [NAME]. FOLDER is scripts/windows-guest. It takes about five minutes, and needs neither
# PowerShell nor QEMU. try.sh, run.sh, public.py, count.py, verdict.py and result.py are the real ones. The guest is rehearse/guest.sh, which only says what a
# guest says, and what GitHub does with the three jobs is done here: with `fail-fast` a job that fails ends the other two.
#   local   something is wrong with one machine. It is red, what needs that case is skipped, its other cases and the other two machines come to their end
#   all     something can be wrong for all of them. All three are ended at once, and nothing of that machine is kept
set -uo pipefail
here="$(cd "$1" && pwd)"; mkdir -p "$2"; top="$(cd "$2" && pwd)/stops"; only="${3:-}"; rm -rf "$top"; mkdir "$top"; umask 077; wrong=0; begun=0; seen=0
grep -q '^      fail-fast: true$' "$here/../../.github/workflows/windows-guest.yml" || { echo "WRONG stops: the workflow does not end the others when a job fails"; exit 1; }

# Three machines with four cases each. `week` needs `letters`, and the others need nothing.
base="$top/base"; mkdir -p "$base/files" "$base/known"; echo x > "$base/files/v013.db"; echo x > "$base/big.db"
for m in A B C; do printf "$m  %-8s 4  %-14s %s\n" letters - "names becomes" week off,needs:letters names damaged - names link - folder-works; done > "$top/cases.txt"
# Something that can be pushed to.
git init -q --bare "$top/source.git"; git init -q "$top/tree"
push() { git -C "$top/tree" -c user.name=Nobody -c user.email=nobody@example.test commit -q --allow-empty -m "$1" && git -C "$top/tree" push -q "$top/source.git" HEAD:refs/heads/try/windows-guest; }
# A server that answers by the number of the question and not by the clock: ANSWERS has a y for each that it answers and an n for each that it does not, over and over.
# So a slow computer asks later, and never gets another answer. The numbers stand in the folder of the machine.
mkdir "$top/shy"; cat > "$top/shy/git" <<'END'
#!/usr/bin/env bash
echo x >> questions.txt; n=$(wc -l < questions.txt); [ "${ANSWERS:$(((n - 1) % ${#ANSWERS})):1}" = y ] || exit 128
printf '%s\trefs/heads/%s\n' "$PUSHED" "$BRANCH"
END
chmod 700 "$top/shy/git"
push first; first=$(git -C "$top/tree" rev-parse HEAD)

# trial NAME KIND CODE [NAME=VALUE...]: KIND is held, local or all. What goes wrong is only for machine B, or the one in `who`, and CODE is what verdict.py says of
# it, or - when nobody can know it. With `looks` there is a case that is only looked at, and that needs more minutes than the others: `mins`.
trial() {
    local name=$1 kind=$2 want=$3 m k times said= began=$SECONDS failed= ended=success got over=0 bad=${who:-B}; shift 3
    [ -z "$only" ] || [ "$only" = "$name" ] || return 0
    begun=$((begun + 1))
    local at="$top/$name"; declare -A job code; mkdir -p "$at/results"
    for m in A B C; do
        cp -r "$base" "$at/$m"; grep "^$m " "$top/cases.txt" > "$at/$m/files/cases.txt"
        if [ -n "${looks:-}" ] && [ $m = B ]; then echo "B  owners  3  look" >> "$at/$m/files/cases.txt"; fi
        local more=(STOPS=); if [ $m = "$bad" ]; then more+=("$@"); fi
        env REHEARSAL="$here/rehearse/host.sh" GUEST_BASH="$here/rehearse/guest.sh" PAUSE=0.1 LOOK=1 STILL=4 SLOW_START=8 GITHUB_OUTPUT="$at/$m.output" "${more[@]}" "$here/try.sh" "$at/$m" $m "${mins:-5}" > "$at/$m.txt" 2>&1 & job[$m]=$!
    done
    if [ -n "${meanwhile:-}" ]; then sleep 1.5; eval "$meanwhile"; fi
    # GitHub, with `fail-fast`.
    while [ $over -lt 3 ]; do
        for m in A B C; do
            if [ -n "${code[$m]:-}" ] || kill -0 "${job[$m]}" 2>/dev/null; then continue; fi
            k=0; wait "${job[$m]}" || k=$?; code[$m]=$k; over=$((over + 1))
            if [ $k != 0 ] && [ -z "$failed" ]; then failed=$m; for k in A B C; do if [ -z "${code[$k]:-}" ]; then kill -TERM "${job[$k]}" 2>/dev/null; fi; done; fi
        done
        sleep 0.1
    done
    [ -z "$failed" ] || ended=failure
    for m in A B C; do
        REHEARSAL=yes "$here/try.sh" off "$at/$m" || said="$said a machine still runs;"
        for k in run machine; do if [ -s "$at/$m/$k.pid" ] && pgrep -g "$(cat "$at/$m/$k.pid")" > /dev/null; then said="$said something of $m still runs;"; fi; done
        if ! grep -qs breach=yes "$at/$m.output"; then mkdir "$at/results/results-$m"; cp "$at/$m/out/verdict.txt" "$at/results/results-$m/" 2>/dev/null || true; fi
    done
    k=0; python3 -I "$here/result.py" "$at/results" $ended 200 > "$at/result.txt" || k=$?
    has() { grep -qE "$2" "$at/$1/out/lines.txt" || said="$said $1 does not say $2;"; }
    lacks() { if grep -qE "$2" "$at/$1/out/lines.txt"; then said="$said $1 says $2;"; fi; }
    got=$(tail -n 1 "$at/$bad/out/verdict.txt")
    # How often nobody answered one time, and two times in a row. Without this a trial in which nothing was asked would look right too.
    if [ -n "${mutes:-}" ]; then
        times="$(grep -c "SEEN nobody said .* 1 times in a row$" "$at/$bad/out/host.txt") $(grep -c "SEEN nobody said .* [2-9] times in a row$" "$at/$bad/out/host.txt")"
        case "$mutes:$times" in alone:[01]" "*|alone:*" "[1-9]*|two:*" "0) said="$said nobody answered another number of times than it has to be: $times;" ;; esac
    fi
    case $kind in
        held) [ $k = 0 ] && grep -q '^GREEN' "$at/result.txt" || said="$said all of it is not green;" ;;
        *) [ $k = 1 ] && ! grep -q '^GREEN' "$at/result.txt" || said="$said all of it is not red;" ;;
    esac
    if [ $kind = local ]; then
        [ "${code[*]}" = "0 0 0" ] || said="$said a job failed: ${code[*]};"
        for m in A B C; do [ $m = "$bad" ] || [[ "$(tail -n 1 "$at/$m/out/verdict.txt")" == "HELD, machine $m: "* ]] || said="$said $m did not come to its end;"; done
        [[ "$got" == "RED, $want: "* ]] || said="$said $bad says: $got;"
        [ -z "${stopped:-}" ] || grep -qE "$stopped" "$at/$bad/out/stopped.txt" 2>/dev/null || said="$said $bad was not stopped by itself;"
        # Unless the machine itself is gone, all that does not need the case is tried, and nothing begins twice.
        if [ "${gone:-}" != yes ]; then lacks B 'BEGINS week'; has B 'SKIPPED week,'; has B 'ENDED damaged'; [[ "$*" == *link:* ]] || has B 'ENDED link'; has B 'ALL CASES DONE'; lacks B ' turn 2'; fi
    fi
    if [ $kind = all ]; then
        [ "$failed" = B ] && grep -qs breach=yes "$at/B.output" || said="$said B did not end the others;"
        for m in A C; do lacks $m 'ALL CASES DONE'; [[ "$(tail -n 1 "$at/$m/out/verdict.txt")" == RED* ]] || said="$said $m is not red;"; done
        [ $want = - ] || [[ "$got" == "RED, $want: "* ]] || said="$said B says: $got;"
        [ $((SECONDS - began)) -lt 25 ] || said="$said it took $((SECONDS - began)) s;"
    fi
    seen=$((seen + 1))
    if [ -n "$said" ]; then wrong=$((wrong + 1)); echo "WRONG stops $name:$said See $at"; else echo "right stops $name: $kind, ${code[A]} ${code[B]} ${code[C]}, $((SECONDS - began)) s, $(tail -n 1 "$at/result.txt")"; rm -rf "$at"; fi
}

trial held held 0
# ---- one machine is red, and the others go on
trial fail local 10 STOPS=letters:FAIL
trial unsure local 40 STOPS=letters:UNSURE
trial broken local 20 STOPS=letters:BROKEN
trial late local 30 STOPS=letters:LATE
trial stands local 30 STOPS=letters:stands
trial cutoff local 30 STOPS=letters:cutoff
trial two local 10 "STOPS=letters:UNSURE link:FAIL"
# Windows was there two times and nothing was begun, but not in a row. And then in a row.
trial idle local 10 STOPS=letters:FAIL "SILENT=1 3"
gone=yes trial idletwo local 30 "SILENT=1 2"
gone=yes stopped='no clean state' trial programs local 20 STOPS=letters:programs
gone=yes stopped='no clean state' trial stores local 20 STOPS=letters:stores
who=C gone=yes stopped='the large store cannot be opened or closed' trial slowopen local 20 HOST_FAULT=slowopen STOPS=letters:BROKEN
who=C gone=yes stopped='the large store cannot be opened or closed' trial slowclose local 20 HOST_FAULT=slowclose STOPS=letters:BROKEN
gone=yes trial dead local 30 HOST_FAULT=dead
gone=yes trial twice local 30 "STOPS=letters:stands" HOST_FAULT=stuck
# ---- all three are ended at once. EACH makes the other two take longer than it takes to end them.
export EACH=6
trial network all 20 HOST_FAULT=network
trial netguest all 20 STOPS=letters:network
trial sums all 20 STOPS=letters:sums
trial blind all 20 HOST_FAULT=blind
trial gone all - HOST_FAULT=gone
trial silent all - HOST_FAULT=silent EACH=0.5
trial lies all - HOST_FAULT=lies EACH=0.5
export EACH=3
trial same held 0 REMOTE="$top/source.git" PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6
looks=yes mins=15 trial looked held 0
# After all cases of B, and while the others still work.
looks=yes mins=15 who=B trial looksums all 20 EACH=0.5 LOOKS=sums
# Nobody answers. That is no other answer, so it goes on, and the job `nothing was published` has to know it.
trial noanswer held 0 REMOTE="$top/none.git" PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6
meanwhile='git -C "$top/tree" push -q "$top/source.git" HEAD:refs/tags/v0.1.6' trial tag all 20 REMOTE="$top/source.git" PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6
git -C "$top/tree" push -q "$top/source.git" :refs/tags/v0.1.6 2>/dev/null
# But not when nobody answers for longer.
trial silence all 20 REMOTE="$top/none.git" PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6 ASK=1 QUIET_FOR=4
# Every other question has no answer. However often that is, it is never two times in a row, so it is nothing. Two in a row are all that it takes here, and no time.
# When time has to pass too, nobody answering at all is nothing before it has: ten minutes, which none of this takes.
mutes=alone trial hiccup held 0 PATH="$top/shy:$PATH" ANSWERS=ny REMOTE=nowhere PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6 ASK=1 QUIET=2 QUIET_FOR=0
mutes=two trial hiccuptwo all 20 PATH="$top/shy:$PATH" ANSWERS=ynn REMOTE=nowhere PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6 ASK=1 QUIET=2 QUIET_FOR=0
mutes=two trial hiccuplong held 0 PATH="$top/shy:$PATH" ANSWERS=n REMOTE=nowhere PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6 ASK=1 QUIET=2
meanwhile='push second' trial pushed all 20 REMOTE="$top/source.git" PUSHED="$first" BRANCH=try/windows-guest TAG=v0.1.6
# In the middle of a start, and no other start comes after it.
second=$(git -C "$top/tree" rev-parse HEAD); export EACH=4
meanwhile='sleep 9; push third' trial midway all 20 REMOTE="$top/source.git" PUSHED="$second" BRANCH=try/windows-guest TAG=v0.1.6 ASK=1
if [ $begun = 0 ] || [ $begun != $seen ]; then wrong=$((wrong + 1)); echo "WRONG stops: only $seen of $begun came to their end"; fi
if [ $wrong -gt 0 ]; then echo "$wrong things are wrong with how it stops, see $top"; exit 1; fi
rm -rf "$top"; echo "one machine that is red lets the others go on, and what can be wrong for all of them ends all three"
