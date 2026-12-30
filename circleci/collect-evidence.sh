#!/usr/bin/env bash
# Collect evidence (always): never fail the job, copy whatever exists.
# Includes evidence/preflight.log (tee'd by the preflight step) so the
# exact preflight failure line is in the stored artifact.
mkdir -p evidence
cp -f preflight.log ci/preflight.log evidence/ 2>/dev/null || true
cp -f build.log shard-manifest.txt shard-args.txt evidence/ 2>/dev/null || true
cp -f workspace-out/shard-manifest.txt evidence/ 2>/dev/null || true
cp -f ci/shard-manifest.txt ci/shard-args.txt evidence/ 2>/dev/null || true
cp -f ci/upstream/shard*.log ci/upstream/targeted.log ci/upstream/PrimuseSDKCapabilities.txt evidence/ 2>/dev/null || true
cp -Rf ci/upstream/PrimuseShard*.xcresult ci/upstream/PrimuseConsolidatedTests-*.xcresult evidence/ 2>/dev/null || true
grep -hE ": error:|^error:|Test Case .* failed|^Failed tests:|\*\* .* (FAILED|SUCCEEDED) \*\*|Executed [0-9]+ tests|Traceback|Error|FAILED" evidence/*.log 2>/dev/null | head -100 || true
ls -la evidence
