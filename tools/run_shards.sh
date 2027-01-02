#!/usr/bin/env bash
# Runs the headless suite in parallel groups (tests/shards.txt), each group in a Blender of its own, and sums up.
#   tools/run_shards.sh [blender]        (run from anywhere; about 3.5 min instead of 13 with enough cores)
# Prints the time, the checks that passed (each counted once), the failures, and "EXIT 0" or "EXIT 1".
set -uo pipefail
BLENDER="${1:-blender}"
cd "$(dirname "$0")/.."
OUT="$(mktemp -d)"
mapfile -t SETS < <(grep -v '^#' tests/shards.txt | grep -v '^[[:space:]]*$')
for f in tests/suite/*.py; do                                   # a part in no group gets one of its own
  n="$(basename "$f")"; n="${n%%_*}_"; found=no
  for g in "${SETS[@]}"; do [[ ",$g," == *",$n,"* ]] && found=yes; done
  [ "$found" = no ] && SETS+=("10_,$n")
done
run_group() {
  local i="$1" only="$2" s e
  s=$(date +%s)
  BLENDER_USER_RESOURCES="$(mktemp -d)" GLA_SUITE_ONLY="$only" "$BLENDER" --background --factory-startup --python-exit-code 1 \
    --python tests/blender_headless_test.py > "$OUT/group_$i.log" 2>&1
  e=$?
  echo "group $i [$only] exit=$e $(( $(date +%s) - s )) s" > "$OUT/group_$i.sum"
}
export -f run_group
export BLENDER OUT
start=$(date +%s)
for i in "${!SETS[@]}"; do printf '%s %s\n' "$i" "${SETS[$i]}"; done | xargs -P "${#SETS[@]}" -L1 bash -c 'run_group "$0" "$1"'
cat "$OUT"/group_*.sum | sort -V
echo "took $(( $(date +%s) - start )) s"
# every check once: the panel part (10_) runs in most groups, so its checks count from one group only
echo "passed: $(awk 'FNR == 1 { part = "" } /^=== PART / { part = $3 } /^\[PASS\]/ { if (part ~ /^10_/) { if (!(part in seen_file) || seen_file[part] == FILENAME) { seen_file[part] = FILENAME; n++ } } else n++ } END { print n + 0 }' "$OUT"/group_*.log)"
grep -h -E '^\[FAIL\]|^Traceback' "$OUT"/group_*.log
if grep -q 'exit=[^0]' "$OUT"/group_*.sum; then
  echo "SOME SETS FAILED (logs in $OUT)"; echo "EXIT 1"; exit 1
fi
echo "ALL CHECKS PASSED"; echo "EXIT 0"
