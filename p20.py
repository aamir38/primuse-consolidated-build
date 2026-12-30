# -*- coding: utf-8 -*-
"""P20: simplify stride/filter pixel-count expressions GitHub Swift times out on.

GitHub shard run: FloatingLyricsTests.swift:455
`stride(...).filter { abs(Int(first[$0]) - Int(later[$0])) + ... }.count`
exceeded the type-checker ("unable to type-check in reasonable time").
Whole-test-tree scan for the same shape (stride + filter/allSatisfy
closure doing multi-term Int(...) arithmetic over byte buffers) found:
- FloatingLyricsTests: two more blue-pixel stride/filter counts and
  the alpha stride/allSatisfy in the same test (lines 394, 462, 466).
- MissingArtworkRenderingTests.pinkPixels: stride/filter, two
  Int(...) comparisons joined by &&.
- TVColorBackgroundIsolationTests.saturatedPixels: stride/filter,
  Int(...) comparisons with a ternary channel index inside $0 math.
All rewritten as explicit for-loops with typed Int locals; thresholds,
stride ranges and assertions verbatim. Other stride/filter uses in the
tree are single simple comparisons / no Int arithmetic and were left.
No assertion, fixture value, or coverage changed.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/FloatingLyricsTests.swift': ('92b4120f52b5dfa0ef738aa10006fcfe43f234573652080467e021857e66a300', [('        let bluePixels = stride(from: 0, to: bytes.count, by: 4).filter {\n            Int(bytes[$0 + 2]) - Int(bytes[$0]) > 35\n        }.count\n', '        var bluePixels: Int = 0\n        for offset in stride(from: 0, to: bytes.count, by: 4) {\n            let blue: Int = Int(bytes[offset + 2])\n            let red: Int = Int(bytes[offset])\n            if blue - red > 35 { bluePixels += 1 }\n        }\n'), ('        let changed = stride(from: 0, to: first.count, by: 4).filter {\n            abs(Int(first[$0]) - Int(later[$0]))\n                + abs(Int(first[$0 + 1]) - Int(later[$0 + 1]))\n                + abs(Int(first[$0 + 2]) - Int(later[$0 + 2])) > 12\n        }.count\n', '        var changed: Int = 0\n        for offset in stride(from: 0, to: first.count, by: 4) {\n            let redDiff: Int = abs(Int(first[offset]) - Int(later[offset]))\n            let greenDiff: Int = abs(Int(first[offset + 1]) - Int(later[offset + 1]))\n            let blueDiff: Int = abs(Int(first[offset + 2]) - Int(later[offset + 2]))\n            let totalDiff: Int = redDiff + greenDiff + blueDiff\n            if totalDiff > 12 { changed += 1 }\n        }\n'), ('            let bluePixels = stride(from: 0, to: frame.count, by: 4).filter {\n                Int(frame[$0 + 2]) - Int(frame[$0]) > 35\n            }.count\n            XCTAssertGreaterThan(bluePixels, 195 * 300 / 3)\n            XCTAssertTrue(stride(from: 3, to: frame.count, by: 4).allSatisfy { frame[$0] == 255 })\n', '            var bluePixels: Int = 0\n            for offset in stride(from: 0, to: frame.count, by: 4) {\n                let blue: Int = Int(frame[offset + 2])\n                let red: Int = Int(frame[offset])\n                if blue - red > 35 { bluePixels += 1 }\n            }\n            XCTAssertGreaterThan(bluePixels, 195 * 300 / 3)\n            var allAlphaOpaque: Bool = true\n            for offset in stride(from: 3, to: frame.count, by: 4) {\n                if frame[offset] != 255 { allAlphaOpaque = false }\n            }\n            XCTAssertTrue(allAlphaOpaque)\n')]), 'PrimuseTests/MissingArtworkRenderingTests.swift': ('42c3210dcd4caa5ea4d9861980071e577f35d7ff39be39ef19cc5232e9fb9a2e', [('    private func pinkPixels(_ pixels: [UInt8]) -> Int {\n        stride(from: 0, to: pixels.count, by: 4).filter { offset in\n            Int(pixels[offset]) > Int(pixels[offset + 1]) + 40\n                && Int(pixels[offset + 2]) > Int(pixels[offset + 1]) + 20\n        }.count\n    }\n', '    private func pinkPixels(_ pixels: [UInt8]) -> Int {\n        var count: Int = 0\n        for offset in stride(from: 0, to: pixels.count, by: 4) {\n            let red: Int = Int(pixels[offset])\n            let green: Int = Int(pixels[offset + 1])\n            let blue: Int = Int(pixels[offset + 2])\n            if red > green + 40 && blue > green + 20 { count += 1 }\n        }\n        return count\n    }\n')]), 'PrimuseTVTests/TVColorBackgroundIsolationTests.swift': ('26c7172f300eb30f41ae14bb3900d2661cb328d7a54b7de7ba1ee877b6b8a082', [('            func saturatedPixels(_ pixels: [UInt8], channel: Int) -> Int {\n                stride(from: 0, to: pixels.count, by: 4).filter {\n                    Int(pixels[$0 + channel]) > Int(pixels[$0 + 1]) + 80\n                        && Int(pixels[$0 + channel]) > Int(pixels[$0 + (channel == 0 ? 2 : 0)]) + 30\n                }.count\n            }\n', '            func saturatedPixels(_ pixels: [UInt8], channel: Int) -> Int {\n                var count: Int = 0\n                let otherChannel: Int = channel == 0 ? 2 : 0\n                for offset in stride(from: 0, to: pixels.count, by: 4) {\n                    let value: Int = Int(pixels[offset + channel])\n                    let green: Int = Int(pixels[offset + 1])\n                    let other: Int = Int(pixels[offset + otherChannel])\n                    if value > green + 80 && value > other + 30 { count += 1 }\n                }\n                return count\n            }\n')])}

extra = 'P20_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP20_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

# p18 has already merged its AmbientSoundMixer entry after P17_PAIRS;
# insert P20_PAIRS spread before it.
code = once(installer.read_text(encoding="utf-8"),
            'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, ',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p20_pixel_stride_expressions_simplified(self):
        # GitHub Swift timed out type-checking FloatingLyricsTests:455
        # stride/filter multi-term Int arithmetic; same shape in the
        # blue/alpha counts there, MissingArtwork pinkPixels and TV
        # saturatedPixels. Explicit loops, thresholds verbatim.
        patcher.patch(self.root)
        floating = (self.root / 'PrimuseTests/FloatingLyricsTests.swift').read_text(encoding="utf-8")
        self.assertIn('var changed: Int = 0', floating)
        self.assertIn('let totalDiff: Int = redDiff + greenDiff + blueDiff', floating)
        self.assertIn('if totalDiff > 12 { changed += 1 }', floating)
        self.assertIn('XCTAssertGreaterThan(changed, 195 * 300 / 10)', floating)
        self.assertEqual(floating.count('var bluePixels: Int = 0'), 2)
        self.assertIn('var allAlphaOpaque: Bool = true', floating)
        self.assertNotIn('.filter {', floating)
        self.assertNotIn('.allSatisfy { frame[$0] == 255 }', floating)
        missing = (self.root / 'PrimuseTests/MissingArtworkRenderingTests.swift').read_text(encoding="utf-8")
        self.assertIn('if red > green + 40 && blue > green + 20 { count += 1 }', missing)
        tv = (self.root / 'PrimuseTVTests/TVColorBackgroundIsolationTests.swift').read_text(encoding="utf-8")
        self.assertIn('let otherChannel: Int = channel == 0 ? 2 : 0', tv)
        self.assertIn('if value > green + 80 && value > other + 30 { count += 1 }', tv)
        for rel in patcher.P20_PAIRS:
            self.assertIn(rel, patcher.HASHES)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
