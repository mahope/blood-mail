#!/usr/bin/env bash
# Tests `scripts/release.sh build` and scripts/seal.sh, with a stand-in for `gh` that keeps everything in a folder. Nothing is built and
# nothing is sent anywhere.
set -euo pipefail
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
fail() { echo "FAILED: $*" >&2; cat "$dir/said" "$dir/hub/log" >&2 2>/dev/null || true; exit 1; }
mkdir -p "$dir/bin" "$dir/work/program" "$dir/work/update" "$dir/work/scripts" "$dir/tmp"
cp program/program.blood "$dir/work/program/"; cp update/keys.blood "$dir/work/update/"; cp LICENSE "$dir/work/"; cp scripts/release.sh scripts/seal.sh "$dir/work/scripts/"
repo=$(sed -n 's/^pub const REPOSITORY: str = "\(.*\)"$/\1/p' update/keys.blood)
version=$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' program/program.blood)
name=$(sed -n 's/^pub const NAME: str = "\(.*\)"$/\1/p' program/program.blood)

# `main` on GitHub is this folder.
as() { git -c user.name=Test -c user.email=test@example.org -c commit.gpgsign=false "$@"; }
(cd "$dir/work" && git init -q -b main && git add . && as commit -qm one)
mkdir -p "$dir/$(dirname "$repo")"; ln -s "$dir/work" "$dir/$repo"
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0="url.$dir/.insteadOf" GIT_CONFIG_VALUE_0=https://github.com/

cat > "$dir/bin/gh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
echo "$*" >> "$HUB/log"
# Whether this is the first time that somebody asks for $1.
first() { [ ! -e "$HUB/$1" ] && touch "$HUB/$1"; }
case "$1 $2" in
    "release list")
        if [ -e "$HUB/id" ] && [ -e "$HUB/draft1" ] && first list-drafts; then exit 1; fi
        echo v0.0.1; [[ "$*" == *--exclude-drafts* ]] || for d in "$HUB"/draft*; do [ ! -d "$d" ] || echo "v$VERSION"; done ;;
    "workflow run") for a in "$@"; do case "$a" in id=*) echo "${a#id=}" > "$HUB/id" ;; certificate=*) echo "${a#certificate=}" > "$HUB/certificate" ;; esac; done ;;
    "run list") if first list; then exit 1; elif first list-2; then exit 0; fi; [[ "$*" == *"\"release $(cat "$HUB/id")\""* ]] && echo 77 ;;
    "run view")
        [ "$3" = 77 ]
        if first view; then exit 1; elif first view-2; then echo "in_progress  $HEAD"; exit 0; fi
        case "$MODE" in red) echo "completed failure $HEAD" ;; other) echo "completed success 0123456789" ;; *) echo "completed success $HEAD" ;; esac ;;
    "run download")
        [ "$3" = 77 ]; while [ "$1" != --dir ]; do shift; done; to="$2"
        mkdir -p "$to/linux-x64" "$to/windows-x64"
        if first download; then echo half > "$to/linux-x64/$NAME-$VERSION-linux-x64.tar.gz.sealed"; exit 1; fi
        lock="$HUB/certificate"; [ "$MODE" != stranger ] || lock="$HUB/../stranger"
        for system in linux windows; do
            echo "the program for $system" > "$HUB/$NAME-$VERSION-$system-x64.tar.gz"
            [ "$MODE $system" != "one windows" ] || continue
            scripts/seal.sh lock "$lock" "$to/$system-x64" "$HUB/$NAME-$VERSION-$system-x64.tar.gz" > /dev/null
            [ "$system" = windows ] && [ "$MODE" != bare ] || continue
            echo "the program for windows, to install" > "$HUB/$NAME-$VERSION-windows-x64-setup.exe"
            scripts/seal.sh lock "$lock" "$to/again" "$HUB/$NAME-$VERSION-windows-x64-setup.exe" > /dev/null
            mv "$to/again"/* "$to/windows-x64/"; rmdir "$to/again"
        done
        if [ "$MODE" = damaged ]; then
            # The last bytes are what shows that nobody changed the file.
            f="$to/windows-x64/$NAME-$VERSION-windows-x64.tar.gz.sealed"; end=$(($(wc -c < "$f") - 8))
            { head -c "$end" "$f"; echo changed; } > "$f.new"; mv "$f.new" "$f"
        fi
        # Somebody else was faster.
        case "$MODE" in theirs) mkdir "$HUB/draft1"; echo "true 0123456789" > "$HUB/about" ;; published) mkdir "$HUB/draft1"; echo "false $HEAD" > "$HUB/about" ;; esac
        if grep -rq "the program for" "$to"; then echo "a file can be read without the key" >&2; touch "$HUB/open"; fi ;;
    "release create")
        # The first time it fails: in `late` before the draft is there, and otherwise after.
        if [ "$MODE" = late ] && first create; then exit 1; fi
        n=1; while [ -e "$HUB/draft$n" ]; do n=$((n + 1)); done; mkdir "$HUB/draft$n"; echo "true $HEAD" > "$HUB/about"
        if first create; then exit 1; fi ;;
    "release view") if first about-asked; then exit 1; fi; cat "$HUB/about" ;;
    "release upload")
        [ "$MODE" != full ] || exit 1
        [ "$MODE" != second ] || mkdir -p "$HUB/draft2"
        for a in "$@"; do case "$a" in *.tar.gz|*.exe)
            [[ "$*" == *--clobber* ]] || [ ! -e "$HUB/draft1/${a##*/}" ] || exit 1
            cp "$a" "$HUB/draft1/"
            if first upload; then echo half > "$HUB/draft1/${a##*/}"; exit 1; fi ;;
        esac; done ;;
    *) echo "gh: unknown $*" >&2; exit 1 ;;
