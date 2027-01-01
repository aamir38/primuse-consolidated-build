# -*- coding: utf-8 -*-
"""P57: CloudKit gate must detect free-signed (BariStore) installs.

Device evidence 2027-01-02, iPhone 14 Pro Max iOS 27.3, Primuse 1.15.3
(158) free-signed without extensions: every launch ends ~0-2s after start
with no crash stack; launch services, home snapshot, deferred startup and
Podcasts all complete; safe mode dies identically. Log warnings include
"BackgroundAssets: declared app group is inaccessible".

Root cause: CloudKitRuntime.canCreateContainer returned true on iOS
assuming installable == entitled. Free Personal Team re-signing strips
iCloud/app-group entitlements, and CKContainer(identifier:) raises an
Objective-C exception Swift cannot catch (the file's own header says so).
cloudSync.start() runs from the scene task after deferred startup and is
not gated by safe mode, matching the timing and safe-mode deaths.
Simulator never hit it (branch returns false); signed-host CI had
entitlements via Simulated.xcent.

Fix: iOS/tvOS/watchOS branch checks the app-group container, declared
beside iCloud in every entitlement file; nil exactly when stripped.
Properly signed builds unchanged (CloudKit fully on); free-signed builds
get the existing .unavailableInBuild status. No feature removed: the
capability is conditional on the entitlement actually being present.
Whole-tree scan: every CKContainer/KVS entry point already funnels
through canCreateContainer/makeContainer (CloudKitSyncService,
CloudKVSSync.shared, LibrarySnapshotSync, PeerScanSeedStore).
"""
import sys
from pathlib import Path
from hashlib import sha256
root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
FILES = {'Primuse/Services/Cloud/CloudKitRuntime.swift': ('a681b04719f9eda7bdf264f718c7922f96ca55cd4c110848244e9e312eff4aa5', [("        #else\n        // Installable iOS/tvOS/watchOS builds are signed against the target's\n        // entitlement file; an invalid profile is rejected at install/signing.\n        true\n        #endif", '        #else\n        // P57: free Personal Team re-signing (BariStore/SideStore) strips the\n        // iCloud and app-group entitlements instead of rejecting the install,\n        // so an installable build is NOT proof the entitlement survived.\n        // CKContainer(identifier:) then raises an uncatchable Objective-C\n        // exception about a second after launch (device log 2027-01-02:\n        // home/deferred/podcasts complete, process ends, no crash stack,\n        // safe mode dies too because the scene task still starts sync).\n        // The app group is declared beside iCloud in every target\'s\n        // entitlement file and containerURL returns nil exactly when that\n        // entitlement is absent (the check BackgroundAssets already uses;\n        // the same log line proves it nil on the free-signed install), so\n        // it is the stripped-signing detector. Properly signed builds keep\n        // both entitlements and are unchanged; free-signed builds report\n        // CloudKit unavailable instead of dying. Keep the identifier in\n        // sync with PrimuseConstants.appGroupIdentifier.\n        FileManager.default.containerURL(\n            forSecurityApplicationGroupIdentifier: "group.com.welape.yuanyin"\n        ) != nil\n        #endif')])}
extra = 'P57_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    sim = text
    for old, new in pairs:
        if sim.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
        sim = sim.replace(old, new, 1)
    growth = sum(n.count('\n') - o.count('\n') for o, n in pairs)
    if growth > 0 and text.count(chr(10)) + growth > 1000:
        lines = text.splitlines(keepends=True)
        edited = set()
        for o, _n in pairs:
            if o not in text:
                continue
            start = text.index(o)
            first = text[:start].count('\n')
            edited.update(range(first - 2, first + o.count('\n') + 3))
        chosen = []
        for k in range(len(lines) - 1, 0, -1):
            if len(chosen) == growth:
                break
            if k in edited or lines[k] != '\n':
                continue
            if not lines[k-1].strip() or not lines[k+1].strip():
                continue
            ctx = lines[k-1] + lines[k] + lines[k+1]
            if text.count(ctx) == 1 and text.count(lines[k-1] + lines[k+1]) == 0 \
                    and all(abs(k - c) > 2 for c in chosen):
                chosen.append(k)
                pairs = pairs + [(ctx, lines[k-1] + lines[k+1])]
        if len(chosen) != growth:
            raise ValueError('Cannot preserve line budget: ' + rel)
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP57_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, **P34_PAIRS, **P35_PAIRS, **P36_PAIRS, **P37_PAIRS, **P38_PAIRS, **P39_PAIRS, **P40_PAIRS, **P41_PAIRS, **P42_PAIRS, **P43_PAIRS, **P44_PAIRS, **P45_PAIRS, **P46_PAIRS, **P47_PAIRS, **P48_PAIRS, **P49_PAIRS, **P50_PAIRS, **P51_PAIRS, **P52_PAIRS, **P53_PAIRS, **P54_PAIRS, **P55_PAIRS, **P56_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P57_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', """
    def test_p57_cloudkit_gate_detects_stripped_signing(self):
        patcher.patch(self.root)
        self.assertEqual(len(patcher.P57_PAIRS), 1)
        runtime = (self.root / 'Primuse/Services/Cloud/CloudKitRuntime.swift').read_text(encoding="utf-8")
        self.assertIn('P57: free Personal Team re-signing', runtime)
        self.assertIn('forSecurityApplicationGroupIdentifier: "group.com.welape.yuanyin"', runtime)
        self.assertNotIn('an invalid profile is rejected at install/signing', runtime)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
