#!/usr/bin/env bash
# Makes a release ready, on the computer that has the key. docs/releasing.md goes through it.
#   scripts/release.sh build                    starts the build on GitHub for the newest commit on main
#   scripts/release.sh sign [OPTIONS] NEWS      downloads the draft, checks it, signs it with the key on standard
#                                               input, and puts the signed description in the draft
#     --share N     for how many of 100 users (100)     --from V      the lowest version that can go to it (0.1.0)
#     --urgent      it closes a hole
#     --folder DIR  signs what is in DIR, and downloads and uploads nothing
#     --test        with the keys for tests. Only together with --folder
#     --key-fd N    reads the key from this file descriptor
# NEWS is a file with what is new, at most six lines. Nothing here publishes anything.
set -euo pipefail
cd "$(dirname "$0")/.."
stop() { echo "release: $*" >&2; exit 1; }

VERSION="$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' program/program.blood)"
NAME="$(sed -n 's/^pub const NAME: str = "\(.*\)"$/\1/p' program/program.blood)"
REPO="$(sed -n 's/^pub const REPOSITORY: str = "\(.*\)"$/\1/p' update/keys.blood)"
[ -n "$VERSION" ] && [ -n "$NAME" ] && [ -n "$REPO" ] || stop "cannot read the version"

# Whether the first version is newer than the second.
newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)" = "$1" ]; }

# What is published is never taken back, so a version is never used twice and never goes down.
not_used() {
    local last
    last="$(gh release list -R "$REPO" --exclude-drafts --limit 100 --json tagName --jq '.[].tagName' | sed -n 's/^v\([0-9.]*\)$/\1/p' | sort -t. -k1,1n -k2,2n -k3,3n | tail -n 1)"
    [ -z "$last" ] || newer "$VERSION" "$last" || stop "$VERSION is not newer than $last, which is published. Change program/program.blood"
}

case "${1:-}" in
    build)
        not_used
        [ -z "$(git status --porcelain)" ] || stop "there are changes that are not committed"
        git fetch -q "https://github.com/$REPO" main
        [ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ] || stop "this is not the newest commit on main"
        gh workflow run release.yml -R "$REPO" --ref main
        echo "building $VERSION. Follow it with: gh run watch -R $REPO"
        ;;
    sign)
        shift
        share=100 from=0.1.0 urgent=no folder= practice=() news= fd=0
        while [ $# -gt 0 ]; do
            case "$1" in
                --share) share="${2:?}"; shift ;;
                --from) from="${2:?}"; shift ;;
                --folder) folder="${2:?}"; shift ;;
                --key-fd) fd="${2:?}"; shift ;;
                --urgent) urgent=yes ;;
                --test) practice=(--test) ;;
                -*) stop "unknown option $1" ;;
                *) news="$1" ;;
            esac
            shift
        done
        [ -f "$news" ] || stop "say which file has what is new"
        [ ${#practice[@]} = 0 ] || [ -n "$folder" ] || stop "--test is only for --folder"
        [ -t "$fd" ] && stop "give the key on standard input, from a file or a password manager"
        # The tool is built from this code first, so that what signs is what was read.
        blood build release --release -o "build/release" >/dev/null
        upload=
        if [ -z "$folder" ]; then
            not_used
            [ -z "$(git status --porcelain)" ] || stop "there are changes that are not committed"
            [ "$(gh release view "v$VERSION" -R "$REPO" --json isDraft --jq .isDraft)" = true ] || stop "there is no draft of $VERSION"
            built="$(gh release view "v$VERSION" -R "$REPO" --json targetCommitish --jq .targetCommitish)"
            [ "$built" = "$(git rev-parse HEAD)" ] || stop "the draft was built from $built, and this is another commit"
            folder="$(mktemp -d)"
            trap 'rm -rf "$folder"' EXIT
            gh release download "v$VERSION" -R "$REPO" --pattern "$NAME-$VERSION-*.tar.gz" --dir "$folder"
            upload=yes
        fi
        build/release sign "$folder" "$from" "$share" "$urgent" "$(date -u +%F)" "$news" "${practice[@]}" <&"$fd"
        if [ -n "$upload" ]; then
            gh release upload "v$VERSION" -R "$REPO" --clobber "$folder/update.txt"
            echo "The draft is ready. Try its files, and then publish it: gh release edit v$VERSION -R $REPO --draft=false --latest"
        fi
        ;;
    *) sed -n '2,12s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
