#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
cd ci/prototype
printf '%s  %s\n' 'd0b4d7dd9a4871852d71ff94bbc32dcf514ae829744752f866cabcfc49714027' 'Primuse-Consolidated-P13.zip' | shasum -a 256 -c
unzip -q Primuse-Consolidated-P13.zip
printf '%s  %s\n' '6a03a67dead2f88895dcc01185c450059d40a369b62e17cc30684743c043482f' 'p14.py' | shasum -a 256 -c
python3 p14.py
bash -n PrimuseP4/build-ios.sh
