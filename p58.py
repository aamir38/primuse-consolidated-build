# -*- coding: utf-8 -*-
"""P58: Buffy N85 changes on P57 (approved with changes).

1. Drift guard: the app-group literal P57 put in CloudKitRuntime is now
   CloudKitRuntime.appGroupID, and a PrimuseTests assertion pins it equal
   to PrimuseConstants.appGroupIdentifier, so a rename of either value
   fails a test instead of silently closing the gate (or reviving the
   launch abort) on device.
2. Gate logging: the app-group probe runs once per process (static let)
   and logs one os.Logger notice when the gate is closed, so the next
   BariStore device log proves the gate closed on the free-signed
   install; if the app still dies, the log shows the gate was not the
   last failure.

No behaviour change on properly signed builds; CloudKit stays fully on
when the entitlements survive signing. P58 pairs for CloudKitRuntime
apply after the P57 pair (explicit concatenation in edits(), since a
plain **P58_PAIRS spread would override the P57 entry for the same
path); the third pair therefore anchors on P57-created text, and the
simulation below starts that file from its post-P57 shape.
"""
import sys
from pathlib import Path
from hashlib import sha256
root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
FILES = {'Primuse/Services/Cloud/CloudKitRuntime.swift': ('a681b04719f9eda7bdf264f718c7922f96ca55cd4c110848244e9e312eff4aa5', [('import CloudKit\nimport Foundation\n', 'import CloudKit\nimport Foundation\nimport OSLog\n'), ('    static let containerID = "iCloud.com.welape.yuanyin"\n', '    static let containerID = "iCloud.com.welape.yuanyin"\n    /// P58: must stay equal to PrimuseConstants.appGroupIdentifier;\n    /// drift-guarded by a PrimuseTests assertion (N85).\n    static let appGroupID = "group.com.welape.yuanyin"\n\n    private static let log = Logger(subsystem: "com.welape.yuanyin", category: "CloudKit")\n\n    /// P58: probed once per process (static let), so a closed gate is\n    /// logged exactly once. On a free-signed install the device log then\n    /// proves the gate closed instead of the process dying inside\n    /// CKContainer(identifier:) with no stack (N85).\n    private static let appGroupEntitlementPresent: Bool = {\n        let present = FileManager.default.containerURL(\n            forSecurityApplicationGroupIdentifier: CloudKitRuntime.appGroupID\n        ) != nil\n        if !present {\n            CloudKitRuntime.log.notice(\n                "CloudKit gate closed, app group missing: free-signed install, CloudKit unavailable"\n            )\n        }\n        return present\n    }()\n'), ('        FileManager.default.containerURL(\n            forSecurityApplicationGroupIdentifier: "group.com.welape.yuanyin"\n        ) != nil\n', '        appGroupEntitlementPresent\n')]), 'PrimuseTests/CloudTokenStorageTests.swift': ('7b5eea0280716b55f2518b29435ad6f88b54eb589c537ee317300308193e5e67', [('            XCTAssertNil(KeychainService.passwordLookup(for: account).password)\n        }\n    }\n}\n', '            XCTAssertNil(KeychainService.passwordLookup(for: account).password)\n        }\n    }\n\n    func testCloudKitAppGroupLiteralMatchesSharedConstant() {\n        // P58 drift guard (N85): CloudKitRuntime probes this literal to\n        // detect free-signed installs. If it drifts from the shared\n        // constant, the gate closes on properly signed builds (or the\n        // launch abort returns), so the two values must stay equal.\n        XCTAssertEqual(CloudKitRuntime.appGroupID, PrimuseConstants.appGroupIdentifier)\n    }\n}\n')])}
extra = 'P58_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    sim = text
    if rel == 'Primuse/Services/Cloud/CloudKitRuntime.swift':
        # Post-P57 shape for simulation only: P57 replaced the original
        # #else block; its pair is verified by p57.py and test_patch.
        original_else = ("        #else\n"
            "        // Installable iOS/tvOS/watchOS builds are signed against the target's\n"
            "        // entitlement file; an invalid profile is rejected at install/signing.\n"
            "        true\n"
            "        #endif")
        if sim.count(original_else) != 1:
            raise ValueError('Missing P57 anchor in ' + rel)
        sim = sim.replace(original_else,
            "        #else\n"
            "        FileManager.default.containerURL(\n"
            '            forSecurityApplicationGroupIdentifier: "group.com.welape.yuanyin"\n'
            "        ) != nil\n"
            "        #endif", 1)
    for old, new in pairs:
        if sim.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
        sim = sim.replace(old, new, 1)
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP58_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, **P34_PAIRS, **P35_PAIRS, **P36_PAIRS, **P37_PAIRS, **P38_PAIRS, **P39_PAIRS, **P40_PAIRS, **P41_PAIRS, **P42_PAIRS, **P43_PAIRS, **P44_PAIRS, **P45_PAIRS, **P46_PAIRS, **P47_PAIRS, **P48_PAIRS, **P49_PAIRS, **P50_PAIRS, **P51_PAIRS, **P52_PAIRS, **P53_PAIRS, **P54_PAIRS, **P55_PAIRS, **P56_PAIRS, **P57_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + "**P58_PAIRS, Path('Primuse/Services/Cloud/CloudKitRuntime.swift'): P57_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')] + P58_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')], ")
installer.write_text(code, encoding="utf-8")

