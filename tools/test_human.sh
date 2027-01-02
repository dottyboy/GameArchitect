#!/usr/bin/env bash
# Runs the Human body (MPFB) checks in a Blender profile of their own with MPFB installed (made on the first run,
# online once), so the real Blender settings are never touched. MPFB needs the extension loaded: no --factory-startup.
#   tools/test_human.sh [blender]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BLENDER="${1:-${BLENDER:-blender}}"
export BLENDER_USER_RESOURCES="${GLA_MPFB_PROFILE:-$HOME/.cache/gla_mpfb_profile}"
if ! find "$BLENDER_USER_RESOURCES" -maxdepth 4 -type d -name mpfb 2>/dev/null | grep -q .; then
  mkdir -p "$BLENDER_USER_RESOURCES"
  "$BLENDER" --online-mode --command extension sync
  "$BLENDER" --online-mode --command extension install --enable mpfb
fi
GLA_SUITE_ONLY="${GLA_SUITE_ONLY:-10_,39_}" "$BLENDER" --background --python-exit-code 1 --python "$HERE/tests/blender_headless_test.py" 2>&1 \
  | grep -E '^\[(PASS|FAIL)\]|Traceback|Error|MPFB|CHECK\(S\) FAILED|ALL CHECKS PASSED' | grep -v '^\[PASS\] Panel'
exit "${PIPESTATUS[0]}"
