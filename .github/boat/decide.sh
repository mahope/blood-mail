#!/bin/sh
# Prints the answer of verify.mjs on main and ends with its exit code: 0 APPROVED, 3 FULL CI REQUIRED, 1 refused.
# Needs HEAD_SHA, BASE_SHA, REPO_URL and READ_TOKEN. Works in a directory of its own and runs nothing from the pull request.
set -eu
dir=$(mktemp -d); cd "$dir"
export GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
git init -q --template= .
git config core.hooksPath /dev/null
# printf is part of the shell, so the token is in no argument list.
GIT_CONFIG_VALUE_0="Authorization: Basic $(printf 'x-access-token:%s' "$READ_TOKEN" | base64 -w0)"
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraHeader GIT_CONFIG_VALUE_0
unset READ_TOKEN
git remote add origin "$REPO_URL"
git fetch -q --no-tags --depth=1 --filter=blob:none origin +refs/heads/main:refs/remotes/origin/main
MAIN_SHA=$(git rev-parse --verify refs/remotes/origin/main); export MAIN_SHA
mkdir main
for f in verify.mjs policy.json command.sh key.pub.pem; do git show "refs/remotes/origin/main:.github/boat/$f" > "main/$f"; done
code=0; node main/verify.mjs > answer || code=$?
cat answer
# The exit code and the line must agree. Anything else is a refusal.
case $code in
  0) [ "$(grep -c "^APPROVED $HEAD_SHA: " answer)" = 1 ] || exit 1 ;;
  3) grep -q '^FULL CI REQUIRED: ' answer || exit 1 ;;
  *) exit 1 ;;
esac
exit "$code"
