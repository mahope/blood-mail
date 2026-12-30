#!/usr/bin/env bash
# Runs scripts/mutants.sh with the lines of the list that match, and only the tests with that name.
set -euo pipefail
grep -E "$2" scripts/mutants.txt | grep -E "${3:-.}" > /tmp/m
cut -c1-150 /tmp/m
MUTANTS=/tmp/m ONLY=$1 BLOOD_JOBS=2 scripts/mutants.sh
