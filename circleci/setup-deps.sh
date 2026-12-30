#!/usr/bin/env bash
# Verify every external tool / library the CircleCI scripts (and the
# downstream build-ios.sh -> gate.py chain) assume, before layout/compile.
# Audit 2026-12-30:
#   circleci/*.sh : rsync, git, git-lfs, shasum, unzip, curl, grep, tee,
#                   python3 (stdlib only: json/re/os/shutil/plistlib/glob/
#                   hashlib/sys), xcodebuild, xcrun simctl
#   patch/preflight python (p14-p20, test_patch, install, preflight):
#                   stdlib only, NO PyYAML import anywhere
#   build-ios.sh  : xcodegen 2.46.0 (xcodegen.sh), swiftc via xcrun,
#                   gate.py (stdlib) which shells out to:
#                     ruby check-widget-platforms.rb  (require "yaml" = psych)
#                     ruby check-localizations.rb     (json/open3/pathname/set)
#                     bash check-branding.sh          (git, PlistBuddy)
#                     python3 check-*.py              (stdlib only)
# The yaml failure is Ruby psych, not PyYAML: pip cannot fix it. System
# /usr/bin/ruby ships psych; a Homebrew ruby earlier in PATH may not.
# Config PATH is system-first; this script proves it and repairs if needed.
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
echo "== tool audit =="
for tool in git git-lfs rsync curl unzip shasum grep tee python3 ruby xcodebuild xcrun /usr/bin/plutil /usr/libexec/PlistBuddy; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "OK   $tool -> $(command -v "$tool")"
  else
    echo "MISS $tool"
    exit 1
  fi
done
# python3 full-path check: every script (circleci/*.sh, p14-p20,
# test_patch/install/preflight, downstream gate check-*.py) invokes bare
# `python3`, so it must resolve to a working interpreter, not a broken
# pyenv/Homebrew shim (executor profile already showed missing
# pyenv-version-name). Prove bare and system python3, repair PATH if the
# bare one is broken but /usr/bin/python3 works.
echo "== python3 full-path check =="
echo "command -v python3: $(command -v python3 || echo MISSING)"
ls -l "$(command -v python3 2>/dev/null)" /usr/bin/python3 2>/dev/null || true
if ! python3 -c 'import sys, json, re, os, shutil, plistlib, glob, hashlib; print("bare python3 OK:", sys.executable, sys.version)' 2>/dev/null; then
  echo "bare python3 broken; trying /usr/bin/python3"
  /usr/bin/python3 -c 'import sys; print("system python3 OK:", sys.executable, sys.version)'
  echo 'export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"' >> "$BASH_ENV"
  export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
  hash -r
  echo "command -v python3 after PATH repair: $(command -v python3)"
fi
python3 --version
python3 -c 'import sys; print("sys.executable:", sys.executable)'
/usr/bin/python3 --version 2>/dev/null || echo "WARNING: /usr/bin/python3 unavailable (bare python3 proven above)"
ruby --version
# Ruby yaml (psych) is required by gate check-widget-platforms.rb.
if ! ruby -ryaml -e 'YAML.load("a: 1")' 2>/dev/null; then
  echo "ruby yaml (psych) missing in $(command -v ruby); trying /usr/bin/ruby"
  if /usr/bin/ruby -ryaml -e 'YAML.load("a: 1")' 2>/dev/null; then
    # Persist system-first PATH for later steps (gate invokes bare `ruby`).
    echo 'export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"' >> "$BASH_ENV"
    export PATH="/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
    hash -r
  else
    echo "installing psych gem"
    gem install psych --no-document || sudo gem install psych --no-document
  fi
fi
ruby -ryaml -e 'puts "ruby yaml OK: #{YAML.load(%q{a: 1}).inspect}"'
# Python yaml: no script imports it (audited), but install if cheap so any
# downstream import cannot fail the build. Non-fatal: pip may be absent or
# externally-managed, and nothing in the audited chain needs it.
if python3 -c 'import yaml' 2>/dev/null; then
  echo "python yaml OK"
else
  echo "python yaml missing (not required by audited scripts); attempting pip install pyyaml"
  python3 -m pip install --user --quiet pyyaml 2>/dev/null \
    || python3 -m pip install --quiet --break-system-packages pyyaml 2>/dev/null \
    || echo "WARNING: pyyaml install unavailable; continuing (no audited import)"
  python3 -c 'import yaml; print("python yaml OK after install")' 2>/dev/null || true
fi
echo "setup-deps OK"
