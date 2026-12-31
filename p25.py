# -*- coding: utf-8 -*-
"""P25: routed-probe injection (whole-tree audit) + AlbumMetadata poll.

CircleCI #35 (P24) test-3: MediaServerSTRMRedirectTests routed karaoke
timed out (NSURLError -1001): verifyKaraokeWithDownloadsDisabled builds
a dual-address source (fake local+public hosts) through SourceManager
without the endpointProbe injection P24 added, so the router ran the
real TCP probe against unresolvable hosts. Pass endpointProbe: { _ in }
(same one-line pattern as P24; production default unchanged).

Whole-tree dual-address audit (every localEndpoint: site): inject only
where a connect actually happens through the manager's routed wrapper.
SubsonicRatingTests ServerPlaylistDescription removal/append (:988)
and reorder-commit (:1206) managers drive .invalid dual-address
sources through ServerPlaylistRemoval/Append/Reorder services, so they
get the same injection. Audited, NOT injected: SlowServerSongRadio
:438, DiagnosticRegression :28, LibraryInsight :299 (wrapper-type
asserts only, never connect); FolderTopology :21 (scan uses stub
connectorProvider, manager has no factory); LibraryDisplay :1989 (no
manager, signature asserts); NonNASWiFi :179 (real loopback listeners,
probe is the subject); PlaybackSourceAvailability :546/:740 (probe
already injected at call site / router); FnMusic :213 diagnose and
:2178 makeManager (probe already injected); SourceConnectionRouter
Fixture (already injected); ServerListeningStats :1523 (P24);
SubsonicRating :820 live-QA (skipped unless env set, real loopback
endpoints, keep real probe).

AlbumMetadataTests startup OCR (:515) took one snapshot after a fixed
800ms sleep; on a loaded CI simulator render/OCR had not settled.
Poll recognizedText every 150ms up to ~10s until the expected text
(including the home-section extras) appears, then run the original
assertions verbatim. Same fixed-sleep-then-OCR shape converted:
independent destinations (READYCONTENT), source card (694/IDLESOURCE),
restored navigation (RestoredAlbum / preparing-text gone), plus the
two positive tab-appeared flag waits in the loading-library test.
Not converted: attach-only sleeps (no assertion), negative/first-frame
captures (polling would change their meaning), and the 600ms
not-yet-appeared / stack-unchanged negative waits. No assertion
weakened, no XCTSkip, no feature/test cuts. DeveloperTip/
PodcastDownload/QueuePersistence untouched (local tree != CI tree);
WaveF4/MediaRemote entitlement seams deferred to the ad-hoc-signing
probe in staged circleci/build-once.sh (test host only).
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/MediaServerSTRMRedirectTests.swift': ('e2496aa2d544d050d1bbff17d9c285a89e8d7ef7d288993603f7e80a16d0190b', [('        let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector })\n        if routed {\n', '        let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector }, endpointProbe: { _ in })\n        if routed {\n')]), 'PrimuseTests/SubsonicRatingTests.swift': ('eecc0cb12187ae4d4b5523e5b98e9837fcbd104b780bdfff3d8f79060f22fb45', [('            let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector })\n            let songs = ["song.a-1", "song.a-2"].map {\n                Song(id: "local-" + $0, title: $0, duration: 60, fileFormat: .mp3,\n                     filePath: "/songs/" + $0 + ".mp3", sourceID: source.id)\n            }\n            library.addSongs(songs)\n            await library.waitForPendingIndex()\n            let snapshot = try await connector.fetchServerPlaylists()\n            let playlistID = ServerPlaylistIdentity.playlistID(sourceID: source.id, serverPlaylistID: "list.a-42")\n            func sync(_ target: MusicLibrary) {\n', '            let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector }, endpointProbe: { _ in })\n            let songs = ["song.a-1", "song.a-2"].map {\n                Song(id: "local-" + $0, title: $0, duration: 60, fileFormat: .mp3,\n                     filePath: "/songs/" + $0 + ".mp3", sourceID: source.id)\n            }\n            library.addSongs(songs)\n            await library.waitForPendingIndex()\n            let snapshot = try await connector.fetchServerPlaylists()\n            let playlistID = ServerPlaylistIdentity.playlistID(sourceID: source.id, serverPlaylistID: "list.a-42")\n            func sync(_ target: MusicLibrary) {\n'), ('                let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector })\n', '                let manager = SourceManager(sourcesProvider: { [source] }, connectorFactory: { _ in connector }, endpointProbe: { _ in })\n')]), 'PrimuseTests/AlbumMetadataTests.swift': ('94d7a661fc5188ad3046a514bda03352a492760907ad9aa9acce0ea07a036897', [('                try await Task.sleep(for: .milliseconds(800))\n                let text = try recognizedText(window, name: "startup-\\(section?.rawValue ?? "home")-\\(Int(size.width))")\n', '                let expected = section == .songs ? "\\u{6B4C}\\u{66F2}" : section == .albums ? "\\u{4E13}\\u{8F91}" : "\\u{8D44}\\u{6599}\\u{5E93}"\n                let text = try await recognizedText(window, name: "startup-\\(section?.rawValue ?? "home")-\\(Int(size.width))", until: {\n                    $0.contains(expected) && (section != nil || ($0.contains("\\u{51C6}\\u{5907}\\u{8D44}\\u{6599}\\u{5E93}") && $0.contains("\\u{4E13}\\u{8F91}") && $0.contains("\\u{827A}\\u{672F}\\u{5BB6}")))\n                })\n'), ('            try await Task.sleep(for: .milliseconds(200))\n            let text = try recognizedText(window, name: "startup-independent-\\(section.rawValue)")\n', '            let text = try await recognizedText(window, name: "startup-independent-\\(section.rawValue)", until: { $0.contains("READYCONTENT") })\n'), ('        try await Task.sleep(for: .milliseconds(200))\n        let text = try recognizedText(window, name: "source-progress-without-failures")\n', '        let text = try await recognizedText(window, name: "source-progress-without-failures", until: { $0.contains("694") && $0.contains("IDLESOURCE") })\n'), ('            let text = try recognizedText(window, name: "startup-restored-\\(navigationOverride?.rawValue ?? "album")")\n', '            let text = try await recognizedText(window, name: "startup-restored-\\(navigationOverride?.rawValue ?? "album")", until: {\n                navigationOverride != nil ? (!$0.isEmpty && !$0.contains("\\u{51C6}\\u{5907}\\u{8D44}\\u{6599}\\u{5E93}")) : ($0.contains("RestoredAlbum") && !$0.contains("\\u{51C6}\\u{5907}\\u{8D44}\\u{6599}\\u{5E93}"))\n            })\n'), ('        probe.selection = 1\n        try await Task.sleep(for: .milliseconds(250))\n        XCTAssertTrue(probe.settingsAppeared)\n', '        probe.selection = 1\n        for _ in 0..<67 where !probe.settingsAppeared { try await Task.sleep(for: .milliseconds(150)) }\n        XCTAssertTrue(probe.settingsAppeared)\n'), ('        probe.selection = 0\n        try await Task.sleep(for: .milliseconds(250))\n        XCTAssertTrue(probe.libraryAppeared)\n', '        probe.selection = 0\n        for _ in 0..<67 where !probe.libraryAppeared { try await Task.sleep(for: .milliseconds(150)) }\n        XCTAssertTrue(probe.libraryAppeared)\n'), ('    private func recognizedText(_ window: UIWindow, name: String) throws -> String {\n        let image = capture(window)\n        attach(image, name: name)\n        return try recognize(image)\n    }\n', '    private func recognizedText(_ window: UIWindow, name: String) throws -> String {\n        let image = capture(window)\n        attach(image, name: name)\n        return try recognize(image)\n    }\n\n    @MainActor\n    private func recognizedText(_ window: UIWindow, name: String, until expected: (String) -> Bool) async throws -> String {\n        var text = ""\n        for _ in 0..<67 {\n            try await Task.sleep(for: .milliseconds(150))\n            let image = capture(window)\n            text = try recognize(image)\n            if expected(text) { attach(image, name: name); return text }\n        }\n        attach(capture(window), name: name)\n        return text\n    }\n')])}

extra = 'P25_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP25_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p25_probe_injection_and_album_poll(self):
        patcher.patch(self.root)
        for rel in patcher.P25_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        strm = (self.root / 'PrimuseTests/MediaServerSTRMRedirectTests.swift').read_text(encoding="utf-8")
        self.assertIn('connectorFactory: { _ in connector }, endpointProbe: { _ in })\n        if routed {', strm)
        rating = (self.root / 'PrimuseTests/SubsonicRatingTests.swift').read_text(encoding="utf-8")
        self.assertEqual(rating.count('connectorFactory: { _ in connector }, endpointProbe: { _ in })'), 2)
        album = (self.root / 'PrimuseTests/AlbumMetadataTests.swift').read_text(encoding="utf-8")
        self.assertIn('until expected: (String) -> Bool) async throws -> String', album)
        self.assertIn('for _ in 0..<67 {', album)
        self.assertIn('until: { $0.contains("READYCONTENT") }', album)
        self.assertIn('until: { $0.contains("694") && $0.contains("IDLESOURCE") }', album)
        self.assertIn('XCTAssertTrue(text.contains(section == .songs ?', album)
        self.assertIn('XCTAssertTrue(probe.settingsAppeared)', album)
        self.assertIn('XCTAssertTrue(probe.libraryAppeared)', album)
        self.assertNotIn('Task.sleep(for: .milliseconds(800))\n                let text = try recognizedText', album)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
