# -*- coding: utf-8 -*-
"""P19: simplify test-target expressions the GitHub Xcode/Swift rejects.

GitHub shard runs (2026-12-30) failed targeted-test compilation where
Codemagic (newer Xcode) passed -- a Swift version difference:
- Scale tests: `Task.detached { () throws -> [String] in
  try Self.measureAll(path: path) }` trips the region-based isolation
  checker. Rewrite with explicit capture list, fully-qualified class
  name (no `Self` metatype capture) and explicit `[String]` result.
  Same pattern found by whole-tree scan in CarPlay/MusicDiscovery/
  PageFunctionGaps/PlayByIDs scale tests (not yet failed) and in
  ReleaseCategoryBackfillProbe.isolatedBackfill (`() throws -> String`):
  all rewritten identically. Other explicit-signature detached closures
  in the tree return non-throwing values / capture no isolated state
  and were not implicated; left untouched.
- MusicDiscoveryEngineEquivalenceTests.makeLibrary: one Song(...)
  initializer with 14 ternary/arithmetic arguments inside a map
  closure exceeded the type-checker. Hoisted to typed locals in a
  for-loop; every value expression is verbatim.
- ListeningFeaturesTests continue-listening test: map-closure item
  construction plus `XCTAssertEqual(x.map(\\.id), try [book(n).id])`
  keypath/try-array inference. Hoisted to typed locals, explicit
  [String] id arrays, `map { $0.id }`. Assertions identical.

No assertion, fixture value, or coverage changed; test logic only
restructured for the older compiler.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/SourcePagesTransferCatalogScaleTests.swift': ('ac89e5249bb132485a0d1b513000a6185e21309b4f86d8a754ebb86cd7a7795f', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path] in\n            try SourcePagesTransferCatalogScaleTests.measureAll(path: path)\n        }.value\n')]), 'PrimuseTests/ReleaseDateCatalogScaleTests.swift': ('73dbf7c548ab7c142791d3ce51268c9bcd9989540335b6450b87e505306262d7', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path] in\n            try ReleaseDateCatalogScaleTests.measureAll(path: path)\n        }.value\n')]), 'PrimuseTests/PageFunctionGapsCatalogScaleTests.swift': ('88338ad15a3fc83a94b07ef7ba766f0dfd28bf4effdea270dee20c1666449b29', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path] in\n            try PageFunctionGapsCatalogScaleTests.measureAll(path: path)\n        }.value\n')]), 'PrimuseTests/PlayByIDsScaleTests.swift': ('be89e34e1ec7fcad95b3c03b7170e72e97efe463330e9c41cb62bfc672dbbad0', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path] in\n            try PlayByIDsScaleTests.measureAll(path: path)\n        }.value\n')]), 'PrimuseTests/CarPlayCatalogScaleTests.swift': ('acf3e02ae636c407fcc4f678910ae3ba6a63a11648b6442f472949e224ec311a', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path, choices: choices, listLimit: listLimit)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path, choices, listLimit] in\n            try CarPlayCatalogScaleTests.measureAll(path: path, choices: choices, listLimit: listLimit)\n        }.value\n')]), 'PrimuseTests/MusicDiscoveryCatalogScaleTests.swift': ('c264666c9b315c7b87776e6323e3f8fb73d77e9d1efd3999f3e52133f0281801', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path, mapped: mapped, reference: reference)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path, mapped, reference] in\n            try MusicDiscoveryCatalogScaleTests.measureAll(path: path, mapped: mapped, reference: reference)\n        }.value\n')]), 'PrimuseTests/ReleaseCategoryBackfillScaleTests.swift': ('3a360ffe98eeb3c26e81ed7199634a5f80f3b87502505c5356ad4b2518330b90', [('        let lines = try await Task.detached(priority: .utility) { () throws -> [String] in\n            try Self.measureAll(path: path)\n        }.value\n', '        let lines: [String] = try await Task.detached(priority: .utility) { [path] in\n            try ReleaseCategoryBackfillScaleTests.measureAll(path: path)\n        }.value\n'), ('        try await Task.detached(priority: .utility) { () throws -> String in\n', '        try await Task.detached(priority: .utility) { [catalogPath] in\n')]), 'PrimuseTests/MusicDiscoveryEngineEquivalenceTests.swift': ('0ce9061a66722f93cac70173d5703833b1386d094ca86ca473db69a726461905', [('        return (0..<count).map { index in\n            Song(\n                // Every 997th id repeats its predecessor: duplicate ids exist in real libraries.\n                id: String(format: "song-%05d", index % 997 == 0 && index > 0 ? index - 1 : index),\n                title: titles[index % titles.count],\n                albumID: index % 5 == 0 ? "album-\\((index / 7) % 40)" : nil,\n                artistID: index % 11 == 0 ? "artist-\\(index % 13)" : (index % 17 == 0 ? " " : nil),\n                albumTitle: albums[(index / 3) % albums.count],\n                artistName: artists[index % artists.count],\n                duration: index % 23 == 0 ? 0 : Double(20 + (index * 37) % 400),\n                fileFormat: .flac,\n                filePath: index % 29 == 0 ? "" : "Music/Folder\\(index % 9)/Sub\\(index % 4)/\\(index).flac",\n                sourceID: index % 3 == 0 ? "source-a" : "source-b",\n                genre: genres[index % genres.count],\n                year: index % 6 == 0 ? nil : 1990 + (index * 7) % 30,\n                dateAdded: now.addingTimeInterval(-Double((index * 7919) % (90 * 86_400))),\n                coverArtFileName: index % 4 == 0 ? nil : (index % 9 == 0 ? "" : "cover-\\(index).jpg")\n            )\n        }\n', '        var songs: [Song] = []\n        songs.reserveCapacity(count)\n        for index in 0..<count {\n            // Every 997th id repeats its predecessor: duplicate ids exist in real libraries.\n            let idNumber: Int = (index % 997 == 0 && index > 0) ? index - 1 : index\n            let songID: String = String(format: "song-%05d", idNumber)\n            let title: String = titles[index % titles.count]\n            let albumID: String? = index % 5 == 0 ? "album-\\((index / 7) % 40)" : nil\n            let artistID: String? = index % 11 == 0 ? "artist-\\(index % 13)" : (index % 17 == 0 ? " " : nil)\n            let albumTitle: String? = albums[(index / 3) % albums.count]\n            let artistName: String? = artists[index % artists.count]\n            let duration: TimeInterval = index % 23 == 0 ? 0 : Double(20 + (index * 37) % 400)\n            let filePath: String = index % 29 == 0 ? "" : "Music/Folder\\(index % 9)/Sub\\(index % 4)/\\(index).flac"\n            let sourceID: String = index % 3 == 0 ? "source-a" : "source-b"\n            let genre: String? = genres[index % genres.count]\n            let year: Int? = index % 6 == 0 ? nil : 1990 + (index * 7) % 30\n            let dateAdded: Date = now.addingTimeInterval(-Double((index * 7919) % (90 * 86_400)))\n            let coverArtFileName: String? = index % 4 == 0 ? nil : (index % 9 == 0 ? "" : "cover-\\(index).jpg")\n            let song = Song(\n                id: songID,\n                title: title,\n                albumID: albumID,\n                artistID: artistID,\n                albumTitle: albumTitle,\n                artistName: artistName,\n                duration: duration,\n                fileFormat: .flac,\n                filePath: filePath,\n                sourceID: sourceID,\n                genre: genre,\n                year: year,\n                dateAdded: dateAdded,\n                coverArtFileName: coverArtFileName\n            )\n            songs.append(song)\n        }\n        return songs\n')]), 'PrimuseTests/ListeningFeaturesTests.swift': ('525620c996ae08f13f704e0c2dc7ffcd7c37e04a66bd72654b044eda5103eb21', [('        let items = (0..<4).map { index in\n            SpokenWordBookItem(\n                id: "continue-\\(index)", title: "Chapter", albumTitle: "Book \\(index)",\n                duration: 600, sourceID: "continue-source",\n                position: index == 0 ? nil : 60,\n                positionUpdatedAt: index == 0 ? nil : Date(timeIntervalSince1970: Double(index))\n            )\n        }\n        let books = SpokenWordBookGrouping.books(from: items)\n        func book(_ index: Int) throws -> SpokenWordBook {\n            try XCTUnwrap(books.first { $0.items.contains { $0.id == "continue-\\(index)" } })\n        }\n        let archived = try book(3)\n        let snapshot = SpokenWordLibrarySnapshot(books: books, archivedBookIDs: [archived.id])\n        XCTAssertEqual(snapshot.listeningEntries.map(\\.id), try [book(2).id, book(1).id])\n        let playing = snapshot.listening(to: try book(0).id)\n        XCTAssertEqual(playing.listeningEntries.map(\\.id), try [book(0).id, book(2).id, book(1).id])\n        let promoted = snapshot.listening(to: try book(1).id)\n        XCTAssertEqual(promoted.listeningEntries.map(\\.id), try [book(1).id, book(2).id])\n        XCTAssertEqual(Set(promoted.allEntries.map(\\.id)).count, promoted.allEntries.count)\n        XCTAssertEqual(snapshot.listening(to: archived.id).listeningEntries.map(\\.id), snapshot.listeningEntries.map(\\.id))\n', '        var items: [SpokenWordBookItem] = []\n        for index in 0..<4 {\n            let position: TimeInterval? = index == 0 ? nil : 60\n            let positionUpdatedAt: Date? = index == 0 ? nil : Date(timeIntervalSince1970: Double(index))\n            let item = SpokenWordBookItem(\n                id: "continue-\\(index)", title: "Chapter", albumTitle: "Book \\(index)",\n                duration: 600, sourceID: "continue-source",\n                position: position,\n                positionUpdatedAt: positionUpdatedAt\n            )\n            items.append(item)\n        }\n        let books: [SpokenWordBook] = SpokenWordBookGrouping.books(from: items)\n        func book(_ index: Int) throws -> SpokenWordBook {\n            let wantedID: String = "continue-\\(index)"\n            let found: SpokenWordBook? = books.first { candidate in\n                candidate.items.contains { $0.id == wantedID }\n            }\n            return try XCTUnwrap(found)\n        }\n        let archived = try book(3)\n        let book0ID: String = try book(0).id\n        let book1ID: String = try book(1).id\n        let book2ID: String = try book(2).id\n        let snapshot = SpokenWordLibrarySnapshot(books: books, archivedBookIDs: [archived.id])\n        let snapshotIDs: [String] = snapshot.listeningEntries.map { $0.id }\n        XCTAssertEqual(snapshotIDs, [book2ID, book1ID])\n        let playing = snapshot.listening(to: book0ID)\n        let playingIDs: [String] = playing.listeningEntries.map { $0.id }\n        XCTAssertEqual(playingIDs, [book0ID, book2ID, book1ID])\n        let promoted = snapshot.listening(to: book1ID)\n        let promotedIDs: [String] = promoted.listeningEntries.map { $0.id }\n        XCTAssertEqual(promotedIDs, [book1ID, book2ID])\n        let allPromotedIDs: [String] = promoted.allEntries.map { $0.id }\n        XCTAssertEqual(Set(allPromotedIDs).count, promoted.allEntries.count)\n        let archivedIDs: [String] = snapshot.listening(to: archived.id).listeningEntries.map { $0.id }\n        XCTAssertEqual(archivedIDs, snapshotIDs)\n')])}

extra = 'P19_PAIRS = {}\n'
for rel, (digest, pairs) in FILES.items():
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    text = raw.decode("utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError('Missing or ambiguous anchor in ' + rel + ': ' + old[:70])
    # Size ratchet: files whose rewrite adds lines trade blank lines
    # elsewhere in the same file (unique context, outside edited spans),
    # as p17 does -- line budget preserved exactly.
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP19_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

# p18 has already merged its AmbientSoundMixer entry after P17_PAIRS;
# insert P19_PAIRS spread before it.
code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p19_test_target_expressions_simplified(self):
        # GitHub Xcode rejected: explicit-signature Task.detached
        # closures capturing Self in scale tests (region-based
        # isolation checker), the 14-argument ternary Song(...) in
        # makeLibrary, and keypath+try-array XCTAssertEqual in the
        # continue-listening test. Codemagic's newer Xcode passed.
        patcher.patch(self.root)
        scale_files = [
            'SourcePagesTransferCatalogScaleTests', 'ReleaseDateCatalogScaleTests',
            'ReleaseCategoryBackfillScaleTests', 'CarPlayCatalogScaleTests',
            'MusicDiscoveryCatalogScaleTests', 'PageFunctionGapsCatalogScaleTests',
            'PlayByIDsScaleTests',
        ]
        for name in scale_files:
            text = (self.root / f'PrimuseTests/{name}.swift').read_text(encoding="utf-8")
            self.assertNotIn('() throws -> [String] in', text, name)
            self.assertNotIn('try Self.measureAll', text, name)
            self.assertIn(f'let lines: [String] = try await Task.detached(priority: .utility)', text, name)
            self.assertIn(f'try {name}.measureAll(', text, name)
        backfill = (self.root / 'PrimuseTests/ReleaseCategoryBackfillScaleTests.swift').read_text(encoding="utf-8")
        self.assertNotIn('() throws -> String in', backfill)
        self.assertIn('Task.detached(priority: .utility) { [catalogPath] in', backfill)
        discovery = (self.root / 'PrimuseTests/MusicDiscoveryEngineEquivalenceTests.swift').read_text(encoding="utf-8")
        self.assertIn('var songs: [Song] = []', discovery)
        self.assertIn('let dateAdded: Date = now.addingTimeInterval(-Double((index * 7919) % (90 * 86_400)))', discovery)
        self.assertIn('let idNumber: Int = (index % 997 == 0 && index > 0) ? index - 1 : index', discovery)
        self.assertNotIn('return (0..<count).map { index in', discovery)
        listening = (self.root / 'PrimuseTests/ListeningFeaturesTests.swift').read_text(encoding="utf-8")
        self.assertIn('var items: [SpokenWordBookItem] = []', listening)
        self.assertIn('let snapshotIDs: [String] = snapshot.listeningEntries.map { $0.id }', listening)
        self.assertIn('XCTAssertEqual(snapshotIDs, [book2ID, book1ID])', listening)
        self.assertIn('XCTAssertEqual(playingIDs, [book0ID, book2ID, book1ID])', listening)
        self.assertIn('XCTAssertEqual(promotedIDs, [book1ID, book2ID])', listening)
        self.assertNotIn('try [book(2).id, book(1).id]', listening)
        # Every P19 file is SHA-pinned in the installer.
        for rel in patcher.P19_PAIRS:
            self.assertIn(rel, patcher.HASHES)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
