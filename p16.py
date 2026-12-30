# -*- coding: utf-8 -*-
"""Partition the three longest remaining chains of view event handlers."""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'
build = root / 'build-ios.sh'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

extra = 'P16_PAIRS = {}\nP16_SPLITS = {}\n'
def split_view(file, digest, line, decl, cuts):
    global extra
    rel = 'Primuse/Views/' + file + '.swift'
    raw = (checkout / rel).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Pin mismatch: ' + rel)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    i = line - 1
    if lines[i].strip() != decl + ': some View {':
        raise ValueError(rel)
    end = lines.index('    }\n',i) + 1
    # Trade only blank lines between declarations for the helper boundaries.
    blanks = [k for k in range(1,i) if lines[k]=='\n' and lines[k-1]=='    }\n'][-3*len(cuts):]
    if len(blanks)!=3*len(cuts) or '"""' in ''.join(lines[blanks[0]:i]):
        raise ValueError('Cannot preserve line budget')
    start = blanks[0]-1
    old = ''.join(lines[start:end])
    head = ''.join(lines[k] for k in range(start,i) if k not in blanks)
    body = ''.join(lines[i:end])
    signature = '    private var ' + cuts[0][0] + ': some View {\n'
    new = signature + body[len(lines[i]):]
    splits = []
    for k,(name,anchor) in enumerate(cuts):
        nxt = 'private var ' + cuts[k+1][0] if k+1<len(cuts) else decl
        seam = '    }\n    ' + nxt + ': some View {\n        ' + name + '\n'
        marker = '        ' + anchor
        new = once(new,marker,seam+marker)
        splits.append(seam)
    new = head + new
    if len(old.splitlines()) != len(new.splitlines()):
        raise ValueError('Unexpected line count')
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP16_PAIRS[Path({rel!r})] = [({old!r},{new!r})]\n'
    extra += f'P16_SPLITS[Path({rel!r})] = { (signature,lines[i],splits)!r}\n'

split_view('Sources/AddSourceView','d02b236a6b10a400bcf5516736b967bf1462b73b7142b04132b64274a295c976',300,'var body',[
    ('sourceTransportContent','.onChange(of: detectedFnConnectGatewayID)'),
    ('sourceCredentialContent','.alert(\n            mediaServerCreationTransaction.failure'),
    ('sourceFailureContent','.sheet(item: $pendingGatewayTwoFactor)')])
split_view('Search/SearchView','2ed3a9d1a799e5f24defe7a7c78ba46949067bb44f3a3edc2976dda3b9965fc9',1285,'var body',[
    ('searchLandingContent','.onChange(of: radioStore.artworkRevision)'),
    ('searchHistoryContent','.onChange(of: scope)'),
    ('searchProviderContent','.sheet(item: $folderToAddToPlaylist)')])
split_view('ContentView','6fe456563e64ab69508688c9e8a35d86e960928222f4d08203c993e6f61bfe44',1892,'private var mainContent',[
    ('rootLayoutContent','.modifier(IOSKeyboardSceneBridge('),
    ('rootFeedbackContent','.onChange(of: player.hasCurrentSong)'),
    ('rootNavigationContent','.fullScreenCover(isPresented: $showInitialOnboarding)')])

code = once(installer.read_text(encoding="utf-8"), 'def edits():\n    return {**P15_PAIRS,',
    extra+'def edits():\n    return {**P15_PAIRS, **P16_PAIRS,')
code = once(code, 'SEARCH: [(OLD, NEW)]', 'SEARCH: P16_PAIRS[SEARCH] + [(OLD, NEW)]')
suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r'''
    def test_p16_exact_handler_roundtrip(self):
        patcher.patch(self.root)
        for path,(signature,original,seams) in patcher.P16_SPLITS.items():
            actual = (self.root/path).read_text(encoding="utf-8")
            if path == patcher.SEARCH:
                self.assertIn(patcher.NEW,actual)
                actual = actual.replace(patcher.NEW,patcher.OLD,1)
            for seam in seams:
                self.assertEqual(actual.count(seam),1)
                actual = actual.replace(seam,'')
            self.assertEqual(actual.count(signature),1)
            actual = actual.replace(signature,original)
            self.assertEqual([l for l in actual.splitlines() if l],
                             [l for l in self.original[path].decode("utf-8").splitlines() if l])

if __name__ == "__main__":''')
# Ask the Swift driver to report independent errors when it supports the flag.
script = once(build.read_text(encoding="utf-8"),'video_flags=("OTHER_SWIFT_FLAGS=',r"""
driver_help="$(xcrun swiftc -help-hidden 2>&1 || true)"
driver_flags=""
if [[ "$driver_help" == *"-continue-building-after-errors"* ]]; then
  driver_flags=" -continue-building-after-errors"
fi
""" + 'video_flags=("OTHER_SWIFT_FLAGS=')
script = once(script, '$(inherited)$swift_defines"', '$(inherited)$swift_defines$driver_flags"')
installer.write_text(code, encoding="utf-8")
tests.write_text(suite, encoding="utf-8")
build.write_text(script, encoding="utf-8")
