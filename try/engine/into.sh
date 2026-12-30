#!/usr/bin/env bash
# Makes the programs of the trial a part of this checkout, and fetches what they use: `into.sh BLOOD`. Only for a throwaway checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
cp -R try/engine/probe engine/probe
cp -R try/engine/show show
sed -i -e 's/members: \[/members: ["engine\/probe", "show", /' workspace.blood
"$1" pkg lock > /dev/null
"$1" pkg fetch
