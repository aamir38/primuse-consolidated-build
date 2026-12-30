# -*- coding: utf-8 -*-
"""P17: partition presentation-heavy view bodies codebase-wide.

Run #23 failed RadioStationsView (7 sheets+4 alerts+2 confirmationDialogs
chained in one body). Run #24 then failed SettingsView:1330: the scraper
body starts with a local @Bindable declaration, which only compiled because
View.body carries an implicit @ViewBuilder; the partitioned private var
lost it and had no return. Run #26 proved explicit @ViewBuilder alone is
still insufficient for that segment: a local @Bindable declaration inside a
result builder breaks opaque-type inference over the huge Form chain. A
segment whose first statement is a local declaration therefore becomes a
plain computed property with an explicit `return` before the view
expression (local declaration kept verbatim, bindings unchanged); every
other segment carries explicit @ViewBuilder (unless the original
declaration already had one on the preceding line). Audit of all 13
bodies: SettingsView scraper is the only local-declaration-first segment. A codebase-wide scan (presentation+handler modifiers
per view body) found equal/worse bodies that would fail next. Partition each
at modifier boundaries into chained private vars, preserving order, triggers,
payloads, dismissal, and line budget (blank lines between declarations are
traded for seam lines). No functionality removed or altered.
Also (run #26, other-AI review verified): PrimuseTests SpokenChapterGeneratorTests passes @MainActor-isolated method reference `answer` to @MainActor async-throws closure param; Swift 6/Xcode 26 rejects. Wrap all 7 sites as { self.answer($0) }; assertions unchanged.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
preflight = root / 'preflight.py'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

extra = 'P17_PAIRS = {}\nP17_SPLITS = {}\n'
_used_blank_contexts = set()

def split_view(rel, digest, line, decl, cuts):
    """cuts: [(segment_name, anchor)] anchor is modifier text without indent;
    segment_name holds everything before anchor; final segment keeps decl."""
    global extra
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    i = line - 1
    if lines[i].strip() != decl + ': some View {':
        raise ValueError(rel + ' decl at ' + str(line) + ': ' + lines[i])
    end = lines.index('    }\n', i) + 1
    # Conditional-compilation balance must be zero at every seam, so a seam
    # never lands inside an #if block.
    for name, anchor in cuts:
        pos = ''.join(lines[i:end]).find(anchor)
        if pos < 0:
            raise ValueError(rel + ' anchor missing ' + anchor[:60])
        before = ''.join(lines[i:end])[:pos]
        depth = before.count('\n        #if') + before.count('\n            #if') \
            - before.count('\n        #endif') - before.count('\n            #endif')
        if depth != 0:
            raise ValueError(rel + ' seam inside #if at ' + anchor[:60])
    # Trade blank lines between declarations for seam lines, as separate
    # small pairs so the body pair never overlaps other patches' regions.
    text_all = ''.join(lines)
    installer_text = installer.read_text(encoding="utf-8")
    blank_pairs = []
    chosen = []
    candidates = [k for k in range(len(lines) - 1, 0, -1)
                  if not (i - 3 <= k <= end) and lines[k] == '\n'
                  and lines[k-1].strip() and lines[k+1].strip()]
    # Prefer blanks not followed by a declaration (other patches may rename
    # declarations); fall back to any blank outside the body span.
    for pool in ([k for k in candidates if not any(w in lines[k+1] for w in ('var ', 'func ', 'struct ', 'class ', 'enum ', 'extension '))],
                 candidates):
        for k in pool:
            if len(blank_pairs) == 3 * len(cuts):
                break
            ctx_old = lines[k-1] + lines[k] + lines[k+1]
            if text_all.count(ctx_old) == 1 and text_all.count(lines[k-1] + lines[k+1]) == 0 and ctx_old not in _used_blank_contexts and all(abs(k - c) > 2 for c in chosen):
                chosen.append(k)
                _used_blank_contexts.add(ctx_old)
                blank_pairs.append((ctx_old, lines[k-1] + lines[k+1]))
    if len(blank_pairs) != 3 * len(cuts):
        raise ValueError('Cannot preserve line budget: ' + rel)
    old = ''.join(lines[i:end])
    body = old
    inherited_builder = lines[i-1].strip() == '@ViewBuilder'
    # Local-declaration-first segment (SettingsView @Bindable, runs #24/#26):
    # neither implicit nor explicit @ViewBuilder infers the opaque type, so
    # use a plain computed property + explicit return (see docstring).
    import re as _re
    first = next((x for x in lines[i+1:end] if x.strip() and not x.strip().startswith('//')), '')
    local_first = bool(_re.match(r'\s*(@\w+\s+)?(let|var)\s', first))
    if local_first and inherited_builder:
        raise ValueError(rel + ' local-declaration-first with inherited @ViewBuilder')
    signature = ('    ' if inherited_builder or local_first else '    @ViewBuilder ') + 'private var ' + cuts[0][0] + ': some View {\n'
    new = signature + body[len(lines[i]):]
    returns = []
    if local_first:
        nl = new.splitlines(keepends=True)
        seen_decl = False
        for k in range(1, len(nl)):
            t = nl[k].strip()
            if not t or t.startswith('//'):
                continue
            if not seen_decl:
                seen_decl = True
                continue
            old_line = nl[k]
            nl[k] = _re.sub(r'^(\s*)', r'\1return ', old_line, count=1)
            returns.append((old_line, nl[k]))
            break
        if not returns:
            raise ValueError(rel + ' no view expression after local declaration')
        new = ''.join(nl)
    splits = []
    for k, (name, anchor) in enumerate(cuts):
        nxt = '@ViewBuilder private var ' + cuts[k+1][0] if k+1 < len(cuts) else decl
        seam = '    }\n    ' + nxt + ': some View {\n        ' + name + '\n'
        # anchor may start with #if (indent 8) or a modifier (indent 8/12)
        found = None
        for indent in ('        ', '            '):
            marker = indent + anchor
            if new.count(marker) == 1:
                found = marker
                break
        if found is None:
            raise ValueError(rel + ' ambiguous anchor ' + anchor[:60])
        new = once(new, found, seam + found)
        splits.append(seam)
    if len(new.splitlines()) != len(old.splitlines()) + 3 * len(cuts):
        raise ValueError('Unexpected line count: ' + rel)
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP17_PAIRS.setdefault(Path({rel!r}), []).extend([({old!r},{new!r})] + {blank_pairs!r})\n'
    extra += f'P17_SPLITS.setdefault(Path({rel!r}), []).append({(signature, lines[i], splits, returns)!r})\n'

# Digests/decl lines are filled by the generator below (PINS placeholder).
TARGETS = [('Primuse/Views/Radio/RadioStationsView.swift', '95fb538844f5993d51c3eb16ac581b1d77322d66c36a3c9f716b918b0ce942cd', 124, 'var body', [('radioChromeContent', '.sheet(isPresented: $showingNewStation)'), ('radioSheetContent', '.confirmationDialog(\n            String(localized: "radio_manage_delete_confirm_title"),\n            isPresented: batchDeleteDialogPresented'), ('radioDialogContent', '.sheet(item: $detailStation)'), ('radioDetailContent', '.onChange(of: visibleStationIDs)')]), ('Primuse/Views/Settings/SettingsView.swift', '2e462f90d60e09991e81ab6d23c5f2ef31efb67333b9fee953506ee73b2a728b', 1330, 'var body', [('scraperFormContent', '.sheet(item: $libraryTidySongs)'), ('scraperSheetContent', '.alert("cookie_config"'), ('scraperAlertContent', '.alert(\n            "lyrics_embed_confirm_title",')]), ('Primuse/Views/Components/SongRowView.swift', '87720c9ff96595d63ead753dc81955f1a05e4eab4810e173bce89ab796e08736', 225, 'private var presentationHost', [('songRowAlertContent', '.sheet(isPresented: $showAddToPlaylist)'), ('songRowSheetContent', '.alert(\n            String(localized: "offline_download_failed"),'), ('songRowConfirmContent', '#if os(macOS)\n        .task(id: actionRequest?.id)')]), ('Primuse/Views/Sources/SourcesView.swift', '6eb9ca3514629134cb5a30acb7f6e5a29ac4edefce49dec195f7aa3ae51fd9cb', 477, 'var body', [('sourcesChromeContent', '.sheet(isPresented: $showTransfer)'), ('sourcesSheetContent', '.sheet(item: $diagnosingSource)'), ('sourcesDetailContent', '.navigationDestination(item: $openedSource)')]), ('Primuse/Views/NowPlaying/NowPlayingView.swift', '590b97ccaa1356eb248cdfda0f0f358ff89c3fe7e74d918f250e2d86a5680c6a', 5200, 'private var mediaPresentations', [('mediaSheetContent', '#if os(iOS)\n        .fullScreenCover(isPresented: $showKaraoke)'), ('mediaCoverContent', '.sheet(item: $lyricPosterComposer)'), ('mediaPanelContent', '#if os(iOS)\n        .sheet(item: $audioPanel)')]), ('Primuse/Views/Settings/CarPlaySettingsView.swift', '3495755b962b6dad597e91ce7284a244c450b61fa836775aca5417ca5f5f4981', 64, 'var body', [('carPlayChromeContent', '.sheet(isPresented: $addingModule)'), ('carPlaySheetContent', '.alert("carplay_save_preset"')]), ('Primuse/Views/Library/PlaylistDetailView.swift', 'cc1af05047d8be01cff815b85d25fff4779fcd2eac3e4f63e763d08214275aaf', 526, 'var body', [('playlistChromeContent', '.alert("playlist_remove_offline_none"'), ('playlistDialogContent', '.sheet(isPresented: $showsDescriptionEditor)'), ('playlistSheetContent', '.sheet(isPresented: $showArtworkEditor)')]), ('Primuse/Views/Library/ArtistDetailView.swift', 'acb952930b15c0bfc6bb2cfdf7158819bef5374eaa7c433fc22dc5278e4edc57', 277, 'var body', [('artistChromeContent', '#if os(iOS)\n        .navigationDestination(isPresented: $showsAllSongs)'), ('artistNavContent', '#if os(iOS) || os(macOS)\n        .background {'), ('artistSheetContent', '#if os(iOS)\n        .toolbar {')])] + [('Primuse/Views/Library/PlaylistListView.swift', '3f301b2f2d4f706210d5083e507d6a2e87ba75bbd2e491d1c75ef31cab9e4536', 158, 'var body', [('playlistListChromeContent', '.sheet(isPresented: $showPlaylistImport)'), ('playlistListSheetContent', '.alert(LocalizedStringKey(editingGroupID')]), ('Primuse/Views/Library/LyricsEditorView.swift', 'a1566c410f473d7c533a21ab04d67d82dc3c707cee5733be93afdbbdf5554c3c', 165, 'var body', [('lyricsEditorChromeContent', '.sheet(item: $alignmentDraft)'), ('lyricsEditorSheetContent', '.sheet(isPresented: $showTimingRepair)')]), ('Primuse/Views/Library/TagEditorView.swift', '8d0f908c235f28128d772fffd5c322d184d2316b780e0e77581ec76367107b61', 143, 'var body', [('tagEditorChromeContent', '.alert(String(localized: "tag_editor_lyrics_error_title")'), ('tagEditorAlertContent', '#if os(macOS)\n        // iOS 的这个确认挂在工具栏的「保存」上（见 legacyBody）。\n        .confirmationDialog(')]), ('Primuse/Views/Sharing/ListeningShareViews.swift', 'fe69ea846df49eed2287c1f1180b85b176a01d12463a119c9f82c9a6022c9031', 675, 'var body', [('shareHubChromeContent', '.sheet(item: $outgoing)'), ('shareHubSheetContent', '.sheet(isPresented: $sharesBookLink)')]), ('Primuse/Views/NowPlaying/NowPlayingView.swift', '590b97ccaa1356eb248cdfda0f0f358ff89c3fe7e74d918f250e2d86a5680c6a', 5098, 'private var libraryPresentations', [('librarySheetContent', '#if os(iOS)\n        .sheet('), ('libraryPanelContent', '.sheet(item: $scrapeTargetSong)')])]
for rel, digest, line, decl, cuts in TARGETS:
    split_view(rel, digest, line, decl, cuts)

# Test-target Swift 6 concurrency fix (run #26): bare method reference to
# @MainActor-isolated `answer` passed as @MainActor async throws closure.
_trel = 'PrimuseTests/SpokenChapterGeneratorTests.swift'
_traw = (checkout / _trel).read_bytes()
_tdigest = '7d52f0e2e8dc618e912390b4445489aeeb514549fe804bcaecb9f2e873287b32'
if sha256(_traw).hexdigest() != _tdigest:
    raise ValueError('Pin mismatch: ' + _trel)
_told = _traw.decode("utf-8")
if _told.count('request: answer)') != 7:
    raise ValueError('Expected 7 request: answer sites')
_tnew = _told.replace('request: answer)', 'request: { self.answer($0) })')
extra += f'HASHES[Path({_trel!r})] = {_tdigest!r}\nP17_PAIRS.setdefault(Path({_trel!r}), []).extend([({_told!r},{_tnew!r})])\n'

code = once(installer.read_text(encoding="utf-8"), 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS,',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS,')
# P9 already edits NowPlayingView; merge instead of overwriting P17 pairs.
code = once(code, 'PLAYLIST_LIST: PLAYLIST_LIST_PAIRS',
            'PLAYLIST_LIST: P17_PAIRS[PLAYLIST_LIST] + PLAYLIST_LIST_PAIRS')
code = once(code, 'P9_NOW_PLAYING: P9_NOW_PLAYING_PAIRS',
            'P9_NOW_PLAYING: P17_PAIRS[P9_NOW_PLAYING] + P9_NOW_PLAYING_PAIRS')
suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r'''
    def test_p17_exact_presentation_roundtrip(self):
        patcher.patch(self.root)
        for path, split_list in patcher.P17_SPLITS.items():
            actual = (self.root / path).read_text(encoding="utf-8")
            for old, new in patcher.edits()[path]:
                if (old, new) not in patcher.P17_PAIRS[path]:
                    actual = actual.replace(new, old)
            for signature, original, seams, returns in split_list:
                for seam in seams:
                    self.assertEqual(actual.count(seam), 1, str(path))
                    actual = actual.replace(seam, '')
                self.assertEqual(actual.count(signature), 1, str(path))
                actual = actual.replace(signature, original)
                for old_line, new_line in returns:
                    self.assertEqual(actual.count(new_line), 1, str(path))
                    actual = actual.replace(new_line, old_line)
            self.assertEqual([l for l in actual.splitlines() if l],
                             [l for l in self.original[path].decode("utf-8").splitlines() if l],
                             str(path))

    def test_p17_segments_carry_viewbuilder(self):
        # Runs #24/#26: a segment starting with a local declaration
        # (@Bindable in SettingsView) fails opaque inference with implicit
        # AND explicit @ViewBuilder; it must be a plain var with explicit
        # return. All other segments carry @ViewBuilder.
        import re
        patcher.patch(self.root)
        for path, split_list in patcher.P17_SPLITS.items():
            actual = (self.root / path).read_text(encoding="utf-8")
            for signature, original, seams, returns in split_list:
                if returns:
                    self.assertNotIn('@ViewBuilder', signature, str(path))
                    for old_line, new_line in returns:
                        self.assertIn(new_line, actual, str(path))
                        self.assertTrue(new_line.lstrip().startswith('return '))
                elif '@ViewBuilder' not in signature:
                    self.assertIn('@ViewBuilder\n' + signature, actual, str(path))
                for seam in seams[:-1]:
                    self.assertIn('@ViewBuilder private var', seam, str(path))
            # No generated segment may open with a local declaration
            # unless an explicit return follows in that segment.
            for name in re.findall(r'private var (\w+Content): some View \{', actual):
                seg = actual.split('private var ' + name + ': some View {', 1)[1]
                first = next(x for x in seg.splitlines() if x.strip())
                if re.match(r'\s*(@\w+\s+)?(let|var)\s', first):
                    self.assertRegex(seg, r'(?m)^\s+return\b', f'{path} {name}')

    def test_p17_spoken_test_closure_wrapped(self):
        patcher.patch(self.root)
        text = (self.root / 'PrimuseTests/SpokenChapterGeneratorTests.swift').read_text(encoding="utf-8")
        self.assertNotIn('request: answer)', text)
        self.assertEqual(text.count('request: { self.answer($0) })'), 7)

    def test_p17_presentation_counts_preserved(self):
        patcher.patch(self.root)
        for path in patcher.P17_SPLITS:
            before, after = patcher.P17_PAIRS[path][0]
            for token in ('.sheet(', '.alert(', '.confirmationDialog(',
                          '.fullScreenCover(', '.toolbar', '.navigationDestination(',
                          '.onChange(', '.task'):
                self.assertEqual(after.count(token), before.count(token),
                                 f'{path} {token}')

if __name__ == "__main__":''')
# Strengthen preflight: presentation-chain gate. No view body in the patched
# tree may chain more than 7 presentation modifiers (sheet/alert/dialog/cover)
# in one computed property; P17 partitions keep every segment below that.
gate = '''
def presentation_chain_errors(root):
    import re
    pres = ('sheet', 'alert', 'confirmationDialog', 'fullScreenCover', 'popover')
    findings = []
    for path in sorted((root / "Primuse").rglob("*.swift")):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        i = 0
        while i < len(lines):
            m = re.match(r"^(\\s*)(?:@\\w+\\s+)?(?:private\\s+)?(?:var|func)\\s+(\\w+)[^{]*:\\s*some\\s+(?:View|ToolbarContent)\\b[^{]*\\{\\s*$", lines[i])
            if not m:
                i += 1
                continue
            depth = lines[i].count("{") - lines[i].count("}")
            j = i + 1
            while j < len(lines) and depth > 0:
                depth += lines[j].count("{") - lines[j].count("}")
                j += 1
            body = "\\n".join(lines[i:j])
            # Opaque-return trap (runs #24/#26): a non-body 'some View' var
            # whose first statement is a property-wrapper local declaration
            # (@Bindable etc.) with no explicit return cannot infer its
            # underlying type -- explicit inline @ViewBuilder does NOT save
            # it (run #26). Plain let locals are proven upstream and pass;
            # @ViewBuilder on its own preceding line is the proven upstream
            # Mac pattern and passes.
            seg = [x for x in lines[i+1:j] if x.strip() and not x.strip().startswith("//")]
            own_line_builder = i > 0 and "Builder" in lines[i-1]
            if (m.group(2) != "body" and ": some View" in lines[i] and seg
                    and re.match(r"\\s*@\\w+\\s+(let|var)\\s", seg[0])
                    and not own_line_builder
                    and not any(re.match(r"\\s+return\\b", x) for x in lines[i:j])):
                findings.append(f"{path.relative_to(root)}:{i+1} {m.group(2)} opaque some View with property-wrapper local declaration, no explicit return")
            # Comprehensive segment audit gates (2026-12-30): duplicate
            # builder attribute, unbalanced #if inside one property, and
            # result-builder-only first statement (if/switch/for) in a
            # non-builder 'some View' var. ToolbarContent vars carry an
            # implicit/explicit ToolbarContentBuilder and are exempt.
            if "ViewBuilder" in lines[i] and own_line_builder:
                findings.append(f"{path.relative_to(root)}:{i+1} {m.group(2)} duplicate @ViewBuilder")
            ifs = sum(1 for x in lines[i:j] if re.match(r"\\s*#if\\b", x))
            endifs = sum(1 for x in lines[i:j] if re.match(r"\\s*#endif\\b", x))
            if ifs != endifs:
                findings.append(f"{path.relative_to(root)}:{i+1} {m.group(2)} unbalanced #if ({ifs} vs {endifs} #endif)")
            if (m.group(2) != "body" and ": some View" in lines[i] and seg
                    and "ViewBuilder" not in lines[i] and not own_line_builder
                    and re.match(r"(if|switch|for)\\b", seg[0].strip())
                    and not any(re.match(r"\\s+return\\b", x) for x in lines[i:j])):
                findings.append(f"{path.relative_to(root)}:{i+1} {m.group(2)} result-builder-only first statement, no @ViewBuilder/return")
            count = sum(len(re.findall(r"\\." + k + r"\\b", body)) for k in pres)
            if count > 7 and "Views/Mac/" not in str(path) and path.name not in ("SongListView.swift", "LibraryInsightCard.swift"):  # SongList already P15-partitioned; InsightCard uses nested transparent host
                findings.append(f"{path.relative_to(root)}:{i+1} {m.group(2)} chains {count} presentation modifiers (>7)")
            i = j
    return findings

'''
pf = preflight.read_text(encoding="utf-8")
pf = once(pf, 'def main():', gate + 'def main():')
pf = once(pf, '    findings = swift_localization_errors(root)',
          '    findings = swift_localization_errors(root) + presentation_chain_errors(root)')
pf = pf.replace(".read_text()", '.read_text(encoding="utf-8")')
if not pf.startswith("# -*- coding"):
    pf = "# -*- coding: utf-8 -*-\n" + pf
installer.write_text(code, encoding="utf-8")
tests.write_text(suite, encoding="utf-8")
preflight.write_text(pf, encoding="utf-8")
