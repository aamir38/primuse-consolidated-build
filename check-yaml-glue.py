#!/usr/bin/env python3
"""Fail if YAML folding glues a patch command onto a shasum check.

Folded single-quoted scalars turn a single newline into a space, so a
script line like `python3 p28.py ...` directly followed by a
`printf ... | shasum -a 256 -c` line parses as ONE command and the
shasum check reads empty output. This bit Codemagic three times and
Bitrise once (217 glued lines, N88). Parse configs as YAML and check
the parsed script lines, never the raw file.
"""
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: pip install pyyaml")

CONFIGS = [
    "bitrise.yml",
    "codemagic.yaml",
    ".circleci/config.yml",
    "primuse-p18-shards.yml.txt",
    "primuse-p4.yml.txt",
]


def strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)
    elif isinstance(node, str):
        yield node


def main(paths):
    bad = 0
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        glued = [
            line
            for text in strings(doc)
            for line in text.split("\n")
            if "shasum -a 256 -c" in line and "python3 p" in line
        ]
        print(f"{path}: {len(glued)} glued")
        for line in glued[:3]:
            print(f"  GLUED: {line.strip()[:160]}")
        bad += len(glued)
    if bad:
        sys.exit(f"FAIL: {bad} glued command lines")
    print("OK: 0 glued command lines")


if __name__ == "__main__":
    main(sys.argv[1:] or CONFIGS)
