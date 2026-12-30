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
test -n "$xctestrun" || { echo "No .xctestrun in $products"; ls -la "$products" || true; exit 1; }
test -d "$products/Debug-iphonesimulator" || { echo "No Debug-iphonesimulator products"; exit 1; }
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
