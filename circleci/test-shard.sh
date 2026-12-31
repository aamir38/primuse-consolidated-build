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
  # Simulator entitlements live in __TEXT,__entitlements / Simulated.xcent,
  # not the signature (Buffy N23): codesign -d empty dict is normal, info
  # only. Gate on the xcent copied from the build job; warn-only so the
  # launch verdict is never wasted again (#44 exited here, 0 tests).
  codesign -d --entitlements :- "$app" | tee evidence/probe-entitlements.txt || true
  if [[ -f workspace-out/simulated-entitlements.xcent ]]; then
    plutil -p workspace-out/simulated-entitlements.xcent | tee evidence/simulated-entitlements.txt || cp workspace-out/simulated-entitlements.xcent evidence/
    grep -q 'keychain-access-groups' evidence/simulated-entitlements.txt || echo "PROBE WARNING: keychain-access-groups missing in simulated entitlements"
    grep -q 'group.com.welape.yuanyin' evidence/simulated-entitlements.txt || echo "PROBE WARNING: app group missing in simulated entitlements"
  else
    echo "PROBE WARNING: simulated-entitlements.xcent missing in workspace"
  fi
fi
# N28: erase simulator before every shard so no App Store account / stale
# StoreKit session survives (DeveloperTip live-store failures, shard 1).
if [[ -n "${SIMULATOR_ID:-}" ]]; then
  xcrun simctl shutdown "$SIMULATOR_ID" || true
  xcrun simctl erase "$SIMULATOR_ID" || true
  xcrun simctl boot "$SIMULATOR_ID" || true
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
fi
ONLY=()
while IFS= read -r line; do ONLY+=("$line"); done < "$args_file"
test "${#ONLY[@]}" -gt 50
# N51 (Buffy): LibraryPortableArtworkTests gets its own xcodebuild
# invocation (below, album-metadata-solo pattern) so an abandoned task
# in that class can only pollute that class, and its result is reported
# separately. Qualification coverage is unchanged: whichever shard's
# args contain the class removes it from that shard's main run here and
# runs it solo instead - exactly once across the matrix, never skipped,
# never duplicated. Keyed on presence in the args, not a hard-coded
# shard number: round-robin assignment shifts as classes are added
# (this class was shard 5 on older trees; on the P41 tree it computes
# to shard 4), and a hard-coded number would solo it in one shard while
# leaving it in another shard's main run (duplication, no isolation).
portable_solo=0
portable_solo_rc=0
portable_arg="-only-testing:PrimuseTests/LibraryPortableArtworkTests"
filtered=()
for arg in "${ONLY[@]}"; do
  if [[ "$arg" != "$portable_arg" ]]; then filtered+=("$arg"); fi
