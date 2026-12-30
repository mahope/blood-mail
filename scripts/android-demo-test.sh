#!/usr/bin/env bash
# Looks in the finished apps, and not in the code: that the demo cannot use the network and shares nothing with the real app, and that the
# real one has nothing of the demo. Usage: scripts/android-demo-test.sh DEMO.apk ORDINARY.apk...
set -euo pipefail
fail() { echo "android-demo-test: $*" >&2; exit 1; }
sdk=${ANDROID_HOME:-$HOME/android-sdk}
tools=$(find "$sdk/build-tools" -mindepth 1 -maxdepth 1 -name "[0-9]*" | sort -V | tail -n 1)
[ $# -ge 2 ] || fail "name the demo, and at least one other"
id=io.github.mahope.bloodmail
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
# What is in one, as text: its names, its manifest and its classes.
look() {
    "$tools/aapt2" dump badging "$1" > "$work/badge"
    "$tools/aapt2" dump xmltree "$1" --file AndroidManifest.xml > "$work/manifest"
    unzip -l "$1" | awk '{print $4}' > "$work/files"
    unzip -p "$1" "classes*.dex" | strings > "$work/classes"
    grep -q "Bridge;" "$work/classes" || fail "$1: its classes cannot be read, so this would find nothing"
    # The window, which is started from the home screen. Everything else is closed to other apps, also what the field on the home screen consists of.
    [ "$(grep -c "exported(.*)=true" "$work/manifest")" = 1 ] || fail "$1: other apps can reach more of it than its window"
    has manifest "$id.Widget\"" || fail "$1: the inbox cannot be put on the home screen"
}
has() { grep -qF -- "$2" "$work/$1"; }

look "$1"
has badge "package: name='$id.demo'" || fail "the demo has another identity"
has badge "Blood Mail (demo)" || fail "the demo has no name that says so"
if has badge "uses-permission" || has manifest "android.permission."; then fail "the demo asks for a permission"; fi
if has manifest "sharedUserId" || has manifest "debuggable"; then fail "the demo is open to others"; fi
if has manifest "\"$id.files\""; then fail "the demo has the name of the files of the real one"; fi
if has manifest "News\""; then fail "the demo is started by Android to look for mail"; fi
has files assets/demo.db || fail "the demo has no mail"
has classes "DemoStore;" && has manifest "$id.DemoStore\"" && has manifest "\"$id.demo.store\"" || fail "the demo does not put its mail in place"
echo "ok    $1: no permission at all, an identity of its own, and invented mail"
shift
for one in "$@"; do
    look "$one"
    # The one to try is beside the real one, so it has to say which it is.
    case $one in
        *-try.apk) has badge "package: name='$id.try'" && has badge "Blood Mail (try)" || fail "$one: it does not say that it is only to try" ;;
        *) has badge "package: name='$id'" || fail "$one: it has another identity" ;;
    esac
    has badge "android.permission.INTERNET" || fail "$one: it cannot use the network, so it is not the ordinary app"
    has manifest "News\"" || fail "$one: nothing looks for new mail while it is closed"
    if has badge "$id.demo" || has files demo || has classes DemoStore || has manifest DemoStore; then fail "$one: there is something of the demo in it"; fi
    echo "ok    $one: nothing of the demo is in it"
done
