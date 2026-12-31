#!/usr/bin/env bash
# Compile ONCE (build job): targeted pass via build-ios.sh compiles the full
# app + PrimuseTests target (same probes/defines/gates as before, targeted
# class run as gate), then stage the .xctestrun + Debug-iphonesimulator
# products + all shard args into workspace-out/ for persist_to_workspace.
# Test jobs then run test-without-building against this bundle: no recompile.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
# shellcheck disable=SC1091
source circleci/simulator.sh
resolve_simulator
repo_root="$PWD"
cd ci
PRIMUSE_FULL_TESTS=0 bash prototype/PrimuseP4/build-ios.sh "$PWD/upstream" 2>&1 | tee ../build.log
products="$PWD/upstream/.primuse-consolidated-build/Build/Products"
xctestrun="$(ls -t "$products"/*.xctestrun 2>/dev/null | head -1 || true)"
if [[ -z "$xctestrun" ]]; then
  # `xcodebuild test` (targeted gate above) emits no .xctestrun;
  # build-for-testing does. Same scheme/config/destination/defines
  # (PrimuseSDKCapabilities.txt = swift_defines probed by build-ios.sh),
  # incremental over the targeted compile, so this is near-no-op.
  defines="$(cat upstream/PrimuseSDKCapabilities.txt 2>/dev/null || true)"
  echo "No .xctestrun from test action; running build-for-testing (defines:$defines)"
  xcodebuild build-for-testing -project upstream/Primuse.xcodeproj -scheme Primuse \
    -configuration Debug -destination "$DESTINATION" \
    -derivedDataPath "$PWD/upstream/.primuse-consolidated-build" \
    "OTHER_SWIFT_FLAGS=\$(inherited)$defines" CODE_SIGNING_ALLOWED=NO 2>&1 | tee -a ../build.log
  xctestrun="$(ls -t "$products"/*.xctestrun 2>/dev/null | head -1 || true)"
fi
test -n "$xctestrun" || { echo "No .xctestrun in $products"; ls -la "$products" || true; exit 1; }
test -d "$products/Debug-iphonesimulator" || { echo "No Debug-iphonesimulator products"; exit 1; }
# P25 ENTITLEMENT PROBE (test host only, easily revertible: set
# PRIMUSE_ENTITLEMENT_PROBE=0 / remove env from .circleci/config.yml and
# restore shard matrix 0-5; device/IPA build is a separate path and is
# untouched). CI builds CODE_SIGNING_ALLOWED=NO, so the simulator test
# host carries no keychain-access-groups / application-groups and
# SecItem returns -34018 / app-group container is nil. Ad-hoc sign
# (identity "-") the staged simulator test host with trimmed
# entitlements (only those two groups; full Primuse.entitlements has
# CarPlay/AppAttest/iCloud entries ad-hoc signing may reject).
# Post-build codesign is used instead of xcodebuild signing settings
# because build-ios.sh hardcodes CODE_SIGNING_ALLOWED=NO for the
# targeted gate and a settings change may not re-sign incrementally;
# this signs exactly the bundle persisted to test shards.
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" ]]; then
  # PROBE v3 (2026-12-31): post-hoc ad-hoc resigning (v1/v2, pipelines
  # #36/#41) made the simulator host fail to launch (0 tests, POSIX 3 /
  # FBProcessExit) even with get-task-allow=true verified. Instead let
  # Xcode itself sign during build-for-testing, exactly as a normal
  # simulator Debug build: ad-hoc identity, manual style, no profile,
  # project entitlements expanded with the project team prefix
  # (keychain group becomes <team>.com.welape.yuanyin, app group kept,
  # get-task-allow added by Xcode for Debug). Incremental over the
  # targeted compile, so this should only relink/resign.
  defines="$(cat upstream/PrimuseSDKCapabilities.txt 2>/dev/null || true)"
  echo "== P25 entitlement probe v3: Xcode-signed build-for-testing =="
  xcodebuild build-for-testing -project upstream/Primuse.xcodeproj -scheme Primuse \
    -configuration Debug -destination "$DESTINATION" \
    -derivedDataPath "$PWD/upstream/.primuse-consolidated-build" \
    "OTHER_SWIFT_FLAGS=\$(inherited)$defines" \
    CODE_SIGNING_ALLOWED=YES CODE_SIGNING_REQUIRED=NO CODE_SIGN_INJECT_BASE_ENTITLEMENTS=YES \
    CODE_SIGN_IDENTITY=- CODE_SIGN_STYLE=Manual \
    PROVISIONING_PROFILE_SPECIFIER= DEVELOPMENT_TEAM=2U97K3U27A \
    2>&1 | tee -a ../build.log
  xctestrun="$(ls -t "$products"/*.xctestrun 2>/dev/null | head -1 || true)"
  test -n "$xctestrun" || { echo "PROBE v3: no .xctestrun after signed build"; exit 1; }
  app="$products/Debug-iphonesimulator/Primuse.app"
  test -d "$app" || { echo "PROBE v3: test host $app missing"; exit 1; }
  codesign --verify --verbose=2 "$app"
  echo "-- test host entitlements after probe v4 signing (simulated) --"
  # Simulator builds carry entitlements in __TEXT,__entitlements via the
  # Simulated.xcent, NOT in the code signature (Buffy N23, #44): codesign
  # -d legitimately prints an empty dict. Read the section + copy xcent.
  codesign -d --entitlements :- "$app" || true
  otool -X -s __TEXT __entitlements "$app/Primuse" | head -5 || true
  xcent="$(ls -t "$PWD"/upstream/.primuse-consolidated-build/Build/Intermediates.noindex/Primuse.build/Debug-iphonesimulator/Primuse.build/*-Simulated.xcent 2>/dev/null | head -1 || true)"
  if [[ -n "$xcent" ]]; then cp -f "$xcent" ../simulated-entitlements.xcent; plutil -p ../simulated-entitlements.xcent || cat ../simulated-entitlements.xcent; fi
fi
out="$repo_root/workspace-out"
rm -rf "$out"
mkdir -p "$out/Products"
# Preserve relative layout: xctestrun references __TESTROOT__/Debug-iphonesimulator/...
cp "$xctestrun" "$out/Products/"
cp -R "$products/Debug-iphonesimulator" "$out/Products/"
# Defensively rewrite any absolute build-machine paths in the xctestrun plist
# to __TESTROOT__ so the bundle is portable to test-job machines.
python3 - "$out/Products/$(basename "$xctestrun")" "$products" <<'PYEOF'
import plistlib, sys
path, products = sys.argv[1], sys.argv[2]
with open(path, 'rb') as fh:
    data = plistlib.load(fh)
def fix(v):
    if isinstance(v, str):
        return v.replace(products, '__TESTROOT__')
    if isinstance(v, list):
        return [fix(x) for x in v]
    if isinstance(v, dict):
        return {k: fix(x) for k, x in v.items()}
    return v
with open(path, 'wb') as fh:
    plistlib.dump(fix(data), fh)
print("xctestrun paths normalized:", path)
PYEOF
python3 "$repo_root/circleci/shard-manifest.py" "$PWD/upstream" "${SHARD_COUNT:-6}" "$out"
cp -f ../build.log upstream/targeted.log upstream/PrimuseSDKCapabilities.txt "$out/" 2>/dev/null || true
cp -f ../simulated-entitlements.xcent "$out/" 2>/dev/null || true
echo "== workspace-out size =="
du -sh "$out" "$out/Products/Debug-iphonesimulator"
ls -la "$out" "$out/Products"
