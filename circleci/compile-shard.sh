#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
cd ci

# --- Simulator resolution (CircleCI Xcode 26.4 executor ships no pre-created
# iPhone simulator: `simctl list devices available` lookup came back empty and
# build-ios.sh exited 2 before compiling). Resolve robustly BEFORE build-ios.sh
# (it honors SIMULATOR_ID) and reuse the same device for the shard run:
#   1. explicit SIMULATOR_ID, 2. any available iPhone device,
#   3. create one from the newest available iOS runtime + newest iPhone type,
#   4. download the iOS platform if no runtime is installed, then retry create,
#   5. generic destination as last resort (compile-only; tests need a device).
simulator="${SIMULATOR_ID:-}"
find_iphone() {
  xcrun simctl list devices available -j 2>/dev/null | python3 -c '
import json,sys
try: d=json.load(sys.stdin)["devices"]
except Exception: sys.exit(0)
def ver(rt):
    import re
    m=re.search(r"iOS[- ](\d+)[-.](\d+)",rt)
    return (int(m.group(1)),int(m.group(2))) if m else (0,0)
rows=[(ver(rt),x["udid"]) for rt,items in d.items() if "iOS" in rt
      for x in items if x.get("isAvailable") and x["name"].startswith("iPhone")]
rows.sort(reverse=True)
print(rows[0][1] if rows else "")' 2>/dev/null || true
}
create_iphone() {
  local runtime devicetype
  runtime="$(xcrun simctl list runtimes -j 2>/dev/null | python3 -c '
import json,sys,re
try: rs=json.load(sys.stdin)["runtimes"]
except Exception: sys.exit(0)
def ver(r):
    m=re.match(r"(\d+)\.(\d+)",r.get("version",""))
    return (int(m.group(1)),int(m.group(2))) if m else (0,0)
rows=[(ver(r),r["identifier"]) for r in rs
      if r.get("isAvailable") and "iOS" in r.get("identifier","")]
rows.sort(reverse=True)
print(rows[0][1] if rows else "")' 2>/dev/null || true)"
  devicetype="$(xcrun simctl list devicetypes -j 2>/dev/null | python3 -c '
import json,sys,re
try: ts=json.load(sys.stdin)["devicetypes"]
except Exception: sys.exit(0)
def rank(t):
    m=re.search(r"iPhone (\d+)",t["name"])
    return (int(m.group(1)) if m else 0, "Pro" in t["name"], t["name"])
rows=[t for t in ts if t["name"].startswith("iPhone")]
rows.sort(key=rank,reverse=True)
print(rows[0]["identifier"] if rows else "")' 2>/dev/null || true)"
  echo "simulator create: runtime=${runtime:-none} devicetype=${devicetype:-none}" >&2
  if [[ -n "$runtime" && -n "$devicetype" ]]; then
    xcrun simctl create "Primuse-CI-iPhone" "$devicetype" "$runtime" 2>/dev/null || true
  fi
}
if [[ -z "$simulator" ]]; then
  echo "== simulator diagnostics =="
  xcodebuild -version || true
  xcrun simctl list runtimes || true
  xcrun simctl list devices available || true
  simulator="$(find_iphone)"
  if [[ -z "$simulator" ]]; then
    simulator="$(create_iphone | tail -1)"
    [[ -n "$simulator" ]] || simulator="$(find_iphone)"
  fi
  if [[ -z "$simulator" ]]; then
    echo "No iOS simulator runtime/device; downloading iOS platform..."
    xcodebuild -downloadPlatform iOS || true
    simulator="$(create_iphone | tail -1)"
    [[ -n "$simulator" ]] || simulator="$(find_iphone)"
  fi
fi
if [[ -n "$simulator" ]]; then
  export SIMULATOR_ID="$simulator"
  DESTINATION="platform=iOS Simulator,id=$simulator"
  echo "Using iPhone simulator: $simulator"
  xcrun simctl boot "$simulator" 2>/dev/null || true
else
  DESTINATION="generic/platform=iOS Simulator"
  echo "WARNING: no iPhone simulator resolvable; falling back to $DESTINATION" >&2
fi
# Compile once via targeted pass (same defines/probes/gates as build-ios.sh), full suite sharded below.
PRIMUSE_FULL_TESTS=0 bash prototype/PrimuseP4/build-ios.sh "$PWD/upstream" 2>&1 | tee ../build.log
cd upstream
python3 - "$SHARD_INDEX" "$SHARD_COUNT" > ../shard-args.txt <<'PYEOF'
import re,glob,sys,hashlib
idx,count=int(sys.argv[1]),int(sys.argv[2])
decl={}
for f in glob.glob('PrimuseTests/**/*.swift',recursive=True):
    s=open(f,errors='ignore').read()
    for m in re.finditer(r'(?m)^(?:@\w+\s+)*(?:private\s+|fileprivate\s+|public\s+|internal\s+)?(?:final\s+)?class\s+(\w+)\s*:\s*([A-Za-z0-9_]+)',s):
        decl.setdefault(m.group(1),m.group(2))
def is_test(c,seen=()):
    return c=='XCTestCase' or (c in decl and c not in seen and is_test(decl[c],seen+(c,)))
tests={c for c in decl if is_test(c) and c!='XCTestCase'}
for f in glob.glob('PrimuseTests/*.m'):
    s=open(f,errors='ignore').read()
    tests.update(re.findall(r'@interface\s+(\w+)\s*:\s*XCTestCase',s))
tests=sorted(tests)
assert len(tests)>=600, len(tests)
shard=[c for i,c in enumerate(tests) if i%count==idx]
# Coverage manifest: identical in every shard workflow; union of shards == all classes, disjoint.
with open('../shard-manifest.txt','w') as fh:
    fh.write(f"total={len(tests)} shards={count} sha256={hashlib.sha256(chr(10).join(tests).encode()).hexdigest()}\n")
    for i,c in enumerate(tests): fh.write(f"{i%count} {c}\n")
print(f"shard {idx}/{count}: {len(shard)} of {len(tests)} test classes",file=sys.stderr)
for c in shard: print(f"-only-testing:PrimuseTests/{c}")
PYEOF
ONLY=()
while IFS= read -r line; do ONLY+=("$line"); done < ../shard-args.txt
test "${#ONLY[@]}" -gt 50
# Simulator resolved above (before build-ios.sh); DESTINATION reused here.
xcodebuild test-without-building -project Primuse.xcodeproj -scheme Primuse \
  -configuration Debug -destination "$DESTINATION" \
  -derivedDataPath "$PWD/.primuse-consolidated-build" \
  -resultBundlePath "$PWD/PrimuseShard${SHARD_INDEX}Tests-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
  "${ONLY[@]}" CODE_SIGNING_ALLOWED=NO 2>&1 | tee "$PWD/shard${SHARD_INDEX}.log"
