#!/usr/bin/env bash
# Builds the Android app for arm64 on Linux: the library and Blood's Android host, the Java, and a signed APK of both.
# Usage: scripts/build-android.sh [--try | --demo]
#   --try  another name and another identity, so it can be on a phone beside the real one, and its files can be looked at
#   --demo another name and identity too, with invented mail in it and without any permission, so not for the network either. Nothing of this is in
#          the other two, and scripts/android-demo-test.sh looks that up in the finished files
# It is signed with the keystore in ANDROID_KEYSTORE, whose password is read from the file in ANDROID_KEYSTORE_PASSWORD.
# Without them, and always with --try and --demo, it is signed with a key made for this computer, which no phone takes an update from.
# Needs an Android SDK (ANDROID_HOME, default ~/android-sdk) with an NDK, build tools and a platform, and a JDK.
# Writes build/android/mail.apk, build/android/mail-try.apk or build/android/mail-demo.apk.
set -euo pipefail
cd "$(dirname "$0")/.."
fail() { echo "build-android: $*" >&2; exit 1; }
kind=
case "${1:-}" in "") ;; --try) kind=try ;; --demo) kind=demo ;; *) fail "unknown option: $1" ;; esac
sdk=${ANDROID_HOME:-$HOME/android-sdk}
newest() { find "$1" -mindepth 1 -maxdepth 1 -name "$2" 2>/dev/null | sort -V | tail -n 1; }
ndk=${ANDROID_NDK_HOME:-$(newest "$sdk/ndk" '[0-9]*')}
tools=$(newest "$sdk/build-tools" '[0-9]*')
platform=$(newest "$sdk/platforms" 'android-[0-9]*')
for x in "$ndk" "$tools" "$platform"; do [ -d "$x" ] || fail "the SDK in $sdk has no NDK, no build tools or no platform"; done
[ -z "${JAVA_HOME:-}" ] || export PATH="$JAVA_HOME/bin:$PATH"
command -v javac > /dev/null || fail "no JDK. Set JAVA_HOME"
PATH="$(scripts/install-blood.sh):$PATH"
export PATH ANDROID_NDK_HOME="$ndk"
# Here it would take the place of the NDK's own Clang. The demo also builds a program for this computer, and that needs it.
host_cc=${BLOOD_CC:-}
unset BLOOD_CC

name=mail${kind:+-$kind} id=io.github.mahope.bloodmail${kind:+.$kind}
version=$(sed -n 's/^pub const VERSION: str = "\([0-9]*\.[0-9]*\.[0-9]*\)".*/\1/p' program/program.blood)
[ -n "$version" ] || fail "no version in program/program.blood"
IFS=. read -r major minor patch <<< "$version"
code=$((major * 10000 + minor * 100 + patch))
out=$PWD/build/android work=$PWD/build/android/work
mkdir -p "$out"
exec 9> "$out/lock"
flock -n 9 || fail "another build is at work in this folder"
# What was there goes first, so a build that fails leaves nothing to be mistaken for this one.
rm -rf "$work" "$out/$name.apk"
mkdir -p "$work/java" "$work/dex" "$work/apk/lib/arm64-v8a" "$work/assets/fonts"

# Blood's Android host has to be built with the app, so it is copied from the package in package.lock.
blood pkg fetch > /dev/null
package() { blood --json pkg info "$1" 2>/dev/null | sed -n 's/.*"cache_path":"\([^"]*\)".*/\1/p'; }
ui=$(package ui); ui_android=$(package ui.android)
[ -d "$ui" ] && [ -d "$ui_android" ] || fail "the packages ui and ui.android are not here"
rm -rf android/host
mkdir -p android/host/android android/host/mac
cp -r "$ui_android/AndroidApp.h" "$ui_android/host" android/host/android/
cp "$ui/ui_host_abi.h" "$ui/ui_host_abi_gen.h" "$ui/ui_clips.h" "$ui/ui_icons.h" android/host/
cp "$ui/mac/ui_types.h" android/host/mac/

blood --db build/db/android build phone --emit cdylib --target android-arm64 -o "$work/libbloodmail.so"
"$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip" --strip-unneeded -o "$work/apk/lib/arm64-v8a/libbloodmail.so" "$work/libbloodmail.so"

