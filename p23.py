# -*- coding: utf-8 -*-
"""P23: keychain test-driver isolation + ArtistMetadata error surfacing.

CircleCI #32: shards 0/1/2 failed overwhelmingly on keychain
status -34018 (errSecMissingEntitlement): CI builds unsigned
(CODE_SIGNING_ALLOWED=NO), so SecItem access has no entitlement.
CloudTokenStorageTests already installs the in-memory
CredentialKeychain test driver per test; the other keychain-writing
suites did not. Add install/removeTestDriver (DEBUG only, beside
withTestDriver) and install a fresh in-memory driver in setUp for
every keychain-writing test class found tree-wide
(CloudTokenManagerSyncedFallback, CloudRequest, BaiduWriteReplay,
CloudTokenManagerRefreshPropagation, CloudCacheLinkBackfill,
CloudDriveCreationStage, NonNASWiFiAnd115Regression,
ScrobbleCredentialHealth, FnMusicSource). Assertions unchanged;
synchronizable logic is then genuinely exercised, as
supportsSynchronizableKeychainAttributes already requires the
driver in simulator DEBUG.

ArtistMetadataStore: try? swallowed MusicBrainz lookup errors, so
the rate-limited/unreachable failure recording was dead code and a
503/500 was misreported as not-found (tests at ArtistMetadataStore
453/488, user-facing too). Capture the error, keep the
custom/fanart fallback, and rethrow only when no merged profile
resulted, so existing catch handlers set failure + cooldown.
Genuine not-found (nil, no throw) is unchanged.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'Primuse/Services/Metadata/ArtistMetadataStore.swift': ('34f91b3d665c507ba566be8d169ec57e4bab9a0542505dd4470fa1b60d986a54', [('                do {\n                    let mbProfile = try? await client.fetchProfile(\n', '                do {\n                    let mbProfile: ArtistMetadataRecord?\n                    var mbError: Error?\n                    do { mbProfile = try await client.fetchProfile(\n'), ('                        now: nowProvider()\n                    )\n                    try Task.checkCancellation()\n                    let customResult', '                        now: nowProvider()\n                    ) } catch { if error is CancellationError { throw error }; mbProfile = nil; mbError = error }\n                    try Task.checkCancellation()\n                    let customResult'), ('                    guard let profile = mergedProfile else {\n                        if assetResult.portraitSource == nil && !assetResult.hasWordmark {', '                    guard let profile = mergedProfile else {\n                        if let mbError { throw mbError }\n                        if assetResult.portraitSource == nil && !assetResult.hasWordmark {')]), 'Primuse/Utilities/KeychainService.swift': ('73905ffde6175891993adcaa62740a00087d3b64b00ea1ee5a3d966532e66e42', [('    private static var activeTestDriver: TestDriver? {', '    static func installTestDriver(_ driver: TestDriver) { _ = swapTestDriver(driver) }\n    static func removeTestDriver() { _ = swapTestDriver(nil) }\n\n    private static var activeTestDriver: TestDriver? {')]), 'PrimuseTests/CloudTokenManagerSyncedFallbackTests.swift': ('99ae2f39a31ac54dd54671bd3cce030e8b5dda94a7b78df3b0cd01280edb696c', [('final class CloudTokenManagerSyncedFallbackTests: XCTestCase {\n', 'final class CloudTokenManagerSyncedFallbackTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/CloudRequestTests.swift': ('07c212da6d67d79c3db30610f6404712b6652695f562a7c367764ff54e017036', [('final class CloudRequestTests: XCTestCase {\n', 'final class CloudRequestTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/BaiduWriteReplayTests.swift': ('0809f68111a23cbc600b6556e3ed8de897f0f617b3ce682af9e72a72c4a2b75c', [('final class BaiduWriteReplayTests: XCTestCase {\n', 'final class BaiduWriteReplayTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n'), ('final class CloudTokenManagerRefreshPropagationTests: XCTestCase {\n', 'final class CloudTokenManagerRefreshPropagationTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/CloudCacheLinkBackfillTests.swift': ('39dcd7a998439e1b26281371b2acd5e555d01244d68e447fcbe71ee9459cc81d', [('final class CloudCacheLinkBackfillTests: XCTestCase {\n', 'final class CloudCacheLinkBackfillTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/CloudDriveCreationStageTests.swift': ('ca9c4b3afe5085bb015fe654a8f365ddbc2c6a01af1e28328e889c6be3c3b59e', [('final class CloudDriveCreationStageTests: XCTestCase {\n', 'final class CloudDriveCreationStageTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/NonNASWiFiAnd115RegressionTests.swift': ('b099eb04d034e0d884d1f7ff4ea7aa0a727d753e96256b7b708e9779bfa5ac20', [('final class NonNASWiFiAnd115RegressionTests: XCTestCase {\n', 'final class NonNASWiFiAnd115RegressionTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/ScrobbleCredentialHealthTests.swift': ('23b204f30e1574036a04b2c56e5b6bad781723077ae10c4cfcee0938d5a5e303', [('final class ScrobbleCredentialHealthTests: XCTestCase, @unchecked Sendable {\n', 'final class ScrobbleCredentialHealthTests: XCTestCase, @unchecked Sendable {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'PrimuseTests/FnMusicSourceTests.swift': ('6191d2900086e2cd6fd9138d90f1f2f13a14b5a139f47bfa10830ad229fc0a70', [('final class FnMusicSourceTests: XCTestCase {\n', 'final class FnMusicSourceTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')])}

extra = 'P23_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
    # Size ratchet: growth trades blank lines elsewhere in the same
    # file (unique context, outside edited spans), as p17/p20 do.
    growth = sum(n.count('\n') - o.count('\n') for o, n in pairs)
    if growth > 0:
        lines = text.splitlines(keepends=True)
        edited = set()
        for o, _n in pairs:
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP23_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p23_keychain_driver_and_artist_error(self):
        patcher.patch(self.root)
        store = (self.root / 'Primuse/Services/Metadata/ArtistMetadataStore.swift').read_text(encoding="utf-8")
        self.assertIn('if let mbError { throw mbError }', store)
        self.assertNotIn('let mbProfile = try? await client.fetchProfile', store)
        keychain = (self.root / 'Primuse/Utilities/KeychainService.swift').read_text(encoding="utf-8")
        self.assertIn('static func installTestDriver', keychain)
        for rel in patcher.P23_PAIRS:
            self.assertIn(rel, patcher.HASHES)
            if 'Tests.swift' in str(rel):
                text = (self.root / rel).read_text(encoding="utf-8")
                self.assertIn('CredentialKeychain.installTestDriver', text)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
