# -*- coding: utf-8 -*-
"""P22: album-insight test must inject the album lookup (CircleCI #28).

- Pipeline #28 test-2 hung 50+ min in
  AppleMusicLibraryInsightTests.testAlbumAndPlaceholderArtistDoNotStartLookup:
  production appleMusicDraft now routes album subjects to
  appleMusicAlbumLookup, whose default is the real MusicKit catalog
  request. The test injected only appleMusicLookup, so the album case
  started a live catalog request in the CI simulator and never
  returned. Whole-tree audit: this is the only test reaching
  appleMusicDraft/fetchAppleMusic with an album subject, and no test
  reaches the default wikipediaLookup; every other store construction
  either injects the lookup it exercises or only calls Last.fm paths.
- Fix preserves and strengthens coverage: album subjects must use the
  injected album lookup with title+artist and return its draft, must
  not start the artist lookup, and a placeholder artist must start
  neither. No production code, assertion, or feature changed.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {
    'PrimuseTests/LastFmSimilarQuotaTests.swift': (
        '0ec70aa0283ebe6a28f57ed3070b43e2d022d38532f42b69c4c91ddee5f0c498',
        [('    func testAlbumAndPlaceholderArtistDoNotStartLookup() async {\n        let store = LibraryInsightStore(isAppleMusicContent: { _, _ in true }, appleMusicLookup: { _ in\n            XCTFail("Unsupported subjects must not start a catalog request")\n            return nil\n        })\n        let library = MusicLibrary(storageDirectory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString))\n        let album = await store.appleMusicDraft(\n            for: .album(title: "Album", artist: "Artist", year: nil, genres: [], tracks: []), library: library)\n        let unknown = await store.appleMusicDraft(for: .artist(name: " ", genres: [], albums: [], tracks: []), library: library)\n        XCTAssertNil(album)\n        XCTAssertNil(unknown)\n    }\n', '    func testAlbumUsesAlbumLookupAndPlaceholderArtistDoesNotStartLookup() async {\n        let draft = LibraryInsightImportedDraft(summary: "Album introduction.", tags: ["Pop"], sourceLabel: "Apple Music", sourceURL: sourceURL)\n        let store = LibraryInsightStore(isAppleMusicContent: { _, _ in true }, appleMusicLookup: { _ in\n            XCTFail("Album and placeholder subjects must not start an artist catalog request"); return nil\n        }, appleMusicAlbumLookup: { title, artist in\n            XCTAssertEqual([title, artist], ["Album", "Artist"]); return draft })\n        let library = MusicLibrary(storageDirectory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString))\n        let album = await store.appleMusicDraft(for: .album(title: "Album", artist: "Artist", year: nil, genres: [], tracks: []), library: library)\n        let unknown = await store.appleMusicDraft(for: .artist(name: " ", genres: [], albums: [], tracks: []), library: library)\n        XCTAssertEqual(album?.summary, draft.summary); XCTAssertEqual(album?.sourceURL, draft.sourceURL)\n        XCTAssertNil(unknown)\n    }\n')]),
}

extra = 'P22_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP22_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p22_album_lookup_injected(self):
        # CircleCI #28: album case hit the default real MusicKit
        # album lookup and hung the shard; inject it and assert
        # routing, placeholder still starts no lookup.
        patcher.patch(self.root)
        quota = (self.root / 'PrimuseTests/LastFmSimilarQuotaTests.swift').read_text(encoding="utf-8")
        self.assertIn('testAlbumUsesAlbumLookupAndPlaceholderArtistDoesNotStartLookup', quota)
        self.assertIn('appleMusicAlbumLookup: { title, artist in', quota)
        self.assertIn('XCTAssertEqual(album?.summary, draft.summary)', quota)
        self.assertNotIn('testAlbumAndPlaceholderArtistDoNotStartLookup', quota)
        for rel in patcher.P22_PAIRS:
            self.assertIn(rel, patcher.HASHES)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
