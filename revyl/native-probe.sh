#!/usr/bin/env bash
# Revyl remote-build native XCTest probe: ONE targeted class only.
# Runs on the Revyl macOS build runner (image pinned to Xcode 27.2 by
# revyl/probe.py / .revyl/config.yaml). Replicates the proven CircleCI
# compile-once assembly exactly (layout, P13 zip + p14-p21 SHA-pinned
# chain, preflight, XcodeGen 2.46.0 full distribution, simulator
# resolution), then PRIMUSE_FULL_TESTS=0 build-ios.sh, whose targeted
# pass compiles the full app + PrimuseTests target and runs only
# PrimuseTests/PrimuseConsolidatedSearchTests. No full suite, no device
# session, no Revyl computer, no fingerprint reuse.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export BASH_ENV="${BASH_ENV:-/tmp/revyl-bash-env}"
touch "$BASH_ENV"
unset REVYL_USE_FINGERPRINT REVYL_COMPUTER_ID || true

echo "== toolchain gate: Xcode >= 27.2 (AssetPackManager.localSize SDK) =="
xcodebuild -version
python3 - <<'PY'
import re, subprocess, sys
out = subprocess.check_output(["xcodebuild", "-version"], text=True)
m = re.search(r"Xcode\s+(\d+)\.(\d+)(?:\.(\d+))?", out)
if not m:
    sys.exit(f"cannot parse Xcode version from: {out!r}")
ver = tuple(int(x or 0) for x in m.groups())
print("xcode_version:", ".".join(map(str, ver)))
if ver < (27, 2, 0):
    sys.exit(f"Xcode {ver} < 27.2; aborting before compile (wrong image?)")
PY
xcrun --sdk iphonesimulator --show-sdk-version || true

bash circleci/setup-deps.sh
# shellcheck disable=SC1090
source "$BASH_ENV" || true
bash circleci/layout.sh
bash circleci/apply-p14.sh
bash circleci/apply-patch.sh p15.py 771b616ddc6569ccb57eb54d9a8ad4cd4d5b8ed4357ae6bede24f1009f8dc561
bash circleci/apply-patch.sh p16.py 75b5b62159f34b23f9099418d0c5f385f12118dc7070341745f8e2d0b5e1a980
bash circleci/apply-patch.sh p17.py 44bb559f369bff913808f236d2c32d90426471cae4ac9424bd359882ade1aecb
bash circleci/apply-patch.sh p18.py 2e93c8cc67d60faf4b707d538c5309feedbd4ba0e6114523f6821c83acdbc500
bash circleci/apply-patch.sh p19.py c1ca9452e9c9bb3cfa05c85c612d321abe8bed3bcc128b0f52519b92a63dcc5b
bash circleci/apply-patch.sh p20.py 50385619d5e1fafe95fabe03f28613689a70ba127a79b2dfd3898b83c81bcbc6
bash circleci/apply-patch.sh p21.py ffd71ecd17e6ddee9cf19f932d562678e737212bb95dffc30805af07f87ac103
mkdir -p evidence
bash -x circleci/preflight.sh 2>&1 | tee evidence/preflight.log
bash circleci/xcodegen.sh
# shellcheck disable=SC1090
source "$BASH_ENV" || true

# shellcheck disable=SC1091
source circleci/simulator.sh
# Revyl runner may preset SIMULATOR_ID/DESTINATION to its own device
# identifiers (not a CoreSimulator UDID); trusting them verbatim makes
# xcodebuild reject -destination parsing (exit 64) before compiling.
# Ignore presets, resolve a real local iPhone, then validate strictly.
echo "preset_simulator_id: ${SIMULATOR_ID:-<unset>} preset_destination: ${DESTINATION:-<unset>}"
unset SIMULATOR_ID DESTINATION
resolve_simulator
# Sanitize: keep only a bare UUID (strip whitespace/CR/extra tokens).
SIMULATOR_ID="$(printf '%s' "${SIMULATOR_ID:-}" | grep -Eo '[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}' | head -1 || true)"
# Verify it is an available local device; otherwise create/find one.
if [[ -z "$SIMULATOR_ID" ]] || ! xcrun simctl list devices available | grep -qF "$SIMULATOR_ID"; then
  echo "resolved simulator not available locally; creating/finding iPhone" >&2
  xcrun simctl list devices available >&2 || true
  SIMULATOR_ID="$(create_iphone | grep -Eo '[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}' | tail -1 || true)"
  [[ -n "$SIMULATOR_ID" ]] || SIMULATOR_ID="$(find_iphone | grep -Eo '[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}' | head -1 || true)"
fi
if [[ -z "$SIMULATOR_ID" ]]; then
  echo "No iPhone simulator resolvable on Revyl runner; aborting" >&2
  exit 2
fi
export SIMULATOR_ID
DESTINATION="platform=iOS Simulator,id=$SIMULATOR_ID"
export DESTINATION
xcrun simctl boot "$SIMULATOR_ID" 2>/dev/null || true
echo "simulator_id: $SIMULATOR_ID destination: $DESTINATION"

repo_root="$PWD"
cd ci
PRIMUSE_FULL_TESTS=0 bash prototype/PrimuseP4/build-ios.sh "$PWD/upstream" \
  2>&1 | tee ../revyl-targeted.log
cd "$repo_root"

# Evidence gate: the one targeted class actually ran and passed.
grep -q "Targeted simulator test pass completed" revyl-targeted.log
if grep -E "PrimuseConsolidatedSearchTests.*failed|Test Case .* failed" revyl-targeted.log; then
  echo "targeted class failure lines present" >&2
  exit 1
fi
passed="$(grep -cE "PrimuseConsolidatedSearchTests" revyl-targeted.log || true)"
echo "targeted_class_log_lines: $passed"
test "$passed" -ge 1

app="ci/upstream/.primuse-consolidated-build/Build/Products/Debug-iphonesimulator/Primuse.app"
test -d "$app"
mkdir -p build
rm -rf build/Primuse.app
cp -R "$app" build/Primuse.app
test -d build/Primuse.app
echo "REVYL_NATIVE_PROBE_OK class=PrimuseTests/PrimuseConsolidatedSearchTests artifact=build/Primuse.app"
