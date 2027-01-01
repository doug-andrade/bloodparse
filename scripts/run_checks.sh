#!/usr/bin/env bash
# Runs the checks of ./bp side by side, as many at once as there are processors, or as CHECKS_AT_ONCE says. Shows what each one
# printed once it ends, and fails if any of them does. Usage: run_checks.sh [CHECK...], such as `run_checks.sh compare_ocr`.
# "all", or nothing, is every check that CI makes of ./bp: "slow" are those of OCR and table models, and "quick" the others.
# "packages" is build_packages.sh with test_packages.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -x bp ] || { echo "there is no ./bp: run scripts/build_release.sh or \`blood build -o ./bp\` first" >&2; exit 1; }
# the longest first, so that none of them is left over at the end
slow=(compare_ocr compare_ocria compare_table_model compare_tesseract)
quick=(check_mcp compare_blocks compare_office compare_screenshots compare_jobs compare_ocr_merge compare_pictures compare
  compare_complexity compare_extras compare_items compare_layout compare_signals compare_text_tables compare_ruled_tables
  check_pages pages_test)
checks=()
for check in "${@:-all}"; do
  case $check in
    all) checks+=("${slow[@]}" "${quick[@]}") ;;
    slow) checks+=("${slow[@]}") ;;
    quick) checks+=("${quick[@]}") ;;
    *) checks=("$check" ${checks[@]+"${checks[@]}"}) ;; # what is named by itself comes first
  esac
done
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT

one() {
  local begin=$SECONDS result=ok
  case $1 in
    packages) { scripts/build_packages.sh && scripts/test_packages.sh; } >"$logs/$1" 2>&1 || result=FAILED ;;
    *) python3 "scripts/$1.py" >"$logs/$1" 2>&1 || result=FAILED ;;
  esac
  # in one piece, so that two that end together don't mix
  printf '%s\n' "$(echo "== $1: $result, $((SECONDS - begin)) s"; cat "$logs/$1")"
  [ "$result" = ok ] || echo "$1" >>"$logs/.failed"
}
export -f one
export logs
printf '%s\n' "${checks[@]}" | xargs -P "${CHECKS_AT_ONCE:-$(getconf _NPROCESSORS_ONLN)}" -I{} bash -c 'one {}'
[ ! -f "$logs/.failed" ] || { echo "FAILED:" $(cat "$logs/.failed") >&2; exit 1; }
echo "ok: ${#checks[@]} checks"
