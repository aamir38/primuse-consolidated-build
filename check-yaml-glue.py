#!/usr/bin/env python3
"""Fail if YAML folding glues a second command onto a python3 patch line.

Folded single-quoted scalars turn a single newline into a space, so a
script line like `python3 p28.py ...` directly followed by a
`printf ... | shasum -a 256 -c` line parses as ONE command and the
shasum check reads empty output. This bit Codemagic three times and
Bitrise once (217 glued lines, N88). Parse configs as YAML and check
the parsed script lines, never the raw file.

P60 (N89/N90): widened beyond the shasum form. A parsed line that
holds a `python3 p...` patch/preflight command plus ANY second
command fails: an operator-joined command (`&&`, `||`, `;`, `|`,
`&`), a bare second command word folded onto the line (the
`python3 p59.py ../upstream bash -n ...` form), a second `python3`,
or a command folded in front of the python3. Legitimate single
commands pass: plain arguments, flags, quoted strings, redirects
(`> log`, `2>&1`), env assignments and trailing comments.

Missing PyYAML is a clear SKIP (exit 0, message says the guard did
not run), not a config failure (N89 point 1). Every CI job that
runs test_patch installs pyyaml first, so in CI the guard runs.
"""
import re
import shlex
import sys

try:
    import yaml
except ImportError:
    yaml = None

CONFIGS = [
    "bitrise.yml",
    "codemagic.yaml",
    ".circleci/config.yml",
    "primuse-p18-shards.yml.txt",
    "primuse-p4.yml.txt",
]

# Script token right after python3: pN.py, prototype/PrimuseP4/...,
# PrimuseP4/... (Bitrise layout), ./pN.py. All are the same class.
SCRIPT_RE = re.compile(r"^(?:\./)?(?:p\d+\.py|prototype/|PrimuseP4/)")
ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
OPERATORS = {"&&", "||", ";", "|", "&", ";;", "|&"}
REDIRECTS = {">", ">>", "<", "<<", ">&", "<&", ">|"}
# Bare words that can only be a second command when they appear as a
# separate token after the script and its arguments. Paths, flags and
# values do not collide with these.
COMMANDS = {
    "printf", "echo", "bash", "sh", "shasum", "sha256sum", "cd", "test",
    "unzip", "zip", "curl", "wget", "grep", "tee", "mkdir", "cp", "mv",
    "rm", "ls", "cat", "chmod", "export", "set", "source", "xcodebuild",
    "xcrun", "git", "ruby", "pip", "pip3", "python", "python3", "find",
    "sed", "awk", "head", "tail", "touch", "ln", "rsync", "env",
}


def tokens(line):
    lex = shlex.shlex(line, posix=True, punctuation_chars=";|&<>")
    lex.whitespace_split = True
    return list(lex)


def is_glued(line):
    """True when one parsed script line holds python3 p... + 2nd command."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return False
    if "python3 p" not in line and "python3 PrimuseP4/" not in line \
            and "python3 ./p" not in line:
        return False
    try:
        toks = tokens(line)
    except ValueError:
        # Unbalanced quotes on a python3 patch line: folding damage.
        return True
    # Locate python3 in command position (start, or after env assigns).
    idx = None
    for i, tok in enumerate(toks):
        if tok == "python3" and i + 1 < len(toks) \
                and SCRIPT_RE.match(toks[i + 1]):
            idx = i
            break
    if idx is None:
        return False
    # Anything before python3 that is not an env assignment is a
    # command folded in front of it (operators handled below too).
    if any(not ENV_RE.match(tok) for tok in toks[:idx]):
        return True
    rest = toks[idx + 2:]
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok in OPERATORS:
            return True
        if tok in REDIRECTS or re.fullmatch(r"\d+", tok) and i + 1 < len(rest) \
                and rest[i + 1] in REDIRECTS:
            i += 2  # redirect operator + its target / fd number
            continue
        if tok in COMMANDS:
            return True
        i += 1
    return False


def strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)
    elif isinstance(node, str):
        yield node


def glued_lines(path):
    with open(path, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    return [
        line
        for text in strings(doc)
        for line in text.split("\n")
        if is_glued(line)
    ]


def main(paths):
    if yaml is None:
        print("SKIP: PyYAML not installed, YAML glue guard did not run. "
              "Install it with: python3 -m pip install pyyaml "
              "(CI jobs that run test_patch install it first).")
        return 0
    bad = 0
    for path in paths:
        glued = glued_lines(path)
        print(f"{path}: {len(glued)} glued")
        for line in glued[:3]:
            print(f"  GLUED: {line.strip()[:160]}")
        bad += len(glued)
    if bad:
        print(f"FAIL: {bad} glued command lines")
        return 1
    print("OK: 0 glued command lines")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or CONFIGS))
