# -*- coding: utf-8 -*-
"""P36: DLNA GENA subscribe response must declare Connection: close
(CircleCI #54 test-0 job 201 on f00acf3: exactly one red,
DLNAReceiverPlaybackTests.testSubscriptionCanRenewAfterCallbackConnectionDrops,
thrown URLError -1005 network connection lost on
http://127.0.0.1:<port>/event/AVTransport, 0.071s).

sendSubscribeResponse is the only one-shot HTTP response in the tree
that closes its NWConnection (cancel in the contentProcessed
completion) without telling the client: sendXML, sendSOAPError,
sendStatus, the media respondStatus/buildMediaHeader/empty-file
responses in this same file, PhoneRelayServer, OAuthLoopbackReceiver
and WiFiTransferServer all send Connection: close. Without it a
URLSession client pools the socket the server has already cancelled,
and the next request on that session (GENA renewal, then unsubscribe,
then the expired-SID check in the test; a real control point renewing
its subscription in production) can be dispatched onto the dead
pooled connection and fail with -1005 instead of opening a fresh one.
That is a production protocol bug, not a test flake to retry around:
the server never supported keep-alive on this path, it just never
said so. Adding the header preserves behaviour exactly (one request
per connection, as today) and makes the close explicit so clients
reconnect. Whole-tree audit: every other HTTP response builder
already carries Connection: close; this was the sole omission.
Cumulative pairs (spread override): this file carries its full P29
pair list plus this header pair. No feature/test cuts, no weakened
assertions.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'Primuse/Services/DLNA/DLNARendererService.swift': ('600f993f6fe3c11d4d4dab0f14218d39898d697cbd9bad2dc1d5d3d573e63078', [('    let session: URLSession\n', '    let session: SourceRequestSession\n'), ('        self.session = URLSession(configuration: config)\n', '        self.session = SourceRequestSession(URLSession(configuration: config))\n'), ('        let (data, response) = try await session.data(for: req)\n', '        let (data, response) = try await session.withSession { [req] in try await $0.data(for: req) }\n'), ('        TIMEOUT: Second-\\(timeoutSeconds)\\r\n        Content-Length: 0\\r\n', '        TIMEOUT: Second-\\(timeoutSeconds)\\r\n        Content-Length: 0\\r\n        Connection: close\\r\n')])}

extra = 'P36_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP36_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, **P34_PAIRS, **P35_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P36_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p36_dlna_subscribe_connection_close(self):
        patcher.patch(self.root)
        for rel in patcher.P36_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        self.assertEqual(len(patcher.P36_PAIRS), 1)
        dlna = (self.root / 'Primuse/Services/DLNA/DLNARendererService.swift').read_text(encoding="utf-8")
        # The GENA subscribe response now declares the close the server
        # always performed, between Content-Length and the blank line.
        self.assertIn('TIMEOUT: Second-', dlna)
        sub = dlna[dlna.index('func sendSubscribeResponse'):]
        sub = sub[:sub.index('withCheckedContinuation')]
        self.assertIn('Content-Length: 0', sub)
        self.assertIn('Connection: close', sub)
        self.assertLess(sub.index('Content-Length: 0'), sub.index('Connection: close'))
        # P29 cumulative pairs still applied (session gate), not dropped
        # by the spread override.
        self.assertIn('let session: SourceRequestSession', dlna)
        self.assertIn('session.withSession', dlna)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