"$tools/aapt2" compile --dir android/res -o "$work/res.zip"
cp app/fonts/*.ttf app/fonts/OFL.txt "$work/assets/fonts/"
# These ask to be with every copy of the program, also of what it was built into.
mkdir -p "$work/assets/licenses"
cp LICENSE "$work/assets/licenses/LICENSE.txt"
cp share/sodium/LICENSE "$work/assets/licenses/LICENSE-libsodium.txt"
scripts/engine-licenses.sh > "$work/assets/licenses/LICENSE-engine.txt"
cp core/ENCODING-LICENSE.txt "$work/assets/licenses/LICENSE-encodings.txt"
more=() java=(android/java)
if [ -n "$kind" ]; then
    mkdir -p "$work/$kind/values"
    printf '<resources><string name="name">Blood Mail (%s)</string></resources>\n' "$kind" > "$work/$kind/values/text.xml"
    "$tools/aapt2" compile --dir "$work/$kind" -o "$work/$kind.zip"
    more=(-R "$work/$kind.zip" --rename-manifest-package "$id")
    [ "$kind" != try ] || more+=(--debug-mode)
fi
sed "s/io\.github\.mahope\.bloodmail\.files/$id.files/" android/AndroidManifest.xml > "$work/AndroidManifest.xml"
if [ "$kind" = demo ]; then
    java+=(android/demo/java)
    # Android itself then refuses it the network, whatever the program tries. Without that there is no news to look for either.
    sed -i -e "/<uses-permission /d" -e "/<service android:name=\"\.News\"/d" -e "s|^    </application>|        <provider android:name=\".DemoStore\" android:authorities=\"$id.store\" android:exported=\"false\" />\n&|" "$work/AndroidManifest.xml"
    env ${host_cc:+BLOOD_CC="$host_cc"} blood --db build/db/android-mail build cli --dev -o "$work/mail" > /dev/null
    TMPDIR="$work" python3 -I scripts/demo-store.py "$work/mail" "$work/assets/demo.db"
fi
"$tools/aapt2" link -o "$work/bare.apk" --manifest "$work/AndroidManifest.xml" --version-code "$code" --version-name "$version" \
    -I "$platform/android.jar" -A "$work/assets" -0 ttf -0 db --java "$work/java" --auto-add-overlay "$work/res.zip" "${more[@]}"

find "${java[@]}" "$ui_android/java" "$work/java" -name '*.java' -print0 |
    xargs -0 javac -Xlint:-options -Xlint:-deprecation -nowarn -source 17 -target 17 -encoding UTF-8 -classpath "$platform/android.jar" -d "$work/classes"
find "$work/classes" -name '*.class' -print0 | xargs -0 "$tools/d8" --release --min-api 28 --lib "$platform/android.jar" --output "$work/dex"
cp "$work/dex/classes.dex" "$work/apk/"
# The library is not compressed, so Android uses it straight from the APK.
(cd "$work/apk" && python3 -I -c 'import sys, zipfile
z = zipfile.ZipFile(sys.argv[1], "a")
z.write("classes.dex", compress_type=zipfile.ZIP_DEFLATED)
z.write("lib/arm64-v8a/libbloodmail.so", compress_type=zipfile.ZIP_STORED)' "$work/bare.apk")
"$tools/zipalign" -f -P 16 4 "$work/bare.apk" "$work/ready.apk"

if [ -n "${ANDROID_KEYSTORE:-}" ] && [ -z "$kind" ]; then
    [ -r "${ANDROID_KEYSTORE_PASSWORD:-}" ] || fail "ANDROID_KEYSTORE_PASSWORD is the name of the file with the password"
    store=$ANDROID_KEYSTORE password=$ANDROID_KEYSTORE_PASSWORD
else
    echo "build-android: signed with a key for this computer only" >&2
    store=${XDG_DATA_HOME:-$HOME/.local/share}/blood-mail/try.keystore password=$work/password
    mkdir -p "$(dirname "$store")"
    echo only-to-try > "$password"
    [ -f "$store" ] || keytool -genkeypair -keystore "$store" -storepass:file "$password" -alias try -keyalg RSA -keysize 3072 -validity 10000 -dname "CN=Only to try" 2> /dev/null
fi
"$tools/apksigner" sign --ks "$store" --ks-pass "file:$password" --v1-signing-enabled false --out "$out/$name.apk" "$work/ready.apk"
rm -f "$out/$name.apk.idsig"
"$tools/apksigner" verify --min-sdk-version 28 "$out/$name.apk"
echo "$out/$name.apk, version $version, $(stat -c %s "$out/$name.apk") bytes"
