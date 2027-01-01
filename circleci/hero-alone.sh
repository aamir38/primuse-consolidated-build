#!/usr/bin/env bash
# N63 hero-alone diagnostic: run ONLY the hero test from the same
# compile-once workspace the shards use (no second compile, matrix
# unchanged). If it hangs alone, the fault is inside the write task;
# if it passes alone, the fault is carried over from earlier tests
# in the class. Diagnostic duplicate of one test already in the solo
# lane; qualification coverage is unchanged.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
# shellcheck disable=SC1091
source circleci/simulator.sh
resolve_simulator
test -d workspace-out/Products || { echo "workspace-out missing; attach_workspace failed"; ls -la; exit 1; }
xctestrun="$(ls -t workspace-out/Products/*.xctestrun | head -1)"
if [[ -n "${SIMULATOR_ID:-}" ]]; then
  xcrun simctl shutdown "$SIMULATOR_ID" || true
  xcrun simctl erase "$SIMULATOR_ID" || true
  xcrun simctl boot "$SIMULATOR_ID" || true
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
fi
mkdir -p evidence
set +e
xcodebuild test-without-building -xctestrun "$xctestrun" \
  -destination "$DESTINATION" \
  -resultBundlePath "evidence/HeroAlone-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
  -maximum-test-execution-time-allowance 600 \
  -only-testing:PrimuseTests/LibraryPortableArtworkTests/testLongArtistTitleKeepsContrastOnWhiteArtworkAtLargeTypeSizes 2>&1 | tee "evidence/hero-alone.log"
rc=${PIPESTATUS[0]}
set -e
# N47 guard, same as test-shard.sh.
if awk '/^Failing tests:/ { f=1; next } f && /^[[:space:]]+[^[:space:]]/ { found=1 } f && /^[^[:space:]]/ { f=0 } END { exit found ? 0 : 1 }' evidence/hero-alone.log; then
  echo "N47 GUARD: Failing tests block present in hero-alone log"
  if [[ $rc -eq 0 ]]; then rc=1; fi
fi
echo "HERO-ALONE RESULT rc=$rc"
exit $rc