done
removed=$(( ${#ONLY[@]} - ${#filtered[@]} ))
if [[ $removed -eq 1 ]]; then
  ONLY=("${filtered[@]}")
  portable_solo=1
  test "${#ONLY[@]}" -gt 50
  echo "N51: LibraryPortableArtworkTests excluded from shard ${SHARD_INDEX} main run (${#ONLY[@]} classes remain); it runs solo below"
elif [[ $removed -ne 0 ]]; then
  echo "N51: expected at most one $portable_arg in $args_file, found $removed; refusing to guess coverage"
  exit 1
fi
mkdir -p evidence
cp -f workspace-out/shard-manifest.txt "$args_file" evidence/ 2>/dev/null || true
# PROBE v3 diagnostics (Buffy N22): prove plain launch before xcodebuild,
# and on failure print simulator log + newest crash report so the launch
# reason is in the job log instead of guessed. Non-fatal throughout.
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" && -n "${SIMULATOR_ID:-}" ]]; then
  echo "-- probe v4: arch --"
  lipo -info "$app/Primuse" || true
  lipo -info "$app/PlugIns/PrimuseTests.xctest/PrimuseTests" || true
  echo "-- probe v4: simctl install + launch --"
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
  xcrun simctl install "$SIMULATOR_ID" "$app" || echo "simctl install failed rc=$?"
  xcrun simctl launch "$SIMULATOR_ID" com.welape.yuanyin || echo "simctl launch failed rc=$?"
  sleep 5
  xcrun simctl terminate "$SIMULATOR_ID" com.welape.yuanyin || true
fi
# Buffy N28: erase simulator before testing so no App Store account or
# stale StoreKit/keychain state survives into the shard (shard 1 got live
# App Store products instead of the local .storekit config on #47).
if [[ -n "${SIMULATOR_ID:-}" ]]; then
  echo "-- N28 simctl erase before shard ${SHARD_INDEX} tests --"
  xcrun simctl shutdown "$SIMULATOR_ID" || true
  xcrun simctl erase "$SIMULATOR_ID" || true
  xcrun simctl boot "$SIMULATOR_ID" || true
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
fi
# N24: AlbumMetadataTests solo first in shard 3 (same built products, no
# second compile), then erase simulator so solo state cannot mask/help the
# full shard, then run full shard 3. Solo failure is preserved in final rc.
solo_rc=0
if [[ "${SHARD_INDEX}" == "3" ]]; then
  echo "-- N24 AlbumMetadataTests solo --"
  set +e
  xcodebuild test-without-building -xctestrun "$xctestrun" \
    -destination "$DESTINATION" \
    -resultBundlePath "evidence/AlbumMetadataSolo-$(date +%s).xcresult" \
    -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
    -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
    -maximum-test-execution-time-allowance 600 \
    -only-testing:PrimuseTests/AlbumMetadataTests 2>&1 | tee "evidence/album-metadata-solo.log"
  solo_rc=${PIPESTATUS[0]}
  set -e
  echo "N24 SOLO RESULT rc=$solo_rc"
  if [[ -n "${SIMULATOR_ID:-}" ]]; then
    xcrun simctl shutdown "$SIMULATOR_ID" || true
    xcrun simctl erase "$SIMULATOR_ID" || true
    xcrun simctl boot "$SIMULATOR_ID" || true
    xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
  fi
fi
# N51: LibraryPortableArtworkTests solo (same built products, no second
# compile), then erase simulator so solo state - including any abandoned
# task - cannot mask/help the main shard, then run the main shard (which
# no longer contains this class; see partition above). Solo failure is
# preserved in the final exit code below.
if [[ $portable_solo -eq 1 ]]; then
  echo "-- N51 LibraryPortableArtworkTests solo (shard ${SHARD_INDEX}) --"
  set +e
  xcodebuild test-without-building -xctestrun "$xctestrun" \
    -destination "$DESTINATION" \
    -resultBundlePath "evidence/LibraryPortableArtworkSolo-$(date +%s).xcresult" \
    -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
    -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
    -maximum-test-execution-time-allowance 600 \
    -only-testing:PrimuseTests/LibraryPortableArtworkTests 2>&1 | tee "evidence/library-portable-artwork-solo.log"
  portable_solo_rc=${PIPESTATUS[0]}
  set -e
  echo "N51 SOLO RESULT rc=$portable_solo_rc"
  if [[ -n "${SIMULATOR_ID:-}" ]]; then
    xcrun simctl shutdown "$SIMULATOR_ID" || true
    xcrun simctl erase "$SIMULATOR_ID" || true
    xcrun simctl boot "$SIMULATOR_ID" || true
    xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
  fi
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
  echo "-- probe v4 failure diagnostics: simulator log (last 5m) --"
  xcrun simctl spawn "$SIMULATOR_ID" log show --style compact --last 5m \
    --predicate 'process == "SpringBoard" OR eventMessage CONTAINS[c] "Primuse" OR eventMessage CONTAINS[c] "yuanyin"' \
    2>/dev/null | tail -200 || true
  echo "-- probe v4 failure diagnostics: newest crash reports --"
  ls -t ~/Library/Logs/DiagnosticReports/ 2>/dev/null | head -5 || true
  newest="$(ls -t ~/Library/Logs/DiagnosticReports/*.ips ~/Library/Logs/DiagnosticReports/*.crash 2>/dev/null | head -1 || true)"
  if [[ -n "$newest" ]]; then echo "== $newest =="; head -80 "$newest" || true; fi
fi
# N47 guard: the suite summary can lie ("0 failures" with red tests in
# the Failing tests block, #55 shard 5). Fail the job on any entry in
# that block, whatever xcodebuild's exit code / summary says.
failing_tests_entries() {
  local log="$1"
  [[ -f "$log" ]] || return 1
  awk '/^Failing tests:/ { f=1; next }
       f && /^[[:space:]]+[^[:space:]]/ { print; found=1; next }
       f && /^[^[:space:]]/ { f=0 }
       END { exit found ? 0 : 1 }' "$log"
}
if entries="$(failing_tests_entries "evidence/shard${SHARD_INDEX}.log")"; then
  echo "N47 GUARD: Failing tests block present in shard log:"
  echo "$entries"
  if [[ $rc -eq 0 ]]; then rc=1; fi
fi
if entries="$(failing_tests_entries "evidence/album-metadata-solo.log")"; then
  echo "N47 GUARD: Failing tests block present in solo log:"
  echo "$entries"
  if [[ $solo_rc -eq 0 ]]; then solo_rc=1; fi
fi
if entries="$(failing_tests_entries "evidence/library-portable-artwork-solo.log")"; then
  echo "N47 GUARD: Failing tests block present in LibraryPortableArtwork solo log:"
  echo "$entries"
  if [[ $portable_solo_rc -eq 0 ]]; then portable_solo_rc=1; fi
fi
echo "SHARD ${SHARD_INDEX} RESULTS main_rc=$rc album_solo_rc=$solo_rc library_portable_artwork_solo_rc=$portable_solo_rc (portable_solo=$portable_solo)"
if [[ $rc -eq 0 && $solo_rc -ne 0 ]]; then echo "N24: full shard passed but AlbumMetadata solo failed rc=$solo_rc"; exit $solo_rc; fi
if [[ $rc -eq 0 && $portable_solo_rc -ne 0 ]]; then echo "N51: main shard passed but LibraryPortableArtwork solo failed rc=$portable_solo_rc"; exit $portable_solo_rc; fi
exit $rc
