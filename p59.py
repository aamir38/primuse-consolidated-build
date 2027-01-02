# -*- coding: utf-8 -*-
"""P59: Siri/Intents gate must detect free-signed (BariStore) installs.

Device evidence 2027-01-02, build #6 (P58) free-signed without
extensions, 1.15.3 (158), iOS 27.3: still dies ~0.5-2s after every
launch, safe mode included, no crash stack. In 6 of 7 dying sessions
"Siri song shortcuts: selected=0 budget=157" is the last log line and
death is <250ms later; the one session that never foregrounded (Siri
refresher parked in background) is the only one that survived.

Root cause: P58 closed the CloudKit trap; the next unguarded
fatal-class API in the launch path is INPreferences. The launch-time
Siri catalog refresh (AppServices.observeSiriRadioCatalog, 0.4s
debounce, not safe-mode gated) calls SiriAuthorizationRuntime.status,
which was guarded only for the simulator. On a free-signed device
com.apple.developer.siri is stripped with iCloud/app-group, and
INPreferences raises an uncatchable Objective-C exception -- the
file's own header documents exactly that.

Fix, whole Intents class in one patch, reusing the P57/P58 app-group
probe as the stripped-signing detector (probe made internal):
status/request return .restricted without touching INPreferences;
INInteraction donation no-ops; INVocabulary stays behind the
authorized check it can now never pass free-signed;
updateAppShortcutParameters stays on (App Shortcuts need no Siri
entitlement) with a diagnostic log bracket for device proof; one
"Siri gate closed" log line per process. Properly signed builds are
unchanged. Whole-tree audit: CloudKit/KVS/BackgroundAssets already
gated; push, WatchConnectivity, Spotlight, MusicKit, App Attest,
StoreKit, multicast, BGTasks, widgets/Live Activities are
error-returning or proven survived in the device log.
"""
import sys
from pathlib import Path
from hashlib import sha256
root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
FILES = {'Primuse/Services/Intents/SiriMediaInteractionDonor.swift': ('a92285ff82b1fee475ae0991d84b770fd927906ed3f83e86f939904af9a011aa', [('/// `INPreferences` raises an Objective-C exception when the process lacks the\n/// Siri entitlement. Simulator QA builds are commonly linker-signed without\n/// entitlements, so every caller must pass through this boundary instead of\n/// querying `INPreferences` directly.\nenum SiriAuthorizationRuntime {\n    static var status: INSiriAuthorizationStatus {\n        #if targetEnvironment(simulator)\n        .restricted\n        #else\n        INPreferences.siriAuthorizationStatus()\n        #endif\n    }\n\n    static func request(_ completion: @escaping (INSiriAuthorizationStatus) -> Void) {\n        #if targetEnvironment(simulator)\n        completion(.restricted)\n        #else\n        INPreferences.requestSiriAuthorization(completion)\n        #endif\n    }\n', '/// `INPreferences` raises an Objective-C exception when the process lacks the\n/// Siri entitlement. Simulator QA builds are commonly linker-signed without\n/// entitlements, so every caller must pass through this boundary instead of\n/// querying `INPreferences` directly.\n///\n/// P59: a free-signed (BariStore/SideStore) device install is in the same\n/// position as the simulator: Personal Team re-signing strips\n/// `com.apple.developer.siri` (with iCloud and the app group) instead of\n/// rejecting the install. The launch-time Siri catalog refresh then died\n/// inside `siriAuthorizationStatus()` about a second after launch, safe\n/// mode included, with no crash stack (device log 2027-01-02, build #6:\n/// "Siri song shortcuts: selected=0" is the last line, death <250ms\n/// later). The app-group probe P57/P58 added for CloudKit is the\n/// stripped-signing detector: the group is declared beside Siri in the\n/// entitlement file and its container is nil exactly when the restricted\n/// entitlements were stripped. Properly signed builds keep both and are\n/// unchanged; free-signed builds report `.restricted`, the same answer\n/// the simulator always gave.\nenum SiriAuthorizationRuntime {\n    private static let entitlementPresent: Bool = {\n        #if targetEnvironment(simulator)\n        false\n        #else\n        CloudKitRuntime.appGroupEntitlementPresent\n        #endif\n    }()\n\n    /// Logged once per process, mirroring the CloudKit gate log, so the\n    /// next free-signed device log proves this gate closed.\n    private static let gateClosedLogged: Bool = {\n        if !entitlementPresent {\n            plog("Siri gate closed, restricted entitlements missing: simulator or free-signed install, Siri unavailable")\n        }\n        return true\n    }()\n\n    /// Entitlement presence, distinct from the user\'s authorization\n    /// status: donation needs no authorization, but it must not touch\n    /// Intents at all when the entitlement itself was stripped.\n    static var hasSiriEntitlement: Bool { entitlementPresent }\n\n    static var status: INSiriAuthorizationStatus {\n        _ = gateClosedLogged\n        guard entitlementPresent else { return .restricted }\n        return INPreferences.siriAuthorizationStatus()\n    }\n\n    static func request(_ completion: @escaping (INSiriAuthorizationStatus) -> Void) {\n        _ = gateClosedLogged\n        guard entitlementPresent else {\n            completion(.restricted)\n            return\n        }\n        INPreferences.requestSiriAuthorization(completion)\n    }\n'), ('    private static func submit(_ intent: INPlayMediaIntent, identifier: String, kind: String, artworkBytes: Int?) {\n        if FileLogger.isDiagnosticModeActive {\n', '    private static func submit(_ intent: INPlayMediaIntent, identifier: String, kind: String, artworkBytes: Int?) {\n        // P59: same stripped-signing gate as SiriAuthorizationRuntime;\n        // without it the first playback donation would be the next\n        // launch-class abort, one song later.\n        guard SiriAuthorizationRuntime.hasSiriEntitlement else {\n            if FileLogger.isDiagnosticModeActive {\n                plog("Siri \\(kind) interaction donation skipped: Siri gate closed")\n            }\n            return\n        }\n        if FileLogger.isDiagnosticModeActive {\n'), ('        PrimuseShortcuts.updateAppShortcutParameters()\n', '        // P59: App Shortcuts need no Siri entitlement and stay on for\n        // free-signed installs; the diagnostic bracket proves on the\n        // next device log that this call survives the gate above it.\n        if FileLogger.isDiagnosticModeActive {\n            plog("Siri catalog: updating App Shortcut parameters")\n        }\n        PrimuseShortcuts.updateAppShortcutParameters()\n        if FileLogger.isDiagnosticModeActive {\n            plog("Siri catalog: App Shortcut parameters updated")\n        }\n')]), 'Primuse/Services/Cloud/CloudKitRuntime.swift': ('a681b04719f9eda7bdf264f718c7922f96ca55cd4c110848244e9e312eff4aa5', [('    private static let appGroupEntitlementPresent: Bool = {\n', '    /// P59: internal, not private — this probe is the shared\n    /// stripped-signing detector. SiriAuthorizationRuntime gates\n    /// INPreferences on it for the same reason canCreateContainer\n    /// gates CKContainer: both entitlements are stripped together\n    /// by free Personal Team re-signing.\n    static let appGroupEntitlementPresent: Bool = {\n')])}