esac
EOF
chmod +x "$dir/bin/gh"
HEAD=$(git -C "$dir/work" rev-parse HEAD)
export PATH="$dir/bin:$PATH" HUB="$dir/hub" HEAD NAME="$name" VERSION="$version" RELEASE_PAUSE=0 TMPDIR="$dir/tmp" MODE
openssl req -x509 -newkey rsa:3072 -nodes -keyout "$dir/stranger-key" -out "$dir/stranger" -days 2 -subj "/CN=stranger" 2> /dev/null

# try MODE: a build that goes as MODE says. What it prints is in $dir/said.
try() {
    MODE="$1"; rm -rf "$dir/hub"; mkdir "$dir/hub"
    [ "$MODE" != twice ] || mkdir "$dir/hub/draft1"
    local code=0; "$dir/work/scripts/release.sh" build > "$dir/said" 2>&1 || code=$?
    [ -z "$(ls -A "$dir/tmp")" ] || fail "$1: it left something behind, and that can be the key"
    if grep -rq "PRIVATE KEY" "$dir/hub"; then fail "$1: the key was sent"; fi
    [ ! -e "$dir/hub/open" ] || fail "$1: the files were not locked"
    return "$code"
}
no() { # no MODE WORDS: it stops, says why, and makes no draft with files
    if try "$1"; then fail "$1: it went on"; fi
    grep -q "$2" "$dir/said" || fail "$1: it did not say \"$2\""
    [ -z "$(ls -A "$dir/hub/draft1" 2>/dev/null)" ] || fail "$1: there is a draft"
}
for mode in good late; do
    try "$mode" || fail "$mode: a good build gives no draft"
    [ "$(cd "$dir/hub" && echo draft*)" = draft1 ] || fail "$mode: there is more than one draft"
    for system in linux windows; do cmp "$dir/hub/draft1/$name-$version-$system-x64.tar.gz" "$dir/hub/$name-$version-$system-x64.tar.gz" || fail "$mode: the file for $system is another one"; done
    cmp "$dir/hub/draft1/$name-$version-windows-x64-setup.exe" "$dir/hub/$name-$version-windows-x64-setup.exe" || fail "$mode: the installer is another one"
    grep -q "^release create v$version -R $repo --draft --target $HEAD " "$dir/hub/log" || fail "$mode: it is not a draft of this commit"
done
[ "$(grep -c '^workflow run' "$dir/hub/log")" = 1 ] || fail "it did not start one build"
no full 'the draft does not have its files'
no theirs 'or it is not the only one'
no published 'or it is not the only one'
if try second; then fail "it did not see the other draft"; fi
no twice "there is a draft of $version already"; [ ! -e "$dir/hub/id" ] || fail "it built before it saw the draft"
no red 'did not end well: completed failure'
no other 'built another commit'
no damaged 'cannot open .*windows'
no stranger 'cannot open .*linux'
no one 'did not give one file for each system'
no bare 'and the installer'
echo x > "$dir/work/new"; no dirty 'changes that are not committed'; [ ! -e "$dir/hub/id" ] || fail "it started a build"
git -C "$dir/work" add new; as -C "$dir/work" commit -qm two; git -C "$dir/work" checkout -q --detach HEAD~1
no old "not the newest commit on main"; [ ! -e "$dir/hub/id" ] || fail "it started a build of an old commit"
echo "ok    release build"
