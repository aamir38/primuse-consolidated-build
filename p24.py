# -*- coding: utf-8 -*-
"""P24: missed keychain driver, routed-probe injection, fixture races.

CircleCI #34 (P23): all 6 shards failed, no -34018 except
AliyunTokenLoginTests (in CloudRequestTestFixtures.swift, not a
*Tests.swift file) and WaveF4CloudSyncP2Tests (writes credentials
indirectly through cloud sync, Buffy N11 Group A). Install/remove
the same in-memory CredentialKeychain driver in setUp/tearDown as
the P23 classes; assertions unchanged. Whole-tree scan: every other
direct CredentialKeychain test file already installs the driver.

RoutedServerPlaylistForwardingTests drives a dual-address source
(.invalid endpoints) through SourceManager, whose router used the
real TCP endpoint probe, so the stub connector was never reached
deterministically. SourceManager init gains an endpointProbe
parameter defaulting to the existing real probe
(SourceConnectionPreflight.check, production default unchanged),
threaded to SourceConnectionRouter; only that test passes a
no-op probe. Other dual-address tests only assert wrapper type
and never connect, so they need no probe.

DLNAOpenHomeAndPrebufferTests media fixture answered after a
single NWConnection.receive, so a request header split across
TCP segments (e.g. Range in the second segment) got a 200
instead of 206. Accumulate until CRLFCRLF before responding,
mirroring PodcastVideoHTTPFixture / CloudHTTPFixture; test-only.
Whole-tree: every other test HTTP fixture already accumulates.

SlowServerClock.sleep computed its deadline at registration, so
an advance() landing between sleep entry and registration
shifted the deadline and the wakeup was lost (hang). Capture
the deadline at entry and resume immediately if it is already
due at registration; test harness only.

DeveloperTipStoreTests session() polls up to 2s for the local
StoreKit product to take over from the host app; 9/10 cases
failed in #34. Poll up to 10s with the same acceptance
criterion (local-only description prefix); still fail-closed,
no assertion change.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/CloudRequestTestFixtures.swift': ('0d4c7b23846f97aae9872de3807c39602899b4251b37baeebb76eb953768bade', [('final class AliyunTokenLoginTests: XCTestCase {\n', 'final class AliyunTokenLoginTests: XCTestCase {\n    override func setUp() async throws { try await super.setUp(); CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver()) }\n    override func tearDown() async throws { CredentialKeychain.removeTestDriver(); try await super.tearDown() }\n')]), 'Primuse/Services/Sources/SourceManager.swift': ('0d7352b2ddb3f4eff36947bd237fae80177650cef7e278637888262b16938793', [('    @ObservationIgnored private let connectorFactory: ((MusicSource) -> any MusicSourceConnector)?\n', '    @ObservationIgnored private let connectorFactory: ((MusicSource) -> any MusicSourceConnector)?\n    @ObservationIgnored private let endpointProbe: SourceNetworkFailurePolicy.EndpointProbe\n'), ('        connectorFactory: ((MusicSource) -> any MusicSourceConnector)? = nil\n    ) {\n', '        connectorFactory: ((MusicSource) -> any MusicSourceConnector)? = nil,\n        endpointProbe: @escaping SourceNetworkFailurePolicy.EndpointProbe = SourceConnectionPreflight.check\n    ) {\n'), ('        self.connectorFactory = connectorFactory\n', '        self.connectorFactory = connectorFactory\n        self.endpointProbe = endpointProbe\n'), ('            candidates: routedCandidates\n        ) { [weak self] kind in\n', '            candidates: routedCandidates,\n            endpointProbe: endpointProbe\n        ) { [weak self] kind in\n')]), 'PrimuseTests/ServerListeningStatsConnectorTests.swift': ('4ce0c9bc1416aa7d4c3e3e7718d2e1085f3f272ddb4048e735494b4cbdcabc3d', [('            let manager = SourceManager(sourcesProvider: { [fixture] }, connectorFactory: { _ in stub })\n', '            let manager = SourceManager(sourcesProvider: { [fixture] }, connectorFactory: { _ in stub }, endpointProbe: { _ in })\n')]), 'PrimuseTests/DLNAOpenHomeAndPrebufferTests.swift': ('10d0ec5da2eb73c8cda8a36eb98ba3a5ae41c2fe7eed9036e46f9937117a6f0e', [('            connection.start(queue: .global())\n            connection.receive(minimumIncompleteLength: 1, maximumLength: 16_384) { data, _, _, _ in\n                let reqText = data.flatMap { String(data: $0, encoding: .utf8) } ?? ""\n                let isRange = reqText.localizedCaseInsensitiveContains("Range: bytes=0-")\n                let slice: Data\n                let header: String\n                if isRange {\n                    let end = min(wavBytes.count, 65_536) - 1\n                    slice = wavBytes.prefix(end + 1)\n                    header = "HTTP/1.1 206 Partial Content\\r\\nContent-Type: audio/wav\\r\\nAccept-Ranges: bytes\\r\\nContent-Range: bytes 0-\\(end)/\\(wavBytes.count)\\r\\nContent-Length: \\(slice.count)\\r\\nConnection: close\\r\\n\\r\\n"\n                } else {\n                    slice = wavBytes\n                    header = "HTTP/1.1 200 OK\\r\\nContent-Type: audio/wav\\r\\nContent-Length: \\(slice.count)\\r\\nConnection: close\\r\\n\\r\\n"\n                }\n                connection.send(content: Data(header.utf8) + slice, completion: .contentProcessed { _ in\n                    connection.cancel()\n                })\n            }\n', '            connection.start(queue: .global())\n            func receive(_ accumulated: Data) {\n                connection.receive(minimumIncompleteLength: 1, maximumLength: 16_384) { data, _, complete, error in\n                    var bytes = accumulated\n                    bytes.append(data ?? Data())\n                    guard bytes.range(of: Data("\\r\\n\\r\\n".utf8)) != nil else {\n                        if !complete, error == nil { receive(bytes) } else { connection.cancel() }\n                        return\n                    }\n                    let reqText = String(data: bytes, encoding: .utf8) ?? ""\n                    let isRange = reqText.localizedCaseInsensitiveContains("Range: bytes=0-")\n                    let slice: Data\n                    let header: String\n                    if isRange {\n                        let end = min(wavBytes.count, 65_536) - 1\n                        slice = wavBytes.prefix(end + 1)\n                        header = "HTTP/1.1 206 Partial Content\\r\\nContent-Type: audio/wav\\r\\nAccept-Ranges: bytes\\r\\nContent-Range: bytes 0-\\(end)/\\(wavBytes.count)\\r\\nContent-Length: \\(slice.count)\\r\\nConnection: close\\r\\n\\r\\n"\n                    } else {\n                        slice = wavBytes\n                        header = "HTTP/1.1 200 OK\\r\\nContent-Type: audio/wav\\r\\nContent-Length: \\(slice.count)\\r\\nConnection: close\\r\\n\\r\\n"\n                    }\n                    connection.send(content: Data(header.utf8) + slice, completion: .contentProcessed { _ in\n                        connection.cancel()\n                    })\n                }\n            }\n            receive(Data())\n')]), 'PrimuseTests/Support/SongRadioTestCase.swift': ('f6bfcd5afe9c37703b432f0f84e1ee9e50c6c2baaeabd53c731776e16460719a', [('    func sleep(_ interval: TimeInterval) async throws {\n        guard interval > 0 else { return }\n        let id = UUID()\n', '    func sleep(_ interval: TimeInterval) async throws {\n        guard interval > 0 else { return }\n        let deadline = lock.withLock { instant + interval }\n        let id = UUID()\n'), ('                    if Task.isCancelled {\n                        continuation.resume(throwing: CancellationError())\n                    } else {\n                        sleepers[id] = Sleeper(deadline: instant + interval, continuation: continuation)\n                    }\n', '                    if Task.isCancelled {\n                        continuation.resume(throwing: CancellationError())\n                    } else if deadline <= instant {\n                        continuation.resume()\n                    } else {\n                        sleepers[id] = Sleeper(deadline: deadline, continuation: continuation)\n                    }\n')]), 'PrimuseTests/DeveloperTipStoreTests.swift': ('8e683acb3aa8f60a6bcf35dca821122a47742e7d93ce09419bafeee6089d8285', [('        for _ in 0..<20 {\n', '        for _ in 0..<100 {\n')]), 'PrimuseTests/WaveF4CloudSyncP2Tests.swift': ('2a0194535b7a132bbc6509d6940033f8fd1e2211b6d8b95587138ce1796aa189', [('    override func setUp() async throws {\n        try await super.setUp()\n', '    override func setUp() async throws {\n        try await super.setUp()\n        CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver())\n'), ('        try await super.tearDown()\n', '        CredentialKeychain.removeTestDriver()\n        try await super.tearDown()\n')])}

extra = 'P24_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
    # Size ratchet: growth trades blank lines elsewhere in the same
    # file (unique context, outside edited spans), as p17/p20/p23 do.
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP24_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p24_driver_probe_fixture_clock_tip(self):
        patcher.patch(self.root)
        for rel in patcher.P24_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        fixtures = (self.root / 'PrimuseTests/CloudRequestTestFixtures.swift').read_text(encoding="utf-8")
        self.assertIn('final class AliyunTokenLoginTests: XCTestCase {\n    override func setUp()', fixtures)
        self.assertIn('CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver())', fixtures)
        self.assertIn('CredentialKeychain.removeTestDriver()', fixtures)
        manager = (self.root / 'Primuse/Services/Sources/SourceManager.swift').read_text(encoding="utf-8")
        self.assertIn('endpointProbe: @escaping SourceNetworkFailurePolicy.EndpointProbe = SourceConnectionPreflight.check', manager)
        self.assertIn('candidates: routedCandidates,\n            endpointProbe: endpointProbe', manager)
        routed = (self.root / 'PrimuseTests/ServerListeningStatsConnectorTests.swift').read_text(encoding="utf-8")
        self.assertIn('connectorFactory: { _ in stub }, endpointProbe: { _ in })', routed)
        dlna = (self.root / 'PrimuseTests/DLNAOpenHomeAndPrebufferTests.swift').read_text(encoding="utf-8")
        self.assertIn('guard bytes.range(of: Data("\\r\\n\\r\\n".utf8)) != nil else {', dlna)
        self.assertIn('if !complete, error == nil { receive(bytes) }', dlna)
        clock = (self.root / 'PrimuseTests/Support/SongRadioTestCase.swift').read_text(encoding="utf-8")
        self.assertIn('let deadline = lock.withLock { instant + interval }', clock)
        self.assertIn('} else if deadline <= instant {', clock)
        tip = (self.root / 'PrimuseTests/DeveloperTipStoreTests.swift').read_text(encoding="utf-8")
        self.assertIn('for _ in 0..<100 {', tip)
        self.assertIn('product?.description.hasPrefix("Xcode ") == true', tip)
        wave = (self.root / 'PrimuseTests/WaveF4CloudSyncP2Tests.swift').read_text(encoding="utf-8")
        self.assertIn('CredentialKeychain.installTestDriver(InMemoryCredentialKeychainStore().driver())', wave)
        self.assertIn('CredentialKeychain.removeTestDriver()', wave)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
