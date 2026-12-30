#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
cd ci
python3 prototype/PrimuseP4/tests/test_patch.py upstream
python3 prototype/PrimuseP4/install.py upstream
python3 prototype/PrimuseP4/preflight.py upstream --package prototype/PrimuseP4
