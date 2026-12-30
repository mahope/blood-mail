#!/usr/bin/env bash
# Builds a program with share in it, and hub, in two folders with other names, and compares. Run in the folder with the code.
set -euo pipefail
here=$PWD
base=$(dirname "$here")
rm -rf "$base/en" "$base/en-anden-mappe"
end= programs="trial hub"; case "$(uname -s)" in MINGW*|MSYS*) end=.exe programs=trial ;; esac
for to in en en-anden-mappe; do
    mkdir -p "$base/$to/kode"
    tar c --exclude=./build --exclude=./.git . | tar x -C "$base/$to/kode"
    cd "$base/$to/kode"
    if [ ! -d trial ]; then
        mkdir trial
        printf '%s\n' 'Package {' '    name: "trial"' '    entry: "trial.main"' '    ffi: .Some { value: Ffi { symbols: [] } }' '    deps: [Dep { name: "share", caps: [.Random], allow_ffi: true }]' '}' > trial/package.blood
        printf '%s\n' 'namespace trial' '' 'pub fn main() -> u8 {' '    provide { share.Sodium } {' '        let out: [u8; 32] = [0; 32]' '        share.Sodium.sha256("abc", mut out)' '        if std.enc.hex_str(out) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" { 0 } else { 1 }' '    }' '}' > trial/try.blood
        sed -i 's/"keep"\]/"keep", "trial"]/' workspace.blood
    fi
    BLOOD_CACHE_DIR="$base/$to/cache" blood pkg fetch
    for p in $programs; do
        start=$SECONDS
        # No cache of the C code from the other folder.
        BLOOD_CACHE_DIR="$base/$to/cache" blood --db "$base/$to/db" build $p --release -o "$base/$to/$p$end"
        echo "$to $p: $((SECONDS - start)) s"
    done
    "$base/$to/trial$end"
    cd "$here"
done
bad=0
for p in $programs; do
    sha256sum "$base/en/$p$end" "$base/en-anden-mappe/$p$end" | cut -c1-64
    cmp "$base/en/$p$end" "$base/en-anden-mappe/$p$end" && echo "$p: the same" || { echo "$p: NOT the same"; bad=1; }
    if grep -aqE 'en-anden-mappe|libsodium/[a-z_]+/' "$base/en-anden-mappe/$p$end"; then echo "$p: has the name of a folder"; grep -aoE '.{0,60}(en-anden-mappe|libsodium/[a-z_]+/).{0,40}' "$base/en-anden-mappe/$p$end" | head -5; bad=1; fi
done
rm -rf "$base/en/db" "$base/en/cache" "$base/en-anden-mappe/db" "$base/en-anden-mappe/cache"
exit $bad
