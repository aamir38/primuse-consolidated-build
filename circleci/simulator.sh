#!/usr/bin/env bash
# Resolve an iPhone simulator on CircleCI macOS executors (no pre-created
# device on Xcode 26.4 image). Sourced by build-once.sh / test-shard.sh.
# Sets SIMULATOR_ID + DESTINATION. Same logic as compile-shard.sh.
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
resolve_simulator() {
  simulator="${SIMULATOR_ID:-}"
  if [[ -z "$simulator" ]]; then
    xcodebuild -version || true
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
  export DESTINATION
}