extra = 'P59_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    sim = text
    if rel == 'Primuse/Services/Cloud/CloudKitRuntime.swift':
        # Post-P58 shape for simulation only: P57/P58 created the probe
        # this pair anchors on; their pairs are verified by p57.py,
        # p58.py and test_patch.
        anchor = "    static var canCreateContainer: Bool {"
        if sim.count(anchor) != 1:
            raise ValueError('Missing P58 anchor in ' + rel)
        sim = sim.replace(anchor,
            "    private static let appGroupEntitlementPresent: Bool = {\n"
            "        true\n"
            "    }()\n\n" + anchor, 1)
    for old, new in pairs:
        if sim.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
        sim = sim.replace(old, new, 1)
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP59_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, **P34_PAIRS, **P35_PAIRS, **P36_PAIRS, **P37_PAIRS, **P38_PAIRS, **P39_PAIRS, **P40_PAIRS, **P41_PAIRS, **P42_PAIRS, **P43_PAIRS, **P44_PAIRS, **P45_PAIRS, **P46_PAIRS, **P47_PAIRS, **P48_PAIRS, **P49_PAIRS, **P50_PAIRS, **P51_PAIRS, **P52_PAIRS, **P53_PAIRS, **P54_PAIRS, **P55_PAIRS, **P56_PAIRS, **P57_PAIRS, **P58_PAIRS, ' + "Path('Primuse/Services/Cloud/CloudKitRuntime.swift'): P57_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')] + P58_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')], "
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + "**P59_PAIRS, Path('Primuse/Services/Cloud/CloudKitRuntime.swift'): P57_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')] + P58_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')] + P59_PAIRS[Path('Primuse/Services/Cloud/CloudKitRuntime.swift')], ")
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', """
    def test_p59_siri_gate_detects_stripped_signing(self):
        patcher.patch(self.root)
        self.assertEqual(len(patcher.P59_PAIRS), 2)
        siri = (self.root / 'Primuse/Services/Intents/SiriMediaInteractionDonor.swift').read_text(encoding="utf-8")
        self.assertIn('CloudKitRuntime.appGroupEntitlementPresent', siri)
        self.assertIn('Siri gate closed, restricted entitlements missing', siri)
        self.assertIn('guard SiriAuthorizationRuntime.hasSiriEntitlement else', siri)
        self.assertIn('Siri catalog: App Shortcut parameters updated', siri)
        self.assertNotIn('#if targetEnvironment(simulator)' + chr(10) + '        .restricted', siri)
        runtime = (self.root / 'Primuse/Services/Cloud/CloudKitRuntime.swift').read_text(encoding="utf-8")
        self.assertIn('static let appGroupEntitlementPresent', runtime)
        self.assertNotIn('private static let appGroupEntitlementPresent', runtime)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
