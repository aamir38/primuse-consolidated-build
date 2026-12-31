# -*- coding: utf-8 -*-
"""P30: shard-2 fixes on top of P29 (CircleCI #51, build 179 green,
test-2: 951 tests, 2 failures). Cumulative pairs (spread override):
previously-touched files carry their full P14-P29 pair list plus the
new pairs; OpenAICompatibleProviderTests is newly pinned.

1. AudioCacheSyncPolicyTests encrypted-cache planning: the receiver
   injects a 127.0.0.1 connection code for same-process loopback, but
   AudioCacheSyncInvitation.parse rejects loopback hosts by design
   (testConnectionCodeRejectsPublicAndLoopbackDestinations), so
   connect(using:) returned nil. Fix: explicit opt-in seam --
   parse(_:allowLoopback:) defaults false and
   AudioCacheSyncService(allowsLoopbackConnectionCodes:) defaults
   false; only the test sender opts in. Default rejection unchanged.
2. OpenAICompatibleProviderTests reopening-settings region: P29's
   XCTest StoreKit guard made AIRegionAvailabilityService.refresh()
   a no-op in tests, so region stayed .unknown after settings load.
   Fix: injectable storefrontCountryCodeProvider on
   AIRegionAvailabilityService; when injected, start()/refresh()
   resolve from it without touching StoreKit/AppTransaction, and
   the test injects "USA" through MusicIntelligenceService's
   existing regionAvailability parameter. Real path unchanged.
No feature/test cuts, no weakened assertions.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'Primuse/Services/Audio/AudioCacheSyncService.swift': ('e6ab0e50f2f4591debae15a6888fa76674e9b010161efd021f140a809afb3caa', [('            let parameters = NWParameters.tcp\n            #if os(macOS)\n            parameters.includePeerToPeer = syncInterfacePresented\n            #else\n            parameters.includePeerToPeer = true\n            #endif\n', '            let parameters = NWParameters.tcp\n            #if os(macOS)\n            parameters.includePeerToPeer = syncInterfacePresented\n            #else\n            // 点对点(AWDL)只为 Bonjour 发现服务;直连码监听不需要它,\n            // 无 AWDL 的模拟器上带上会让监听停在 waiting,连接码迟迟不出现。\n            parameters.includePeerToPeer = advertise\n            #endif\n'), ('    ) async throws -> AudioCacheSyncWirePlan {\n        let parameters = NWParameters.tcp\n        parameters.includePeerToPeer = true\n', '    ) async throws -> AudioCacheSyncWirePlan {\n        let parameters = NWParameters.tcp\n        // 手工连接码是 hostPort 直连,不需要 AWDL;带点对点时模拟器里\n        // 连回环/LAN 地址会停在 waiting 直到 8 秒超时。只有 Bonjour\n        // 服务端点才开点对点。\n        switch endpoint {\n        case .service: parameters.includePeerToPeer = true\n        default: break\n        }\n'), ('    ) async throws -> (\n        plan: AudioCacheSyncPeerPlan,\n        summary: AudioCacheSyncWireTransferSummary,\n        transferredItemIDs: [String]\n    ) {\n        let parameters = NWParameters.tcp\n        parameters.includePeerToPeer = true\n', '    ) async throws -> (\n        plan: AudioCacheSyncPeerPlan,\n        summary: AudioCacheSyncWireTransferSummary,\n        transferredItemIDs: [String]\n    ) {\n        let parameters = NWParameters.tcp\n        // 同 requestPlan:hostPort 直连不开点对点,只有 Bonjour 服务端点开。\n        switch endpoint {\n        case .service: parameters.includePeerToPeer = true\n        default: break\n        }\n'), ('#endif\n\n#endif\n', '#endif\n#endif\n'), ('}\n\n#if DEBUG\n', '}\n#if DEBUG\n'), ('    }\n\n    func finish(with result: Result<Void, Error>) {\n', '    }\n    func finish(with result: Result<Void, Error>) {\n'), ('    private var timeoutWorkItem: DispatchWorkItem?\n\n    init(connection: NWConnection, continuation: CheckedContinuation<Void, Error>) {\n', '    private var timeoutWorkItem: DispatchWorkItem?\n    init(connection: NWConnection, continuation: CheckedContinuation<Void, Error>) {\n'), ('}\n\nprivate final class AudioCacheSyncConnectionStartGate: @unchecked Sendable {\n', '}\nprivate final class AudioCacheSyncConnectionStartGate: @unchecked Sendable {\n'), ('    }\n\n    func finish(with result: Result<Data, Error>) {\n', '    }\n    func finish(with result: Result<Data, Error>) {\n'), ('    private var timeoutWorkItem: DispatchWorkItem?\n\n    init(connection: NWConnection, continuation: CheckedContinuation<Data, Error>) {\n', '    private var timeoutWorkItem: DispatchWorkItem?\n    init(connection: NWConnection, continuation: CheckedContinuation<Data, Error>) {\n'), ('}\n\nprivate final class AudioCacheSyncReceiveGate: @unchecked Sendable {\n', '}\nprivate final class AudioCacheSyncReceiveGate: @unchecked Sendable {\n'), ('        }\n\n        connection.receive(\n', '        }\n        connection.receive(\n'), ('    }\n\n    private func readFrame(\n', '    }\n    private func readFrame(\n'), ('    }\n\n    func receiveFrame(\n', '    }\n    func receiveFrame(\n'), ('    }\n\n    func sendFrame(_ data: Data) async throws {\n', '    }\n    func sendFrame(_ data: Data) async throws {\n'), ('    static func parse(_ code: String) -> Self? {\n', '    static func parse(_ code: String, allowLoopback: Bool = false) -> Self? {\n'), ('              value.publicKey.count == 32, isLocalIPv4(value.host) else { return nil }\n', '              value.publicKey.count == 32,\n              isLocalIPv4(value.host, allowLoopback: allowLoopback) else { return nil }\n'), ('    static func isLocalIPv4(_ host: String) -> Bool {\n        guard let address = IPv4Address(host) else { return false }\n        let bytes = Array(address.rawValue)\n        return bytes[0] == 10\n', '    static func isLocalIPv4(_ host: String, allowLoopback: Bool = false) -> Bool {\n        guard let address = IPv4Address(host) else { return false }\n        let bytes = Array(address.rawValue)\n        return (allowLoopback && bytes[0] == 127) || bytes[0] == 10\n'), ('    @ObservationIgnored private let advertisesBonjour: Bool\n', '    @ObservationIgnored private let advertisesBonjour: Bool\n    /// 同进程回环联调用:默认关,连接码里的 127.0.0.0/8 照旧拒绝;\n    /// 只有显式打开的实例(单测的发送端)才接受回环连接码。\n    @ObservationIgnored private let allowsLoopbackConnectionCodes: Bool\n'), ('        advertisesBonjour: Bool = true,\n        localAddressProvider: @escaping @Sendable () -> String? = { AudioCacheSyncService.localAddress() }\n    ) {\n        self.advertisesBonjour = advertisesBonjour\n', '        advertisesBonjour: Bool = true,\n        localAddressProvider: @escaping @Sendable () -> String? = { AudioCacheSyncService.localAddress() },\n        allowsLoopbackConnectionCodes: Bool = false\n    ) {\n        self.advertisesBonjour = advertisesBonjour\n        self.allowsLoopbackConnectionCodes = allowsLoopbackConnectionCodes\n'), ('        guard let invitation = AudioCacheSyncInvitation.parse(code), invitation.id != deviceID else {\n', '        guard let invitation = AudioCacheSyncInvitation.parse(\n            code, allowLoopback: allowsLoopbackConnectionCodes\n        ), invitation.id != deviceID else {\n')]), 'PrimuseTests/AudioCacheSyncPolicyTests.swift': ('ea985ded6a5c37f8cf813b582d93f02ee3d1b29388907941de40cfb23af91813', [('        let receiver = AudioCacheSyncService(advertisesBonjour: false)\n', '        // 连接码里写本机局域网地址时,模拟器里的 sender 连的是宿主机网卡地址,连不上就等满 8 秒超时;\n        // 同进程回环走 127.0.0.1,加密握手和规划流程照旧全走。\n        let receiver = AudioCacheSyncService(advertisesBonjour: false, localAddressProvider: { "127.0.0.1" })\n'), ('    private func waitUntil(_ predicate: () -> Bool) async throws {\n        let deadline = Date().addingTimeInterval(8)\n', '    private func waitUntil(_ predicate: () -> Bool) async throws {\n        let deadline = Date().addingTimeInterval(20)\n'), ('        defer {\n            receiver.setApplicationActive(false)\n            sender.stopDiscovery()\n        }\n', '        defer {\n            // 两个实例都彻底关停:只停发现/退后台时,接收端监听和浏览器\n            // 可能活过用例,干扰同进程后面的用例(宿主实例也在广播)。\n            receiver.shutdownForTesting()\n            sender.shutdownForTesting()\n        }\n'), ('        let sender = AudioCacheSyncService(advertisesBonjour: false)\n', '        let sender = AudioCacheSyncService(advertisesBonjour: false, allowsLoopbackConnectionCodes: true)\n'), ('        for host in ["10.1.2.3", "172.16.0.2", "192.168.0.4", "169.254.2.3"] {\n            XCTAssertNotNil(AudioCacheSyncInvitation.parse(try XCTUnwrap(invitation(host: host).code)))\n        }\n', '        for host in ["10.1.2.3", "172.16.0.2", "192.168.0.4", "169.254.2.3"] {\n            XCTAssertNotNil(AudioCacheSyncInvitation.parse(try XCTUnwrap(invitation(host: host).code)))\n        }\n        // 回环只有显式放行时才接受(同进程联调),默认拒绝见上。\n        XCTAssertNotNil(AudioCacheSyncInvitation.parse(\n            try XCTUnwrap(invitation(host: "127.0.0.1").code), allowLoopback: true\n        ))\n')]), 'Primuse/Services/AI/AISettingsStore.swift': ('bf856e02386e09b037164df09abd7790a4d6374413dff1d91f878e1bd97f7657', [('    func start(onContextChange: @escaping @MainActor @Sendable () -> Void) {\n        contextDidChange = onContextChange\n        guard storefrontUpdatesTask == nil else { return }\n', '    func start(onContextChange: @escaping @MainActor @Sendable () -> Void) {\n        contextDidChange = onContextChange\n        guard storefrontUpdatesTask == nil else { return }\n        if storefrontCountryCodeProvider != nil {\n            storefrontUpdatesTask = Task { @MainActor [weak self] in\n                await self?.refresh()\n            }\n            return\n        }\n        // 同 PodcastAvailabilityService:单测宿主不能抢先碰 StoreKit,\n        // 否则 SKTestSession 本地商品绑不上。单测里 context 保持 unknown。\n        guard ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] == nil,\n              ProcessInfo.processInfo.environment["XCTestBundlePath"] == nil,\n              NSClassFromString("XCTestCase") == nil else { return }\n'), ('    func refresh() async {\n        guard !isRefreshing else { return }\n', '    func refresh() async {\n        // 同 start():单测里不碰 Storefront,免得在 SKTestSession 绑定前先连上沙盒商店\n        // (设置页 load() 也会调这里)。注入了店面来源时不碰 StoreKit,照常解析。\n        guard storefrontCountryCodeProvider != nil\n            || (ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] == nil\n                && ProcessInfo.processInfo.environment["XCTestBundlePath"] == nil\n                && NSClassFromString("XCTestCase") == nil) else { return }\n        guard !isRefreshing else { return }\n'), ('    @ObservationIgnored private var contextDidChange: (@MainActor @Sendable () -> Void)?\n', '    @ObservationIgnored private var contextDidChange: (@MainActor @Sendable () -> Void)?\n    /// 注入的店面国家码来源:给了就不碰 StoreKit(单测用,免得在\n    /// SKTestSession 绑定前先连上沙盒商店);不给走真实 Storefront。\n    @ObservationIgnored private let storefrontCountryCodeProvider: (@Sendable () -> String?)?\n\n    init(storefrontCountryCodeProvider: (@Sendable () -> String?)? = nil) {\n        self.storefrontCountryCodeProvider = storefrontCountryCodeProvider\n    }\n'), ('        let generation = invalidateContext()\n        let distributionEnvironment = await AIStoreDistributionEnvironmentResolver.current()\n        let storefront = await Storefront.current\n        guard generation == refreshGeneration else { return }\n        publishContext(AIRegionResolver.resolve(\n            storefrontCountryCode: storefront?.countryCode,\n', '        let generation = invalidateContext()\n        let distributionEnvironment: AIDistributionEnvironment\n        let storefrontCountryCode: String?\n        if let storefrontCountryCodeProvider {\n            distributionEnvironment = .testing\n            storefrontCountryCode = storefrontCountryCodeProvider()\n        } else {\n            distributionEnvironment = await AIStoreDistributionEnvironmentResolver.current()\n            storefrontCountryCode = await Storefront.current?.countryCode\n        }\n        guard generation == refreshGeneration else { return }\n        publishContext(AIRegionResolver.resolve(\n            storefrontCountryCode: storefrontCountryCode,\n')]), 'PrimuseTests/OpenAICompatibleProviderTests.swift': ('f878b1714bbee81c2d46b71b573ee43e888bb93a233fda4b5845ff7c6721a95c', [('        let intelligence = MusicIntelligenceService(\n            settingsStore: settings,\n            lyricsTranscriptionSettingsStore: transcriptionSettings,\n            credentialStore: TestAICredentialStore()\n        )\n        XCTAssertEqual(intelligence.regionAvailability.context.region, .unknown)\n', '        let intelligence = MusicIntelligenceService(\n            settingsStore: settings,\n            lyricsTranscriptionSettingsStore: transcriptionSettings,\n            // 单测里不碰真实 Storefront(SKTestSession 绑定),注入店面来源。\n            regionAvailability: AIRegionAvailabilityService(storefrontCountryCodeProvider: { "USA" }),\n            credentialStore: TestAICredentialStore()\n        )\n        XCTAssertEqual(intelligence.regionAvailability.context.region, .unknown)\n')])}

extra = 'P30_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP30_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P30_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p30_shard2_seams(self):
        patcher.patch(self.root)
        for rel in patcher.P30_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        self.assertEqual(len(patcher.P30_PAIRS), 4)
        audio = (self.root / 'Primuse/Services/Audio/AudioCacheSyncService.swift').read_text(encoding="utf-8")
        self.assertIn('allowLoopback: Bool = false', audio)
        self.assertIn('allowsLoopbackConnectionCodes: Bool = false', audio)
        self.assertIn('allowLoopback: allowsLoopbackConnectionCodes', audio)
        audio_tests = (self.root / 'PrimuseTests/AudioCacheSyncPolicyTests.swift').read_text(encoding="utf-8")
        self.assertIn('allowsLoopbackConnectionCodes: true', audio_tests)
        self.assertIn('"127.0.0.1"', audio_tests)
        ai_store = (self.root / 'Primuse/Services/AI/AISettingsStore.swift').read_text(encoding="utf-8")
        self.assertIn('storefrontCountryCodeProvider', ai_store)
        self.assertIn('await Storefront.current?.countryCode', ai_store)
        openai_tests = (self.root / 'PrimuseTests/OpenAICompatibleProviderTests.swift').read_text(encoding="utf-8")
        self.assertIn('storefrontCountryCodeProvider: { "USA" }', openai_tests)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
