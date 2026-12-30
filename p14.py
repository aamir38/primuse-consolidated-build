# -*- coding: utf-8 -*-
"""Apply a reviewed delta to the SHA-verified P13 package, before either CI job."""
from pathlib import Path

root = Path(__file__).resolve().parent / "PrimuseP4"
def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("P13 package mismatch at " + old[:55])
    return text.replace(old, new, 1)

installer = root / "install.py"
tests = root / "tests/test_patch.py"
build = root / "build-ios.sh"
code = replace(installer.read_text(encoding="utf-8"), 'def edits():\n    return {P13_WRITER:', r'''
P14_ALERT = Path("Primuse/Services/Sources/SourceAuthAlert.swift")
HASHES[P14_ALERT] = "a5e1d0bef880e572ba39037ed7e602983f54bc4fc7a2a880547c4c38c25dd128"
# The macro emits a peer property. Isolate mutable alert state and operations,
# leaving the task-local value AND its projection usable by background tasks.
P14_PAIRS = [
    ("@MainActor\nenum SourceAuthAlert {\n    @TaskLocal nonisolated static var suppressesAlerts = false",
     "enum SourceAuthAlert {\n    @TaskLocal static var suppressesAlerts = false"),
    *[("    " + member, "    @MainActor " + member) for member in (
        "private static var lastReport:", "private static let throttle:",
        "static func report(", "static func clear(")]
]

def edits():
    return {P14_ALERT: P14_PAIRS, P13_WRITER:''')

suite = replace(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r'''
    def test_auth_scope_only_isolation_changes(self):
        patcher.patch(self.root)
        result = (self.root / patcher.P14_ALERT).read_text(encoding="utf-8")
        self.assertIn("enum SourceAuthAlert {\n    @TaskLocal static var suppressesAlerts = false", result)
        self.assertEqual(result.count("@MainActor "), 4)
        self.assertEqual(result.replace("@MainActor ", ""),
            self.original[patcher.P14_ALERT].decode("utf-8").replace("@MainActor\n", "").replace("nonisolated ", ""))

    def test_auth_drift_is_atomic(self):
        path = self.root / patcher.P14_ALERT
        path.write_text(path.read_text(encoding="utf-8").replace("= 60", "= 61"), encoding="utf-8")
        self.original[patcher.P14_ALERT] = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "Source drift"):
            patcher.patch(self.root)
        self.assertUnmodified()

    @unittest.skipUnless(sys.platform == "darwin", "Swift 6 on macOS")
    def test_auth_native_task_scope_and_throttle(self):
        import subprocess
        patcher.patch(self.root)
        probe = self.root / "AlertProbe.swift"
        probe.write_text((self.root / patcher.P14_ALERT).read_text(encoding="utf-8") + """
extension Notification.Name {
    static let primuseSourceAuthFailed = Notification.Name("AuthProbe")
}
extension SourceAuthAlert {
    @MainActor static func check() async {
        precondition(!suppressesAlerts && throttle == 60)
        await Task.detached {
            await SourceAuthAlert.$suppressesAlerts.withValue(true) {
                await SourceAuthAlert.report(sourceID: "A", message: "silent")
                let inherited = await Task { SourceAuthAlert.suppressesAlerts }.value
                let independent = await Task.detached { SourceAuthAlert.suppressesAlerts }.value
                precondition(inherited && !independent)
            }
            precondition(!SourceAuthAlert.suppressesAlerts)
        }.value
        precondition(lastReport.isEmpty)
        report(sourceID: "A", message: "first")
        precondition(lastReport["A"] != nil)
        let previous = Date().addingTimeInterval(-5)
        lastReport["A"] = previous
        report(sourceID: "A", message: "duplicate")
        precondition(lastReport["A"] == previous)
        report(sourceID: "B", message: "independent")
        precondition(lastReport.count == 2)
        lastReport["A"] = Date().addingTimeInterval(-65)
        report(sourceID: "A", message: "expired")
        precondition(lastReport["A"]! > previous)
        clear(sourceID: "A")
        precondition(lastReport["A"] == nil && lastReport["B"] != nil)
    }
}
@main struct Probe {
    static func main() async { await SourceAuthAlert.check() }
}
""", encoding="utf-8")
        exe = self.root / "AlertProbe"
        subprocess.run(["xcrun","swiftc","-swift-version","6","-parse-as-library",str(probe),"-o",str(exe)], check=True, timeout=120)
        subprocess.run([str(exe)], check=True, timeout=30)

if __name__ == "__main__":''')

# Collect diagnostics across independent compiler jobs without masking failures.
script = build.read_text(encoding="utf-8")
start = script.index("xcodebuild -project Primuse.xcodeproj")
end = script.index("# A compatibility candidate", start)
device = script.index("xcodebuild -project Primuse.xcodeproj", end)
stage = script.index('app="$root/', device)
sim = script[start:end]
phone = script[device:stage]
runner = r"""
compile_target() {
  local label="$1" status=0
  shift
  if [[ "$xcode_help" == *-continueBuildingAfterErrors* ]]; then
    set -- -continueBuildingAfterErrors "$@"
  fi
  xcodebuild "$@" 2>&1 | tee "$root/$label.log" || status=$?
  if (( status != 0 )); then
    printf 'Failed %s (exit %s)\n' "$label" "$status"
    grep -E '(: error:|^error:|Test Case .* failed|^Failed tests:)' "$root/$label.log" | cut -c1-600 | sort -u | head -100 || true
  fi
  return "$status"
}
xcode_help="$(xcodebuild -help 2>&1 || true)"
simulation=0
hardware=0
"""
sim = sim.replace("xcodebuild -project", "compile_target targeted -project", 1)
sim = replace(sim, "xcodebuild -project", "compile_target full -project")
sim = replace(sim, "NO test\necho", "NO test || simulation=$?\nif (( simulation == 0 )); then\necho")
sim = replace(sim, "NO test\nfi", "NO test || simulation=$?\nfi\nfi")
phone = replace(phone, "xcodebuild -project", "compile_target device -project")
phone = replace(phone, "NO build\n", "NO build || hardware=$?\n")
script = (script[:start] + runner + sim +
          script[end:device].replace('  echo "Device IPA', '  if (( simulation != 0 )); then exit "$simulation"; fi\n  echo "Device IPA') +
          phone + """
if (( simulation != 0 )); then exit "$simulation"; fi
if (( hardware != 0 )); then exit "$hardware"; fi
""" + script[stage:])
# UTF-8 explicit everywhere: CircleCI mac locale is ASCII; generated
# install.py/test_patch.py contain non-ASCII (Chinese) pairs/comments.
for _name in ("code", "suite"):
    _t = locals()[_name].replace(".read_text()", '.read_text(encoding="utf-8")')
    _t = _t.replace(".write_text(text)", '.write_text(text, encoding="utf-8")')
    _t = _t.replace('.write_text("local change")', '.write_text("local change", encoding="utf-8")')
    _t = _t.replace('.write_text("existing override")', '.write_text("existing override", encoding="utf-8")')
    _t = _t.replace(".write_text(program)", '.write_text(program, encoding="utf-8")')
    if not _t.startswith("# -*- coding"):
        _t = "# -*- coding: utf-8 -*-\n" + _t
    locals()[_name] = _t
code, suite = locals()["code"], locals()["suite"]
installer.write_text(code, encoding="utf-8")
tests.write_text(suite, encoding="utf-8")
build.write_text(script, encoding="utf-8")
