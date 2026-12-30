#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
# usage: apply-patch.sh <patch-file> <sha256>
cd ci/prototype
printf '%s  %s\n' "$2" "$1" | shasum -a 256 -c
python3 "$1" ../upstream
bash -n PrimuseP4/build-ios.sh
