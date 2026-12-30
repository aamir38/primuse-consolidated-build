# -*- coding: utf-8 -*-
"""P15: prepare exact reversible edits from the verified upstream checkout."""
from pathlib import Path
from hashlib import sha256
import sys

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
build = root / 'build-ios.sh'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Unexpected source near ' + old[:65])
    return s.replace(old, new, 1)

def verified(path, digest):
    data = (checkout / path).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Upstream changed: ' + path)
    return data.decode("utf-8")

song = 'Primuse/Views/Library/SongListView.swift'
audio = 'Primuse/Services/Audio/AudioSessionManager.swift'
ambient = 'Primuse/Services/Audio/AmbientSoundMixer.swift'
pins = {
    song: '62de77842ac3ac051e5c793509350b0239e130c200c1ac2694c13eaee6d63949',
    audio: '11c221d863ecdffdd1e00c89ff2138c37edcdabc7a8402b60f571f08226e7c06',
    ambient: 'f830d5633a4ef253dca6c716512ad2c30b4db4644a66280d7a9ff6a9406e8eae',
}
sources = {k: verified(k, v) for k, v in pins.items()}
pairs = {p: [] for p in pins}

# Extract only at modifier boundaries. Preserve order and view identity.
s = sources[song]
first = s.index('struct SongListView: View {')
last = s.index('    private var observedContent: some View {', first)
old = s[first:last]
new = once(old, '    var body: some View {\n        observedContent',
           '    private var sortedSongContent: some View {\n        observedContent')
for anchor, name, prev in [
    ('.onChange(of: browseMode)', 'filteredSongContent', 'sortedSongContent'),
    ('.onChange(of: folderCache.revision)', 'updatedSongContent', 'filteredSongContent'),
    ('.background {\n                SongSelectionActivationObserver', 'body', 'updatedSongContent'),
]:
    marker = '            ' + anchor
    decl = 'var body' if name == 'body' else 'private var ' + name
    new = once(new, marker, '    }\n    ' + decl + ': some View {\n        ' + prev + '\n' + marker)
# Keep the upstream size budget by consuming only blank lines before the body.
prefix, rest = new.split('    private var sortedSongContent:', 1)
prefix = prefix.replace('\n\n', '\n', 9)
new = prefix + '    private var sortedSongContent:' + rest
if len(new.splitlines()) > len(old.splitlines()):
    raise ValueError('SongListView size budget')
pairs[song].append((old, new))

# Use the full original conditional when supported. Otherwise use the original
# pre-27 implementation, including interruption reason and resume options.
for path in (audio, ambient):
    s = sources[path]
    lines = s.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.strip() != 'if #available(iOS 27.0, *) {':
            continue
        indent = line[:line.index('if')]
        j = lines.index(indent + '}\n', i+1)
        old = ''.join(lines[i:j+1])
        new = indent + '#if PRIMUSE_AUDIO_INTERRUPTION_API\n' + old
        if path == audio:
            mid = lines.index(indent + '} else {\n', i+1, j)
            new += indent + '#else\n' + ''.join(l[4:] for l in lines[mid+1:j])
        new += indent + '#endif\n'
        pairs[path].append((old,new))
    if len(pairs[path]) != 2:
        raise ValueError(path)

# Same view builder and actions for all five overflow sites. New SDKs use
# SwiftUI's own implementation. Older SDKs already use standard horizontal bars.
fallback = """
#if os(iOS) && !PRIMUSE_NATIVE_OVERFLOW
@MainActor
struct ToolbarOverflowMenu<Items: View>: ToolbarContent {
    private let items: Items
    init(@ViewBuilder content: () -> Items) { items = content() }
    var body: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Menu { items } label: {
                Image(systemName: "ellipsis")
            }
            .accessibilityLabel(Text(String(localized: "a11y_more_actions")))
        }
    }
}
#endif
"""
extra = 'P15_PAIRS = {}\n'
for path in pins:
    extra += f'HASHES[Path({path!r})] = {pins[path]!r}\nP15_PAIRS[Path({path!r})] = {pairs[path]!r}\n'
