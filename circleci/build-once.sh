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
# N22 LAUNCH FIX: #36/#41 post-hoc `codesign --force --sign -` on every
# nested framework/appex/xctest/dylib + app with trimmed entitlements
# produced a host that will not launch (FBProcessExit 64 / POSIX 3, 0
# tests) even with get-task-allow. Manual re-signing strips nested
# entitlements/seals Xcode put there and embeds no DER/launch-constraint
# data. Let Xcode sign instead: build-for-testing with Sign-to-Run-Locally
# (identity "-"), manual style, no provisioning, trimmed entitlements
# file (keychain + app group + get-task-allow only; full
# Primuse.entitlements carries CarPlay/iCloud/AppAttest restricted keys).
# Forced even if an .xctestrun exists so signing settings actually apply;
# incremental over the targeted compile, so this is near-no-op compile.
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" ]]; then
  ent="$PWD/probe-entitlements.plist"
  cat > "$ent" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>keychain-access-groups</key>
	<array>
		<string>com.welape.yuanyin</string>
	</array>
	<key>com.apple.security.application-groups</key>
	<array>
		<string>group.com.welape.yuanyin</string>
	</array>
	<key>com.apple.security.get-task-allow</key>
	<true/>
</dict>
</plist>
PLIST
  defines="$(cat upstream/PrimuseSDKCapabilities.txt 2>/dev/null || true)"
  echo "== N22 probe: Xcode ad-hoc signing via build-for-testing (defines:$defines) =="
  xcodebuild build-for-testing -project upstream/Primuse.xcodeproj -scheme Primuse \
    -configuration Debug -destination "$DESTINATION" \
    -derivedDataPath "$PWD/upstream/.primuse-consolidated-build" \
    "OTHER_SWIFT_FLAGS=\$(inherited)$defines" \
    CODE_SIGNING_ALLOWED=YES CODE_SIGNING_REQUIRED=NO \
    CODE_SIGN_IDENTITY="-" CODE_SIGN_STYLE=Manual \
    DEVELOPMENT_TEAM="" PROVISIONING_PROFILE_SPECIFIER="" \
    CODE_SIGN_ENTITLEMENTS="$ent" 2>&1 | tee -a ../build.log
  xctestrun="$(ls -t "$products"/*.xctestrun 2>/dev/null | head -1 || true)"
elif [[ -z "$xctestrun" ]]; then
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
if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" ]]; then
  app="$products/Debug-iphonesimulator/Primuse.app"
  test -d "$app" || { echo "PROBE: test host $app missing"; exit 1; }
  echo "== N22 probe: signed host verification (no post-hoc re-signing) =="
  codesign --verify --verbose=2 "$app" || echo "PROBE WARNING: app codesign verify failed"
  echo "-- app entitlements --"; codesign -d --entitlements :- "$app" || true
  echo "-- app arch --"; lipo -info "$app/Primuse" || file "$app/Primuse" || true
  for nested in "$app"/PlugIns/*.xctest "$app"/PlugIns/*.appex; do
    [[ -d "$nested" ]] || continue
    echo "-- nested: $nested --"
    codesign --verify --verbose=2 "$nested" || echo "PROBE WARNING: nested verify failed: $nested"
    codesign -d --entitlements :- "$nested" || true
    exe="$nested/$(basename "$nested" | sed 's/\.[^.]*$//')"
    [[ -f "$exe" ]] && { lipo -info "$exe" || file "$exe" || true; }
  done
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
echo "== workspace-out size =="
du -sh "$out" "$out/Products/Debug-iphonesimulator"
ls -la "$out" "$out/Products"
