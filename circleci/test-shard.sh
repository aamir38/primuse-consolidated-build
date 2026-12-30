#!/usr/bin/env bash
# Test-only shard job: attach_workspace provides workspace-out/ (xctestrun +
# products + shard args from the single build job). No layout/patch/compile.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
# shellcheck disable=SC1091
source circleci/simulator.sh
resolve_simulator
test -d workspace-out/Products || { echo "workspace-out missing; attach_workspace failed"; ls -la; exit 1; }
xctestrun="$(ls workspace-out/Products/*.xctestrun | head -1)"
args_file="workspace-out/shard-${SHARD_INDEX}-args.txt"
test -f "$args_file" || { echo "missing $args_file"; ls -la workspace-out; exit 1; }
cat workspace-out/shard-manifest.txt | head -1
ONLY=()
while IFS= read -r line; do ONLY+=("$line"); done < "$args_file"
test "${#ONLY[@]}" -gt 50
mkdir -p evidence
cp -f workspace-out/shard-manifest.txt "$args_file" evidence/ 2>/dev/null || true
xcodebuild test-without-building -xctestrun "$xctestrun" \
  -destination "$DESTINATION" \
  -resultBundlePath "evidence/PrimuseShard${SHARD_INDEX}Tests-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
  -maximum-test-execution-time-allowance 600 \
  "${ONLY[@]}" 2>&1 | tee "evidence/shard${SHARD_INDEX}.log"
