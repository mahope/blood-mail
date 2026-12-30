#!/usr/bin/env bash
# Puts a small program in a copy of the source that times each key of a search. Usage: prepare.sh COPY
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$1"
mkdir timing
cp "$here/timing_main.txt" timing/main.blood
cp "$here/timing_app.txt" app/timing.blood
sed -i 's/"android", /"android", "timing", /' workspace.blood
printf '%s\n' '/// `timing`: only for a try.' 'Package {' '    name: "timing"' '    entry: "timing.main"' '    deps: [' \
  '        Dep { name: "app", caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio], allow_ffi: true }' \
  '        Dep { name: "store", caps: [.Clock, .Fs, .Stdio] }' '    ]' '}' > timing/package.blood
