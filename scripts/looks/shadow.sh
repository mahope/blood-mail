#!/bin/bash
# shadow.sh BEFORE: the tests of the engine, first with the file from before. Without a network.
set -uo pipefail
bad=0
if curl -s -m 5 -o /dev/null https://example.com; then echo "there is a network" >&2; exit 1; fi
if sudo -n true 2> /dev/null; then echo "it can be root" >&2; exit 1; fi
if [ -n "${ENGINE_FULL:-}" ]; then
    echo "== everything, in full"
    time blood test engine --release || bad=1
    exit $bad
fi
blood check || exit 1
cp engine/decor.blood after
cp "$1" engine/decor.blood
echo "== before: this one has to be red"
blood test engine -k "blurred no wider" > /dev/null; time blood test engine -k "blurred no wider"
echo "it ended with $?"
time blood test engine -k "a long shadow"
echo "it ended with $?"
mv after engine/decor.blood
git diff --stat
echo "== after"
blood test engine -k "blurred no wider" > /dev/null; time blood test engine -k "blurred no wider" || bad=1
time blood test engine -k "a long shadow" || bad=1
echo "== all of the engine"
time blood test engine || bad=1
echo "== all of drawn"
time blood test drawn || bad=1
exit $bad