extra += 'P15_FALLBACK = ' + repr(fallback) + '\n'
code = once(installer.read_text(encoding="utf-8"), 'def edits():\n    return {P14_ALERT:',
    extra + 'def edits():\n    return {**P15_PAIRS, P14_ALERT:')
code = once(code, 'VERTICAL_BAR: [(VERTICAL_BAR_OLD, VERTICAL_BAR_NEW)]',
    'VERTICAL_BAR: [(VERTICAL_BAR_OLD, VERTICAL_BAR_NEW), ("import SwiftUI\\nimport PrimuseKit", "import SwiftUI\\nimport PrimuseKit" + P15_FALLBACK)]')

probes = """
cat > "$probe_dir/overflow.swift" <<'SWIFT'
import SwiftUI
@available(iOS 27.0, *)
@MainActor @ToolbarContentBuilder
func probeOverflow() -> some ToolbarContent {
    ToolbarOverflowMenu { Button("Check") {} }
}
SWIFT
cat > "$probe_dir/interruptions.swift" <<'SWIFT'
import AVFoundation
@available(iOS 27.0, *)
func probeAudio(_ a: AVAudioSession.DeactivationContext, _ b: AVAudioSession.ResumptionContext) {
    _ = AVAudioSession.didBecomeInactiveNotification
    _ = AVAudioSession.resumptionRecommendationNotification
    _ = AVAudioSession.deactivationContextKey
    _ = AVAudioSession.resumptionContextKey
    _ = a.source == .system
    _ = a.interruptionContext?.reason.rawValue
    _ = b.recommendation == .shouldResume
}
SWIFT
probe_feature PRIMUSE_NATIVE_OVERFLOW "$probe_dir/overflow.swift"
probe_feature PRIMUSE_AUDIO_INTERRUPTION_API "$probe_dir/interruptions.swift"
"""
script = once(build.read_text(encoding="utf-8"), 'video_flags=(', probes + 'video_flags=(')
suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r'''
    def test_song_list_preserves_entire_modifier_chain(self):
        patcher.patch(self.root)
        path = Path('Primuse/Views/Library/SongListView.swift')
        before = self.original[path].decode("utf-8")
        after = (self.root/path).read_text(encoding="utf-8")
        normalized = after.replace("private var sortedSongContent: some View", "var body: some View")
        for declaration, base in [("private var filteredSongContent","sortedSongContent"),
                                  ("private var updatedSongContent","filteredSongContent"),
                                  ("var body","updatedSongContent")]:
            split = "    }\n    " + declaration + ": some View {\n        " + base + "\n"
            self.assertEqual(normalized.count(split),1)
            normalized = normalized.replace(split,"")
        self.assertEqual(list(filter(bool, normalized.splitlines())),list(filter(bool, before.splitlines())))

    def test_overflow_and_interruptions(self):
        patcher.patch(self.root)
        shared = (self.root/patcher.VERTICAL_BAR).read_text(encoding="utf-8")
        self.assertIn("!PRIMUSE_NATIVE_OVERFLOW",shared)
        self.assertIn("Menu { items }",shared)
        for path, pairs in patcher.P15_PAIRS.items():
            if "Audio" not in path.parts: continue
            text = (self.root/path).read_text(encoding="utf-8")
            self.assertEqual(text.count("#if PRIMUSE_AUDIO_INTERRUPTION_API"),2)
            for old,new in pairs:
                self.assertIn(old,new)
                self.assertIn(new,text)
            self.assertIn("AVAudioSession.interruptionNotification",text)
            self.assertIn("options.contains(.shouldResume)",text)

if __name__ == "__main__":''')
installer.write_text(code, encoding="utf-8")
tests.write_text(suite, encoding="utf-8")
build.write_text(script, encoding="utf-8")
