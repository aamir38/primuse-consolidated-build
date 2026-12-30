#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -o pipefail
cd ci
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
simulator="${SIMULATOR_ID:-$(xcrun simctl list devices available -j | python3 -c 'import json,sys; d=json.load(sys.stdin)["devices"]; rows=[x for runtime,items in reversed(list(d.items())) if "iOS" in runtime for x in items if x.get("isAvailable") and x["name"].startswith("iPhone")]; print(rows[0]["udid"] if rows else "")')}"
test -n "$simulator"
xcodebuild test-without-building -project Primuse.xcodeproj -scheme Primuse \
  -configuration Debug -destination "platform=iOS Simulator,id=$simulator" \
  -derivedDataPath "$PWD/.primuse-consolidated-build" \
  -resultBundlePath "$PWD/PrimuseShard${SHARD_INDEX}Tests-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 2 \
  "${ONLY[@]}" CODE_SIGNING_ALLOWED=NO 2>&1 | tee "$PWD/shard${SHARD_INDEX}.log"
