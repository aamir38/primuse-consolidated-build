#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
xcodebuild -version
# Full distribution required: presets load from ../share relative to binary.
DIST="$HOME/xcodegen-dist"
if [[ -x "$DIST/bin/xcodegen" && -f "$DIST/share/xcodegen/SettingPresets/base.yml" ]]; then
  export PATH="$DIST/bin:$PATH"
elif command -v xcodegen >/dev/null && xcodegen --version | grep -q '2[.]46[.]0'; then
  : # system XcodeGen in place, never copy lone binary
else
  curl -fsSL -o /tmp/xcodegen.zip https://github.com/yonaskolb/XcodeGen/releases/download/2.46.0/xcodegen.zip
  echo "4d9e34b62172d645eed6457cac13fc222569974098ef4ee9c3368bedf0196806  /tmp/xcodegen.zip" | shasum -a 256 -c
  rm -rf "$DIST" /tmp/xcodegen-dl
  mkdir -p "$DIST"
  unzip -oq /tmp/xcodegen.zip -d /tmp/xcodegen-dl
  cp -R /tmp/xcodegen-dl/xcodegen/. "$DIST/"
  chmod +x "$DIST/bin/xcodegen"
  export PATH="$DIST/bin:$PATH"
fi
xcodegen --version | grep -q '2[.]46[.]0'
xcodegen_bin="$(python3 -c 'import os,shutil; print(os.path.realpath(shutil.which("xcodegen")))')"
presets="$(dirname "$xcodegen_bin")/../share/xcodegen/SettingPresets"
for f in base.yml Configs/debug.yml Configs/release.yml Platforms/iOS.yml Platforms/macOS.yml SupportedDestinations/iOS.yml SupportedDestinations/macOS.yml; do
  test -f "$presets/$f" || { echo "XcodeGen preset missing: $presets/$f"; exit 1; }
done
echo "XcodeGen presets OK: $presets"
# Persist PATH for later CircleCI steps
echo "export PATH=$(dirname "$xcodegen_bin"):$PATH" >> "$BASH_ENV"
