# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""Generate shard manifest + per-shard -only-testing args for all shards.

Usage: shard-manifest.py <upstream-dir> <shard-count> <out-dir>
Same transitive-XCTestCase-closure logic as compile-shard.sh inline python:
618 classes, round-robin, union == all, disjoint, >=600 asserted.
"""
import glob
import hashlib
import os
import re
import sys

upstream, count, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
os.makedirs(out, exist_ok=True)
decl = {}
for f in glob.glob(os.path.join(upstream, 'PrimuseTests/**/*.swift'), recursive=True):
    s = open(f, encoding='utf-8', errors='ignore').read()
    for m in re.finditer(r'(?m)^(?:@\w+\s+)*(?:private\s+|fileprivate\s+|public\s+|internal\s+)?(?:final\s+)?class\s+(\w+)\s*:\s*([A-Za-z0-9_]+)', s):
        decl.setdefault(m.group(1), m.group(2))


def is_test(c, seen=()):
    return c == 'XCTestCase' or (c in decl and c not in seen and is_test(decl[c], seen + (c,)))


tests = {c for c in decl if is_test(c) and c != 'XCTestCase'}
for f in glob.glob(os.path.join(upstream, 'PrimuseTests/*.m')):
    s = open(f, encoding='utf-8', errors='ignore').read()
    tests.update(re.findall(r'@interface\s+(\w+)\s*:\s*XCTestCase', s))
tests = sorted(tests)
assert len(tests) >= 600, len(tests)
with open(os.path.join(out, 'shard-manifest.txt'), 'w', encoding='utf-8') as fh:
    fh.write(f"total={len(tests)} shards={count} sha256={hashlib.sha256(chr(10).join(tests).encode()).hexdigest()}\n")
    for i, c in enumerate(tests):
        fh.write(f"{i % count} {c}\n")
for idx in range(count):
    shard = [c for i, c in enumerate(tests) if i % count == idx]
    assert len(shard) > 50, (idx, len(shard))
    with open(os.path.join(out, f'shard-{idx}-args.txt'), 'w', encoding='utf-8') as fh:
        for c in shard:
            fh.write(f"-only-testing:PrimuseTests/{c}\n")
    print(f"shard {idx}/{count}: {len(shard)} of {len(tests)} test classes", file=sys.stderr)
