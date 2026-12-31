#!/usr/bin/env bash
# Runs `blood test` for one half of the files with tests, 1 or 2, so that CI can run both at once. Half 1 also checks that no test
# is in neither. Usage: test_half.sh 1|2
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in 1 | 2) ;; *) echo "usage: scripts/test_half.sh 1|2" >&2; exit 2 ;; esac
# packages/blood/sample is a project of its own, which test_blood_package.sh tests
all=$(git ls-files '*.blood' ':!packages/blood/sample' | xargs grep -lE '^ *(@.*)?test "' | LC_ALL=C sort)
half=$(awk -v half="$1" 'NR % 2 == half % 2' <<<"$all")
if [ "$1" = 1 ]; then
  count() { blood test --list "$@" | sed -n 's/^ok listed=\([0-9]*\) .*/\1/p'; }
  every=$(count) here=$(count $all)
  [ -n "$every" ] && [ "$every" = "$here" ] || { echo "there are $every tests, but the two halves have ${here:-none}" >&2; exit 1; }
fi
blood test $half
