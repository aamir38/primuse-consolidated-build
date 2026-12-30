#!/usr/bin/env bash
# Primuse CircleCI step script (extracted verbatim from config; see circleci-config.yml).
mkdir -p evidence
cp -f build.log shard-manifest.txt shard-args.txt evidence/ 2>/dev/null || true
cp -f ci/shard-manifest.txt ci/shard-args.txt evidence/ 2>/dev/null || true
cp -f ci/upstream/shard*.log ci/upstream/targeted.log ci/upstream/PrimuseSDKCapabilities.txt evidence/ 2>/dev/null || true
cp -Rf ci/upstream/PrimuseShard*.xcresult ci/upstream/PrimuseConsolidatedTests-*.xcresult evidence/ 2>/dev/null || true
grep -hE ": error:|^error:|Test Case .* failed|^Failed tests:|\*\* .* (FAILED|SUCCEEDED) \*\*|Executed [0-9]+ tests" evidence/*.log 2>/dev/null | head -100 || true
ls -la evidence
