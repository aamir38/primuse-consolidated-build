# -*- coding: utf-8 -*-
"""P61: YAML glue guard test hardening (Buffy N91). Test-only patch:
no Swift/product code changes, no assertion weakened.

The P60 glue test (test_p60_yaml_glue_guard_wired) is strengthened
in place, exactly the three N91 weaknesses:

1. Order: each of the five configs is parsed as YAML and every
   parsed script that calls test_patch must install pyyaml on an
   earlier line of that same script. Mere presence of "pip install"
   and "pyyaml" somewhere in the file no longer passes, so moving
   the pip line after the test_patch call now fails.
2. No silent skip: the test skips only when no repo root holding
   check-yaml-glue.py and all five configs is found (bare prototype
   checkout). When the configs are found but PyYAML is missing it
   fails with a clear message, so a CI job without pyyaml cannot
   pass with no guard at all.
3. Per-job coverage: parsed scripts calling test_patch are counted
   per config and in total, and compared with the count that
   install pyyaml before the call. CircleCI runs test_patch inside
   circleci/preflight.sh with the pip install as a separate earlier
   step, so a preflight.sh invocation likewise requires pyyaml in
   that script before the call or in an earlier parsed script of
   the same config (document order). The total (19: 7 Bitrise +
   7 Codemagic + 2 p18 + 2 p4 test_patch scripts + the CircleCI
   preflight step) is pinned so a job cannot quietly drop its
   test_patch run either.

Plus N91 accepted open point 1: new
test_p61_python3_inline_forms_count_pinned pins the parsed-line
counts of the python3 -c form (37) and the heredoc python3 - form
(14), 51 total across the five configs, which stay outside the
glue guard anchor. Counts verified on the parsed configs before
pinning. Same skip/fail rules as the glue test.
"""
import sys
from pathlib import Path
root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1]) if len(sys.argv) > 1 else None
tests = root / 'tests/test_patch.py'
EDITS = [('import hashlib\nimport importlib.util\n', 'import hashlib\nimport importlib.util\nimport re\n'), ("        if guard.yaml is None:\n            self.skipTest('PyYAML not installed; YAML glue guard skipped '\n                          '(CI jobs install pyyaml before test_patch)')\n", "        if guard.yaml is None:\n            # P61 (N91 point 2): configs found means this is a CI-like\n            # layout, so missing PyYAML must fail loudly, never skip:\n            # a job without pyyaml would otherwise pass with no guard.\n            # Skipping is only for the bare-checkout case above, where\n            # no repo root with the five configs exists at all.\n            self.fail('PyYAML not installed but CI configs found at %s; '\n                      'install pyyaml before test_patch so the YAML '\n                      'glue guard runs' % repo)\n"), ("        for config in configs:\n            self.assertEqual(guard.glued_lines(str(repo / config)), [], config)\n            text = (repo / config).read_text(encoding='utf-8')\n            self.assertIn('pip install', text, config)\n            self.assertIn('pyyaml', text, config)\n", "        # P61 (N91 points 1 and 3): order and per-job coverage, not\n        # mere presence somewhere in the file. Every parsed script\n        # that calls test_patch must install pyyaml on an earlier\n        # line of that same script; count both sides per config and\n        # in total, so moving the pip line after the call, or a job\n        # losing its pip line, fails here instead of passing silently.\n        total_calling = 0\n        total_covered = 0\n        for config in configs:\n            self.assertEqual(guard.glued_lines(str(repo / config)), [], config)\n            with open(repo / config, encoding='utf-8') as fh:\n                doc = guard.yaml.safe_load(fh)\n            scripts = list(guard.strings(doc))\n            calling = 0\n            covered = 0\n            pip_seen_earlier = False\n            for script in scripts:\n                lines = script.split('\\n')\n                pip_lines = [i for i, line in enumerate(lines)\n                             if 'pip install' in line and 'pyyaml' in line\n                             and not line.strip().startswith('#')]\n                call_lines = [i for i, line in enumerate(lines)\n                              if re.search(r'python3\\s+\\S*tests/test_patch\\.py', line)\n                              and not line.strip().startswith('#')]\n                if call_lines:\n                    calling += 1\n                    if pip_lines and pip_lines[0] < call_lines[0]:\n                        covered += 1\n                    else:\n                        self.fail('%s: script calls test_patch without '\n                                  'installing pyyaml on an earlier line '\n                                  'of the same script' % config)\n                # CircleCI runs test_patch inside circleci/preflight.sh,\n                # so its pip install is a separate earlier step: a\n                # script invoking preflight.sh needs pyyaml installed\n                # in that script before the call, or in any earlier\n                # parsed script of the same config (document order).\n                preflight_lines = [i for i, line in enumerate(lines)\n                                   if 'preflight.sh' in line\n                                   and not line.strip().startswith('#')]\n                if preflight_lines:\n                    calling += 1\n                    if (pip_lines and pip_lines[0] < preflight_lines[0]) \\\n                            or pip_seen_earlier:\n                        covered += 1\n                    else:\n                        self.fail('%s: script invokes preflight.sh '\n                                  '(which runs test_patch) without '\n                                  'installing pyyaml before it' % config)\n                if pip_lines:\n                    pip_seen_earlier = True\n            self.assertEqual(calling, covered, config)\n            total_calling += calling\n            total_covered += covered\n        self.assertEqual(total_calling, total_covered)\n        # 7 Bitrise + 7 Codemagic + 2 p18 + 2 p4 test_patch scripts\n        # plus the CircleCI preflight.sh step. Pinning the total so a\n        # job cannot quietly drop its test_patch run either; update\n        # knowingly if a workflow is added or removed on purpose.\n        self.assertEqual(total_calling, 19)\n"), ('if __name__ == "__main__":', '\n    def test_p61_python3_inline_forms_count_pinned(self):\n        # P61 (N91 open point 1, accepted): the python3 -c and\n        # heredoc python3 - forms stay outside the glue guard anchor\n        # (they sit inside $() substitutions and heredocs, not patch\n        # commands; widening risks false positives). Pin their\n        # parsed-line counts across the five configs so a future edit\n        # cannot quietly grow them: 37 + 14 = 51 at P61 (verified on\n        # the parsed configs, not the raw files). If this fails,\n        # review the new inline form first, then update the pin\n        # knowingly in the same commit.\n        configs = [\'bitrise.yml\', \'codemagic.yaml\', \'.circleci/config.yml\',\n                   \'primuse-p18-shards.yml.txt\', \'primuse-p4.yml.txt\']\n        here = Path(__file__).resolve()\n        candidates = list(here.parents) + list(Path.cwd().resolve().parents) + [Path.cwd().resolve()]\n        repo = None\n        for cand in candidates:\n            if (cand / \'check-yaml-glue.py\').is_file() and all(\n                    (cand / c).is_file() for c in configs):\n                repo = cand\n                break\n        if repo is None:\n            self.skipTest(\'CI configs not present beside this checkout; \'\n                          \'inline-forms count pin runs in CI where they are\')\n        spec = importlib.util.spec_from_file_location(\n            \'check_yaml_glue\', repo / \'check-yaml-glue.py\')\n        guard = importlib.util.module_from_spec(spec)\n        spec.loader.exec_module(guard)\n        if guard.yaml is None:\n            self.fail(\'PyYAML not installed but CI configs found at %s; \'\n                      \'install pyyaml before test_patch so the YAML \'\n                      \'glue guard runs\' % repo)\n        dash_c = 0\n        heredoc = 0\n        for config in configs:\n            with open(repo / config, encoding=\'utf-8\') as fh:\n                doc = guard.yaml.safe_load(fh)\n            for script in guard.strings(doc):\n                for line in script.split(\'\\n\'):\n                    if re.search(r\'python3\\s+-c(?:\\s|$)\', line):\n                        dash_c += 1\n                    if re.search(r\'python3\\s+-(?:\\s|$)\', line):\n                        heredoc += 1\n        self.assertEqual(dash_c, 37)\n        self.assertEqual(heredoc, 14)\n        self.assertEqual(dash_c + heredoc, 51)\n\nif __name__ == "__main__":')]


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)


suite = tests.read_text(encoding="utf-8")
for old, new in EDITS:
    suite = once(suite, old, new)
tests.write_text(suite, encoding="utf-8")
