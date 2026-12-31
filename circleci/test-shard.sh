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
# P25 ENTITLEMENT PROBE verification (revert with build-once.sh block):
# fail closed if the persisted test host does not carry both groups, so
# a green/red shard result is attributable to the probe.
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" ]]; then
  mkdir -p evidence
  app="workspace-out/Products/Debug-iphonesimulator/Primuse.app"
  test -d "$app" || { echo "PROBE: test host $app missing in workspace"; exit 1; }
  echo "-- P25 probe: test host entitlements in shard workspace --"
  codesign -d --entitlements :- "$app" | tee evidence/probe-entitlements.txt
  grep -q 'keychain-access-groups' evidence/probe-entitlements.txt
  grep -q 'group.com.welape.yuanyin' evidence/probe-entitlements.txt
fi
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
