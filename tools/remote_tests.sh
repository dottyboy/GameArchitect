#!/usr/bin/env bash
# Runs the headless Blender suite on the home server, so this machine stays free.
#   tools/remote_tests.sh              the whole suite, in parallel groups (tools/run_shards.sh), about 3.5 min
#   GLA_SUITE_ONLY="10_,23_" tools/remote_tests.sh     only those parts, in one Blender
# Env: GLA_REMOTE (default ivekkk@192.168.1.200), GLA_REMOTE_BLENDER (default ~/Programi/blender-5.2.2/blender)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOTE="${GLA_REMOTE:-ivekkk@192.168.1.200}"
BLENDER="${GLA_REMOTE_BLENDER:-\$HOME/Programi/blender-5.2.2/blender}"
DEST='$HOME/ai/ci/BlenderLevelArchitect'
ssh -n -o BatchMode=yes "$REMOTE" "mkdir -p $DEST"
rsync -a --delete --exclude .git --exclude dist --exclude __pycache__ --exclude '*.log' "$HERE/" "$REMOTE:${DEST/\$HOME/}/" 2>/dev/null \
  || rsync -a --delete --exclude .git --exclude dist --exclude __pycache__ --exclude '*.log' "$HERE/" "$REMOTE:ai/ci/BlenderLevelArchitect/"
if [ -z "${GLA_SUITE_ONLY:-}" ]; then
  ssh -n -o BatchMode=yes "$REMOTE" "cd $DEST && tools/run_shards.sh $BLENDER"
  exit $?
fi
ssh -n -o BatchMode=yes "$REMOTE" "cd $DEST && export BLENDER_USER_RESOURCES=\$(mktemp -d) GLA_SUITE_ONLY='${GLA_SUITE_ONLY:-}' && \
  start=\$(date +%s) && ($BLENDER --background --factory-startup --python-exit-code 1 --python tests/blender_headless_test.py > /tmp/gla_suite.log 2>&1; echo \"EXIT \$?\" >> /tmp/gla_suite.log); \
  echo \"took \$((\$(date +%s)-start)) s\"; grep -c '^\[PASS\]' /tmp/gla_suite.log | sed 's/^/passed: /'; grep -E '^\[FAIL\]|Traceback|CHECK\(S\) FAILED|ALL CHECKS PASSED|^EXIT' /tmp/gla_suite.log"
