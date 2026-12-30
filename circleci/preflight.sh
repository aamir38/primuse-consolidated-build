#!/usr/bin/env bash
# Primuse CircleCI step script. Config tees stdout+stderr to
# evidence/preflight.log (mkdir -p evidence && bash -x circleci/preflight.sh
# 2>&1 | tee evidence/preflight.log; shell pipefail preserves exit code),
# so the exact failing check is in the stored artifact even on failure.
set -xeuo pipefail
export PYTHONUTF8=1 LANG=C.UTF-8 LC_ALL=C.UTF-8
echo "preflight python3: $(command -v python3 || echo MISSING)"
python3 --version
python3 -c 'import sys; print("sys.executable:", sys.executable)'
ls -l "$(command -v python3)" /usr/bin/python3 2>/dev/null || true
/usr/bin/python3 --version 2>/dev/null || echo "WARNING: /usr/bin/python3 unavailable"
cd ci
python3 prototype/PrimuseP4/tests/test_patch.py upstream
python3 prototype/PrimuseP4/install.py upstream
python3 prototype/PrimuseP4/preflight.py upstream --package prototype/PrimuseP4
echo "preflight OK"
