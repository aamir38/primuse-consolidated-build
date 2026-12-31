#!/usr/bin/env bash
# Test-only shard job: attach_workspace provides workspace-out/ (xctestrun +
# products + shard args from the single build job). No layout/patch/compile.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
# shellcheck disable=SC1091
source circleci/simulator.sh
resolve_simulator
test -d workspace-out/Products || { echo "workspace-out missing; attach_workspace failed"; ls -la; exit 1; }
xctestrun="$(ls -t workspace-out/Products/*.xctestrun | head -1)"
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
# PROBE v3 diagnostics (Buffy N22): prove plain launch before xcodebuild,
# and on failure print simulator log + newest crash report so the launch
# reason is in the job log instead of guessed. Non-fatal throughout.
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" && -n "${SIMULATOR_ID:-}" ]]; then
  echo "-- probe v3: arch --"
  lipo -info "$app/Primuse" || true
  lipo -info "$app/PlugIns/PrimuseTests.xctest/PrimuseTests" || true
  echo "-- probe v3: simctl install + launch --"
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
  xcrun simctl install "$SIMULATOR_ID" "$app" || echo "simctl install failed rc=$?"
  xcrun simctl launch "$SIMULATOR_ID" com.welape.yuanyin || echo "simctl launch failed rc=$?"
  sleep 5
  xcrun simctl terminate "$SIMULATOR_ID" com.welape.yuanyin || true
fi
set +e
xcodebuild test-without-building -xctestrun "$xctestrun" \
  -destination "$DESTINATION" \
  -resultBundlePath "evidence/PrimuseShard${SHARD_INDEX}Tests-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
  -maximum-test-execution-time-allowance 600 \
  "${ONLY[@]}" 2>&1 | tee "evidence/shard${SHARD_INDEX}.log"
rc=${PIPESTATUS[0]}
if [[ $rc -ne 0 && "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" && -n "${SIMULATOR_ID:-}" ]]; then
  echo "-- probe v3 failure diagnostics: simulator log (last 5m) --"
  xcrun simctl spawn "$SIMULATOR_ID" log show --style compact --last 5m \
    --predicate 'process == "SpringBoard" OR eventMessage CONTAINS[c] "Primuse" OR eventMessage CONTAINS[c] "yuanyin"' \
    2>/dev/null | tail -200 || true
  echo "-- probe v3 failure diagnostics: newest crash reports --"
  ls -t ~/Library/Logs/DiagnosticReports/ 2>/dev/null | head -5 || true
  newest="$(ls -t ~/Library/Logs/DiagnosticReports/*.ips ~/Library/Logs/DiagnosticReports/*.crash 2>/dev/null | head -1 || true)"
  if [[ -n "$newest" ]]; then echo "== $newest =="; head -80 "$newest" || true; fi
fi
exit $rc
