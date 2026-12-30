#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
cd ci/prototype
printf '%s  %s\n' 'd0b4d7dd9a4871852d71ff94bbc32dcf514ae829744752f866cabcfc49714027' 'Primuse-Consolidated-P13.zip' | shasum -a 256 -c
unzip -q Primuse-Consolidated-P13.zip
printf '%s  %s\n' 'f06699ab6de950e3fb9ce96314c5cf7498f572da8be07c2fc2b753ff27003aa6' 'p14.py' | shasum -a 256 -c
python3 p14.py
bash -n PrimuseP4/build-ios.sh
