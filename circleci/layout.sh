#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
set -euo pipefail
mkdir -p ci/prototype
# Repo root is the prototype package; mirror GitHub layout ci/prototype + ci/upstream
rsync -a --exclude ci --exclude .git ./ ci/prototype/
git lfs install
git clone https://github.com/chenqi92/primuse.git ci/upstream
cd ci/upstream
git checkout d91b91108c028af628ff14db3f56f7e0606d0f4a
git lfs pull
