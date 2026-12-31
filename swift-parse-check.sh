#!/bin/bash
# Buffy N56: parse-check changed Swift files locally before a push.
# Usage: bash swift-parse-check.sh <file.swift> [...]
# Catches syntax errors like a trailing closure in a guard condition
# (build 215) without spending CI minutes. Parse only, no typecheck.
set -uo pipefail
if ! command -v swiftc >/dev/null 2>&1; then
  echo "swiftc not available on this machine - parse check skipped (run on Mac/CI)" >&2
  exit 2
fi
if [ "$#" -eq 0 ]; then
  echo "usage: bash swift-parse-check.sh <file.swift> [...]" >&2
  exit 2
fi
fail=0
for f in "$@"; do
  if swiftc -parse "$f"; then echo "PARSE OK $f"; else echo "PARSE FAIL $f"; fail=1; fi
done
exit $fail
