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
# N53 (Buffy): strict YAML duplicate-key check. CircleCI rejected the
# P39 probe config at load (missing '- run:' folded Apply P41 into the
# P40 step, duplicate name/command keys) and no job ran. A lenient
# parser accepts that silently, so walk the psych AST and fail on any
# duplicate mapping key in the CI configs before compiling.
ruby -ryaml -e '
def walk(node, file)
  case node
  when Psych::Nodes::Mapping
    seen = {}
    node.children.each_slice(2) do |k, v|
      if k.is_a?(Psych::Nodes::Scalar)
        if seen.key?(k.value)
          warn "STRICT YAML FAIL #{file}: duplicate key #{k.value.inspect} at line #{k.start_line + 1}"
          exit 1
        end
        seen[k.value] = true
      end
      walk(v, file)
    end
  when Psych::Nodes::Sequence, Psych::Nodes::Document, Psych::Nodes::Stream
    node.children.each { |c| walk(c, file) }
  end
end
%w[.circleci/config.yml bitrise.yml codemagic.yaml].each do |f|
  next unless File.exist?(f)
  walk(Psych.parse_file(f), f)
  puts "strict yaml OK: #{f}"
end
'
cd ci
python3 prototype/PrimuseP4/tests/test_patch.py upstream
python3 prototype/PrimuseP4/install.py upstream
python3 prototype/PrimuseP4/preflight.py upstream --package prototype/PrimuseP4
echo "preflight OK"