suite_text = tests.read_text(encoding="utf-8")
# P58 supersedes part of the P57 pair text, so test_install must accept a
# pair whose new text a later pair for the same file intentionally
# replaced (later old contained in earlier new); final-state assertions
# for the superseding text live in test_p58 below. Every non-superseded
# pair is still asserted verbatim.
suite_text = once(suite_text,
    "        for rel, pairs in patcher.edits().items():\n"
    "            for old, new in pairs:\n"
    "                self.assertIn(new, (self.root/rel).read_text(encoding=\"utf-8\"))\n",
    "        for rel, pairs in patcher.edits().items():\n"
    "            final = (self.root/rel).read_text(encoding=\"utf-8\")\n"
    "            for index, (old, new) in enumerate(pairs):\n"
    "                superseded = any(later_old in new for later_old, _ in pairs[index + 1:])\n"
    "                if not superseded:\n"
    "                    self.assertIn(new, final)\n")
# P58 replaces the P57 literal probe with appGroupID; update that one
# assertion to the P58 form (test_p58 asserts the rest).
suite_text = once(suite_text,
    "        self.assertIn('forSecurityApplicationGroupIdentifier: \"group.com.welape.yuanyin\"', runtime)\n",
    "        self.assertIn('static let appGroupID = \"group.com.welape.yuanyin\"', runtime)\n")
suite = once(suite_text, 'if __name__ == "__main__":', """
    def test_p58_cloudkit_gate_drift_guard_and_logging(self):
        patcher.patch(self.root)
        self.assertEqual(len(patcher.P58_PAIRS), 2)
        runtime = (self.root / 'Primuse/Services/Cloud/CloudKitRuntime.swift').read_text(encoding="utf-8")
        self.assertIn('static let appGroupID = "group.com.welape.yuanyin"', runtime)
        self.assertIn('CloudKit gate closed, app group missing', runtime)
        self.assertIn('appGroupEntitlementPresent', runtime)
        self.assertNotIn('forSecurityApplicationGroupIdentifier: "group.com.welape.yuanyin"', runtime)
        drift = (self.root / 'PrimuseTests/CloudTokenStorageTests.swift').read_text(encoding="utf-8")
        self.assertIn('testCloudKitAppGroupLiteralMatchesSharedConstant', drift)
        self.assertIn('XCTAssertEqual(CloudKitRuntime.appGroupID, PrimuseConstants.appGroupIdentifier)', drift)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
