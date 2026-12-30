# -*- coding: utf-8 -*-
"""P18: activate the audio session before creating ambient-mixer voices.

Codemagic build #2 (2026-12-30): AmbientSoundMixerTests
testMixesSeveralLocalFilesLoopingWithIndependentVolumes failed --
"mixer should start" / voices count 0 -- i.e. makeVoice
(AVAudioPlayer(contentsOf:)) threw, so no channel was ever added.
Root cause in AmbientSoundMixer: add(_:) and play(_:songs:) created
voices via makeVoice BEFORE startPlayback() activated the audio
session. On a cold start (session not yet active -- exactly the state
after the preceding AdaptiveTransitionTests RPC deadlock poisoned
simulator audio, and equally possible on first ambient add in the
real app) player creation can fail. Fix ordering only:

- activateSessionBeforeCreatingVoices() runs before the first
  makeVoice in add/play, unless already playing (session already
  active; preserves the existing no-re-activation behaviour/count)
  or interrupted (voices stay silent until interruption ends /
  user resumes, as before).
- The activation result is cached in pendingSessionActivation and
  consumed by startPlayback(), so activation is attempted exactly
  once per start -- existing activation-count semantics preserved,
  including: activation failure still adds the channel silently,
  leaves the primary player untouched, and a later resume()
  re-activates.
- Stale pending results are cleared on voice-creation failure,
  cancelled/none-available mix loads, and clearChannels().
- AmbientSoundFileVoice now checks prepareToPlay()'s result and
  throws a descriptive error instead of silently keeping an
  unprepared player; makeVoice errors are logged with the full
  error (domain/code), not only localizedDescription.

No functionality removed; AmbientSoundMixerTests unchanged (the
real-file test caught a genuine ordering bug; not weakened).
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

REL = 'Primuse/Services/Audio/AmbientSoundMixer.swift'
# Pristine pinned-upstream digest (p15 already pins/edits this file for the
# iOS 27 interruption API gating; p18 anchors are in regions p15 does not
# touch, and the checkout handed to p18 is pristine, as with p15-p17).
DIGEST = 'f830d5633a4ef253dca6c716512ad2c30b4db4644a66280d7a9ff6a9406e8eae'

PAIRS = [
    # Pending activation result storage (nil = not attempted for this start).
    (
        '    @ObservationIgnored private var isInterrupted = false\n',
        '    @ObservationIgnored private var isInterrupted = false\n'
        '    /// 本次起播前已尝试激活会话的结果(nil=还没尝试):建播放器前先激活,`startPlayback` 消费它,不重复激活。\n'
        '    @ObservationIgnored private var pendingSessionActivation: Bool?\n',
    ),
    # add(_:): activate before makeVoice; clear stale pending + log full error on failure.
    (
        '            voice = try makeVoice(url)\n'
        '        } catch {\n'
        '            plog("Ambient mixer could not open a local sound: \\(error.localizedDescription)")\n',
        '            activateSessionBeforeCreatingVoices()\n'
        '            voice = try makeVoice(url)\n'
        '        } catch {\n'
        '            pendingSessionActivation = nil\n'
        '            plog("Ambient mixer could not open a local sound: \\(error)")\n',
    ),
    # play(_:songs:): cancelled load clears any pending activation.
    (
        '            guard !isClosed, mixLoadToken == token else { return .cancelled }\n',
        '            guard !isClosed, mixLoadToken == token else {\n'
        '                pendingSessionActivation = nil\n'
        '                return .cancelled\n'
        '            }\n',
    ),
    # play(_:songs:): activate before first makeVoice; log full error.
    (
        '            do {\n'
        '                let voice = try makeVoice(url)\n'
        '                prepared.append((song: song, voice: voice, volume: track.volume))\n'
        '            } catch {\n'
        '                plog("Ambient mixer could not open a sound of a saved mix: \\(error.localizedDescription)")\n',
        '            do {\n'
        '                activateSessionBeforeCreatingVoices()\n'
        '                let voice = try makeVoice(url)\n'
        '                prepared.append((song: song, voice: voice, volume: track.volume))\n'
        '            } catch {\n'
        '                plog("Ambient mixer could not open a sound of a saved mix: \\(error)")\n',
    ),
    # play(_:songs:): nothing playable clears pending activation.
    (
        '        guard !prepared.isEmpty else { return .noneAvailable }\n',
        '        guard !prepared.isEmpty else {\n'
        '            pendingSessionActivation = nil\n'
        '            return .noneAvailable\n'
        '        }\n',
    ),
    # clearChannels(): no stale pending activation survives a stop/clear.
    (
        '        loadedMixID = nil\n'
        '        isPlaying = false\n'
        '        resumesAfterInterruption = false\n'
        '    }\n'
        '\n'
        '    @discardableResult\n'
        '    private func startPlayback() -> Bool {\n',
        '        loadedMixID = nil\n'
        '        isPlaying = false\n'
        '        resumesAfterInterruption = false\n'
        '        pendingSessionActivation = nil\n'
        '    }\n'
        '\n'
        '    /// 建播放器之前先激活会话:冷启动时会话未激活就建 `AVAudioPlayer` 可能直接失败,整路加不进来。\n'
        '    /// 已在出声时会话必然已激活,不重复请;中断期间不激活(先静默,等中断结束或用户点播放)。\n'
        '    /// 结果记进 `pendingSessionActivation`,由 `startPlayback` 消费,一次起播只激活一次;\n'
        '    /// 激活失败也不拦着建路:照旧加进混音但不出声,主播放器不动,之后 `resume()` 再激活。\n'
        '    private func activateSessionBeforeCreatingVoices() {\n'
        '        guard !isClosed, !isInterrupted, !isPlaying, pendingSessionActivation == nil else { return }\n'
        '        pendingSessionActivation = activateSession()\n'
        '    }\n'
        '\n'
        '    @discardableResult\n'
        '    private func startPlayback() -> Bool {\n',
    ),
    # startPlayback(): consume the pre-creation activation result exactly once.
    (
        '        guard !isClosed, !channels.isEmpty else { return false }\n'
        '        if !isPlaying {\n'
        '            guard activateSession() else { return false }\n'
        '        }\n',
        '        guard !isClosed, !channels.isEmpty else { return false }\n'
        '        if !isPlaying {\n'
        '            let activated = pendingSessionActivation ?? activateSession()\n'
        '            pendingSessionActivation = nil\n'
        '            guard activated else { return false }\n'
        '        }\n',
    ),
    # AmbientSoundFileVoice: prepareToPlay() result checked, descriptive throw.
    (
        '        let player = try AVAudioPlayer(contentsOf: url)\n'
        '        player.numberOfLoops = -1\n'
        '        player.prepareToPlay()\n'
        '        self.player = player\n',
        '        let player = try AVAudioPlayer(contentsOf: url)\n'
        '        player.numberOfLoops = -1\n'
        '        guard player.prepareToPlay() else {\n'
        '            throw NSError(\n'
        '                domain: "AmbientSoundFileVoice", code: 1,\n'
        '                userInfo: [NSLocalizedDescriptionKey: "prepareToPlay failed for \\(url.lastPathComponent)"]\n'
        '            )\n'
        '        }\n'
        '        self.player = player\n',
    ),
]

raw = (checkout / REL).read_bytes()
if sha256(raw).hexdigest() != DIGEST:
    raise ValueError('Pin mismatch: ' + REL)
text = raw.decode("utf-8")
for old, new in PAIRS:
    if text.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor: ' + old[:70])
    text = text.replace(old, new, 1)

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

extra = (
    'P18_PAIRS = {}\n'
    f'HASHES[Path({REL!r})] = {DIGEST!r}\n'
    f'P18_PAIRS.setdefault(Path({REL!r}), []).extend({PAIRS!r})\n'
)
# Merge with p15's pairs for the same file instead of overwriting them.
code = once(installer.read_text(encoding="utf-8"), 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS,',
            extra + 'def edits():\n    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, '
                    f'Path({REL!r}): P15_PAIRS[Path({REL!r})] + P18_PAIRS[Path({REL!r})],')

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r'''
    def test_p18_mixer_activates_session_before_creating_voices(self):
        # Codemagic build #2: voices were created before session
        # activation, so cold-start AVAudioPlayer creation could throw
        # and no channel was added. Activation must precede makeVoice
        # in both add and play, be skipped while interrupted/already
        # playing, and be consumed exactly once by startPlayback.
        patcher.patch(self.root)
        text = (self.root / 'Primuse/Services/Audio/AmbientSoundMixer.swift').read_text(encoding="utf-8")
        self.assertEqual(text.count('activateSessionBeforeCreatingVoices()\n'), 2)
        for marker in ('voice = try makeVoice(url)', 'let voice = try makeVoice(url)'):
            voice_at = text.index(marker)
            self.assertLess(text.rindex('activateSessionBeforeCreatingVoices()', 0, voice_at), voice_at)
        self.assertIn('guard !isClosed, !isInterrupted, !isPlaying, pendingSessionActivation == nil else { return }', text)
        self.assertIn('pendingSessionActivation = activateSession()', text)
        self.assertIn('let activated = pendingSessionActivation ?? activateSession()', text)
        self.assertIn('guard player.prepareToPlay() else {', text)
        self.assertNotIn('player.prepareToPlay()\n        self.player = player', text)
        # Full makeVoice error logged, not only localizedDescription.
        self.assertIn('plog("Ambient mixer could not open a local sound: \\(error)")', text)
        self.assertIn('plog("Ambient mixer could not open a sound of a saved mix: \\(error)")', text)
        # The Swift test that caught this is not weakened or edited.
        self.assertNotIn('AmbientSoundMixerTests', str(patcher.edits().keys()))

if __name__ == "__main__":''')

installer.write_text(code, encoding="utf-8")
tests.write_text(suite, encoding="utf-8")
