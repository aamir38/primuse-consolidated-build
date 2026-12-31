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
mkdir -p evidence
app="workspace-out/Products/Debug-iphonesimulator/Primuse.app"
bundle_id="com.welape.yuanyin"

# N22 diagnostics: ask the simulator why a launch failed, and preserve
# crash reports as artifacts instead of guessing from xcodebuild's
# generic POSIX error. Best-effort only; never masks the real exit code.
dump_launch_diagnostics() {
  local label="$1"
  echo "== N22 launch diagnostics: $label =="
  if [[ -n "${SIMULATOR_ID:-}" ]]; then
    xcrun simctl spawn "$SIMULATOR_ID" log show --style compact --last 5m \
      --predicate 'process == "SpringBoard" OR eventMessage CONTAINS[c] "Primuse" OR eventMessage CONTAINS[c] "yuanyin"' \
      > "evidence/simlog-${label}.txt" 2>&1 || true
    tail -200 "evidence/simlog-${label}.txt" || true
  fi
  mkdir -p "evidence/crash-${label}"
  local f
  for f in $(ls -t ~/Library/Logs/DiagnosticReports/*Primuse* \
                   ~/Library/Logs/CoreSimulator/"${SIMULATOR_ID:-none}"/*Primuse* 2>/dev/null | head -5); do
    cp -f "$f" "evidence/crash-${label}/" 2>/dev/null || true
    echo "-- crash report: $f --"; head -60 "$f" || true
  done
  ls -lt ~/Library/Logs/CoreSimulator/"${SIMULATOR_ID:-none}"/ 2>/dev/null | head -20 || true
}

# Control launch (Buffy N22 step 2): prove the signed host starts at all
# before xcodebuild. Returns 0 if the app stays up for the probe window.
control_launch() {
  local target_app="$1" label="$2" log="evidence/control-${label}.log"
  echo "== N22 control launch: $label ($target_app) =="
  xcrun simctl terminate "$SIMULATOR_ID" "$bundle_id" >/dev/null 2>&1 || true
  xcrun simctl uninstall "$SIMULATOR_ID" "$bundle_id" >/dev/null 2>&1 || true
  if ! xcrun simctl install "$SIMULATOR_ID" "$target_app" >"$log" 2>&1; then
    echo "CONTROL $label: install FAILED"; cat "$log"; return 1
  fi
  xcrun simctl launch --console-pty "$SIMULATOR_ID" "$bundle_id" >>"$log" 2>&1 &
  local pid=$! waited=0
  while kill -0 "$pid" 2>/dev/null && [[ $waited -lt 15 ]]; do sleep 1; waited=$((waited+1)); done
  if kill -0 "$pid" 2>/dev/null; then
    echo "CONTROL $label: app launched and stayed up ${waited}s"
    kill "$pid" 2>/dev/null || true
    xcrun simctl terminate "$SIMULATOR_ID" "$bundle_id" >/dev/null 2>&1 || true
    tail -50 "$log" || true
    return 0
  fi
  local rc=0; wait "$pid" || rc=$?
  echo "CONTROL $label: app exited during launch window (rc=$rc after ${waited}s)"
  cat "$log" || true
  return 1
}

write_entitlements() { # $1=path $2=appgroup(0/1) $3=keychain(0/1)
  {
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">'
    echo '<plist version="1.0"><dict>'
    if [[ "$3" == "1" ]]; then
      echo '<key>keychain-access-groups</key><array><string>com.welape.yuanyin</string></array>'
    fi
    if [[ "$2" == "1" ]]; then
      echo '<key>com.apple.security.application-groups</key><array><string>group.com.welape.yuanyin</string></array>'
    fi
    echo '<key>com.apple.security.get-task-allow</key><true/>'
    echo '</dict></plist>'
  } > "$1"
}

if [[ "${PRIMUSE_ENTITLEMENT_PROBE:-0}" == "1" ]]; then
  test -d "$app" || { echo "PROBE: test host $app missing in workspace"; exit 1; }
  echo "-- N22 probe: test host entitlements in shard workspace --"
  codesign -d --entitlements :- "$app" | tee evidence/probe-entitlements.txt || true
  grep -q 'keychain-access-groups' evidence/probe-entitlements.txt \
    || echo "PROBE WARNING: keychain-access-groups absent (Xcode signing did not embed trimmed entitlements?)"
  grep -q 'group.com.welape.yuanyin' evidence/probe-entitlements.txt \
    || echo "PROBE WARNING: application group absent"
  echo "-- arch --"; lipo -info "$app/Primuse" || file "$app/Primuse" || true
  for nested in "$app"/PlugIns/*.xctest "$app"/PlugIns/*.appex; do
    [[ -d "$nested" ]] || continue
    exe="$nested/$(basename "$nested" | sed 's/\.[^.]*$//')"
    echo "-- nested $nested --"; [[ -f "$exe" ]] && { lipo -info "$exe" || true; }
  done
  xcrun simctl bootstatus "$SIMULATOR_ID" -b || true
  if control_launch "$app" "xcode-signed-full"; then
    echo "N22: Xcode-signed host launches; proceeding to shard tests"
  else
    dump_launch_diagnostics "control-full"
    # Bisect in-job (Buffy N22 step 3) so one pipeline answers which
    # entitlement breaks launch, instead of one pipeline per variant.
    # App-only re-sign of a COPY; nested bundles keep Xcode signatures.
    # First launching variant is applied to the workspace host so the
    # shard still runs and yields MediaRemote/keychain data this pass.
    fixed=""
    for variant in "appgroup 1 0" "keychain 0 1" "gta-only 0 0"; do
      set -- $variant; name="$1"; ag="$2"; kc="$3"
      copy="evidence/variant-${name}.app"; rm -rf "$copy"; cp -R "$app" "$copy"
      ent="evidence/variant-${name}.plist"; write_entitlements "$ent" "$ag" "$kc"
      codesign --force --sign - --entitlements "$ent" "$copy" || true
      if control_launch "$copy" "variant-${name}"; then
        echo "N22 BISECT: variant $name launches; applying its entitlements to workspace host"
        codesign --force --sign - --entitlements "$ent" "$app"
        codesign -d --entitlements :- "$app" | tee evidence/probe-entitlements-applied.txt || true
        fixed="$name"; rm -rf "$copy"; break
      fi
      dump_launch_diagnostics "variant-${name}"
      rm -rf "$copy"
    done
    if [[ -z "$fixed" ]]; then
      copy="evidence/variant-unsigned.app"; rm -rf "$copy"; cp -R "$app" "$copy"
      codesign --remove-signature "$copy" || true
      if control_launch "$copy" "variant-unsigned"; then
        echo "N22 BISECT: only unsigned host launches; removing workspace host signature so shard runs (entitlements absent, expect app-group/keychain failures)"
        codesign --remove-signature "$app" || true
        fixed="unsigned"
      fi
      rm -rf "$copy"
    fi
    echo "N22 BISECT RESULT: fixed=${fixed:-none}"
    [[ -n "$fixed" ]] || { echo "N22: no variant launches; see evidence/simlog-*.txt and crash reports"; exit 1; }
  fi
  xcrun simctl terminate "$SIMULATOR_ID" "$bundle_id" >/dev/null 2>&1 || true
  xcrun simctl uninstall "$SIMULATOR_ID" "$bundle_id" >/dev/null 2>&1 || true
fi

ONLY=()
while IFS= read -r line; do ONLY+=("$line"); done < "$args_file"
test "${#ONLY[@]}" -gt 50
cp -f workspace-out/shard-manifest.txt "$args_file" evidence/ 2>/dev/null || true
set +e
xcodebuild test-without-building -xctestrun "$xctestrun" \
  -destination "$DESTINATION" \
  -resultBundlePath "evidence/PrimuseShard${SHARD_INDEX}Tests-$(date +%s).xcresult" \
  -parallel-testing-enabled YES -parallel-testing-worker-count 1 \
  -test-timeouts-enabled YES -default-test-execution-time-allowance 300 \
  -maximum-test-execution-time-allowance 600 \
  "${ONLY[@]}" 2>&1 | tee "evidence/shard${SHARD_INDEX}.log"
rc=${PIPESTATUS[0]}
set -e
if [[ $rc -ne 0 ]]; then
  dump_launch_diagnostics "xcodebuild-fail"
fi
exit $rc
