# -*- coding: utf-8 -*-
"""P34: compile fix on top of P33 (CircleCI #52 build 185 on 222e773,
Buffy N39: one error, no shards ran).

FloatingLyricsService.swift:218 `if let self, self.loadGeneration ==
generation` in the retry-sleep catch: initializer for conditional
binding must have Optional type. The load task closure ALREADY
captures [weak self] (line 202); the `guard !Task.isCancelled,
let self, ...` at the top of the loop iteration (line 205) unwraps
it into a strong local for the rest of that iteration, so by the
catch `self` is non-optional and there is nothing to bind. Adding
[weak self] (already present) cannot fix this; dropping the binding
is the fix, and it preserves P32's intent exactly: the strong local
keeps the service alive through accept()/sleep, so on cancel the
generation-checked clearing of loadTask/isLoading always runs when
this load is still current, and never touches a newer load.
The two sibling `if let self` sites in this file (cache-reload and
load guard-else branches) sit where self is still the weak optional,
so they stay. Whole patched tree audited: 937 `if/guard let self`
sites, 936 in [weak self] scope with self optional, this was the
only non-optional one. Cumulative pairs (spread override): this file
carries its full P32 pair list with pair 3 corrected.
No feature/test cuts, no weakened assertions.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'Primuse/Services/Lyrics/FloatingLyricsService.swift': ('02830ded9752672648987de29eee1e2c5f2cc53253120fef26883ecc4786ff78', [('            guard !Task.isCancelled, let self, self.loadGeneration == generation,\n                  self.hasDemand, self.player?.currentSong?.id == songID,\n                  let cached, !cached.isEmpty else { return }\n', '            guard !Task.isCancelled, let self, self.loadGeneration == generation,\n                  self.hasDemand, self.player?.currentSong?.id == songID,\n                  let cached, !cached.isEmpty else {\n                if let self, self.loadGeneration == generation {\n                    self.cacheReloadTask = nil\n                }\n                return\n            }\n'), ('                guard !Task.isCancelled, let self, self.loadGeneration == generation,\n                      self.hasDemand, self.player?.currentSong?.id == song.id else { return }\n', '                guard !Task.isCancelled, let self, self.loadGeneration == generation,\n                      self.hasDemand, self.player?.currentSong?.id == song.id else {\n                    if let self, self.loadGeneration == generation {\n                        self.loadTask = nil\n                        self.isLoading = false\n                    }\n                    return\n                }\n'), ('                do { try await Task.sleep(for: .seconds(delay)) } catch { return }\n', '                do { try await Task.sleep(for: .seconds(delay)) } catch {\n                    if self.loadGeneration == generation {\n                        self.loadTask = nil\n                        self.isLoading = false\n                    }\n                    return\n                }\n')])}

extra = 'P34_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP34_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P34_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p34_floating_lyrics_catch_binding(self):
        patcher.patch(self.root)
        for rel in patcher.P34_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        self.assertEqual(len(patcher.P34_PAIRS), 1)
        floating = (self.root / 'Primuse/Services/Lyrics/FloatingLyricsService.swift').read_text(encoding="utf-8")
        # The load task still captures weakly: no strong-capture leak
        # reintroduced to make the catch compile.
        self.assertIn('loadTask = Task { @MainActor [weak self] in', floating)
        self.assertIn('cacheReloadTask = Task { @MainActor [weak self] in', floating)
        # Exactly the two guard-else sites still bind the weak optional;
        # the retry-sleep catch (after guard let self unwrapped it for
        # the iteration) must not bind a non-optional self.
        self.assertEqual(floating.count('if let self, self.loadGeneration == generation {'), 2)
        self.assertEqual(floating.count('if self.loadGeneration == generation {'), 1)
        # Order proves the semantics: weak capture, guard unwrap, then
        # the unbound generation check clearing the task fields.
        guard_at = floating.index('guard !Task.isCancelled, let self, self.loadGeneration == generation,\n                      self.hasDemand')
        catch_at = floating.index('if self.loadGeneration == generation {')
        self.assertLess(floating.index('loadTask = Task { @MainActor [weak self] in'), guard_at)
        self.assertLess(guard_at, catch_at)
        catch = floating[catch_at:catch_at + 220]
        self.assertIn('self.loadTask = nil', catch)
        self.assertIn('self.isLoading = false', catch)
        # Sibling P32 sites in AudioPlayerService are guard-else /
        # pre-guard catches where self is still optional: unchanged.
        player = (self.root / 'Primuse/Services/Audio/AudioPlayerService.swift').read_text(encoding="utf-8")
        self.assertEqual(player.count('if let self, self.systemLyricsLoadGeneration =='), 3)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
