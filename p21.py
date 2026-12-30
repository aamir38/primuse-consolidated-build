# -*- coding: utf-8 -*-
"""P21: GitHub Swift test-target isolation + type-check fixes (run 23).

- SimilarArtistsServiceTests:351,390,395,447,454 isolation errors:
  the only Task { } sites in the file reference Self.online inside
  the closure. XCTestCase static stored properties are MainActor-
  isolated on GitHub's Swift; the Task closure is nonisolated.
  SimilarArtistsNetworkConditions is Sendable, so mark the static
  nonisolated. Same pattern audited tree-wide: ScrobbleRequestTests
  Self.entry (Sendable ScrobbleEntry) inside Task { } at line 247
  gets the same nonisolated mark before it fails the same way.
  (TagRereadBatchTests Self.sourceID is inside a waitUntil closure
  in a @MainActor test, not a Task -- left untouched.)
- LibraryDisplayConfigurationTests:492 type-check timeout:
  (0..<3).map { Entry(songID: ternary, songTitle: ternary, ...,
  playedAt: start.addingTimeInterval(Double(offset + 1) * 3_600)) }
  rewritten as explicit loop with typed String/Date locals, values
  and assertions verbatim (p19/p20 shape).
No assertion, fixture value, or coverage changed.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {
    'PrimuseTests/SimilarArtistsServiceTests.swift': (
        'b050a9d5fdde5b15e093ffeec9769a6a4d912dc0e5e45bf3ba6e0172c1fcae15',
        [('    private static let online = SimilarArtistsNetworkConditions(\n',
          '    private nonisolated static let online = SimilarArtistsNetworkConditions(\n')]),
    'PrimuseTests/ScrobbleRequestTests.swift': (
        '6b7716ac0a33d414ae04d20247923791e5a2b40e7bb22bbde5c2b19cbc18a594',
        [('    static let entry = ScrobbleEntry(songID: "fixture", title: "Title + &", artist: "Artist", startedAt: 1_700_000_000)\n',
          '    nonisolated static let entry = ScrobbleEntry(songID: "fixture", title: "Title + &", artist: "Artist", startedAt: 1_700_000_000)\n')]),
    'PrimuseTests/LibraryDisplayConfigurationTests.swift': (
        '5a207f4a8afbbe14531b670b292960effe5b2882584a9648622b985bb20fb628',
        [('        let entries: [PlayHistoryStore.Entry] = (0..<3).map { offset in\n'
          '            PlayHistoryStore.Entry(songID: offset < 2 ? "archived" : "available", songTitle: offset < 2 ? "历史歌曲" : "当前歌曲",\n'
          '                                   artistName: "歌手", albumTitle: "专辑", playedAt: start.addingTimeInterval(Double(offset + 1) * 3_600),\n'
          '                                   listenedSec: 120, sourceID: "source")\n'
          '        }\n',
          '        var entries: [PlayHistoryStore.Entry] = []\n'
          '        for offset in 0..<3 {\n'
          '            let songID: String = offset < 2 ? "archived" : "available"\n'
          '            let songTitle: String = offset < 2 ? "历史歌曲" : "当前歌曲"\n'
          '            let playedAt: Date = start.addingTimeInterval(Double(offset + 1) * 3_600)\n'
          '            entries.append(PlayHistoryStore.Entry(songID: songID, songTitle: songTitle,\n'
          '                                                  artistName: "歌手", albumTitle: "专辑", playedAt: playedAt,\n'
          '                                                  listenedSec: 120, sourceID: "source"))\n'
          '        }\n')]),
}

extra = 'P21_PAIRS = {}\n'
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
            if any(w in lines[k+1] for w in ('var ', 'func ', 'struct ', 'class ', 'enum ', 'extension ')):
                continue
            ctx = lines[k-1] + lines[k] + lines[k+1]
            if text.count(ctx) == 1 and text.count(lines[k-1] + lines[k+1]) == 0 \
                    and all(abs(k - c) > 2 for c in chosen):
                chosen.append(k)
                pairs = pairs + [(ctx, lines[k-1] + lines[k+1])]
        if len(chosen) != growth:
            raise ValueError('Cannot preserve line budget: ' + rel)
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP21_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p21_isolation_and_typecheck_fixes(self):
        # GitHub run 23: SimilarArtistsServiceTests Task sites hit
        # MainActor-isolated Self.online; Scrobble Self.entry same
        # shape. Both statics Sendable -> nonisolated.
        # LibraryDisplayConfigurationTests:492 map/ternary timed out
        # type-checking -> explicit loop, values verbatim.
        patcher.patch(self.root)
        similar = (self.root / 'PrimuseTests/SimilarArtistsServiceTests.swift').read_text(encoding="utf-8")
        self.assertIn('private nonisolated static let online', similar)
        self.assertEqual(similar.count('conditions: Self.online'), 25)
        scrobble = (self.root / 'PrimuseTests/ScrobbleRequestTests.swift').read_text(encoding="utf-8")
        self.assertIn('nonisolated static let entry = ScrobbleEntry', scrobble)
        library = (self.root / 'PrimuseTests/LibraryDisplayConfigurationTests.swift').read_text(encoding="utf-8")
        self.assertIn('var entries: [PlayHistoryStore.Entry] = []', library)
        self.assertIn('let songID: String = offset < 2 ? "archived" : "available"', library)
        self.assertIn('let playedAt: Date = start.addingTimeInterval(Double(offset + 1) * 3_600)', library)
        self.assertIn('XCTAssertEqual(home.map(\\.playCount), [2, 1])', library)
        for rel in patcher.P21_PAIRS:
            self.assertIn(rel, patcher.HASHES)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
