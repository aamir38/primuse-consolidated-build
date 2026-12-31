# -*- coding: utf-8 -*-
"""P44: Buffy N56 test-target compile fix (CircleCI #59 build 215, exit 65).

The Primuse app target now compiles (P43 gate fix holds); the
PrimuseTests target failed on four guard lines in closeCatalog
(MusicLibrary+CatalogTestInspection.swift 496/501/509/513): a
trailing closure inside a guard condition is not legal Swift, so
the else had nothing to attach to. Fix is Buffy's exact N56
prescription: bind each boundedTeardownStage result to a let
(mirrorStopped/indexVerified/archiveSettled/recoverySettled),
then guard that Bool; skipped-after-timeout behaviour unchanged.
Whole-tree scan for the same shape (guard/if/while condition with
trailing closure + else) found only these four sites; the
closingAtTeardown if/else is a plain Bool. No feature/test cuts,
no weakened assertions. Cumulative pristine->final pairs, 1 file.
Buffy N56: P44 four rewrites, nothing else, then ONE probe
shards 0+4+5.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/Support/MusicLibrary+CatalogTestInspection.swift': ('8211a81cd2e4d875dc91c66dcad03aad8069e3663e258f7e0c45ce536c5fc7dd', [('    func closingAtTeardown(_ library: MusicLibrary, file: StaticString = #filePath, line: UInt = #line) -> MusicLibrary {\n        addTeardownBlock { @MainActor in\n            await library.waitForPendingIndex()\n            XCTAssertEqual(library.catalogHost?.mirror.statistics.failures ?? 0, 0,\n                           "a catalog write failed while the test\'s folder was still there", file: file, line: line)\n            await stopAndClose(library)\n', '    func closingAtTeardown(_ library: MusicLibrary, stageSeconds: Double = 60,\n                           file: StaticString = #filePath, line: UInt = #line) -> MusicLibrary {\n        addTeardownBlock { @MainActor in\n            let indexDrained = await boundedTeardownStage("closingAtTeardown.waitForPendingIndex", seconds: stageSeconds) { await library.waitForPendingIndex() }\n            // N50: on a waitForPendingIndex timeout the stage above has\n            // already XCTFailed the test, and the mirror failure count is\n            // not yet final (writes may still land), so do not assert it\n            // then: a second, misleading failure would bury the timeout.\n            // When the index drained, the count is asserted exactly as\n            // before.\n            if indexDrained {\n                XCTAssertEqual(library.catalogHost?.mirror.statistics.failures ?? 0, 0,\n                               "a catalog write failed while the test\'s folder was still there", file: file, line: line)\n            } else {\n                print("[teardown] stage=closingAtTeardown.mirrorFailures skipped-after-timeout")\n            }\n            await stopAndClose(library, stageSeconds: stageSeconds)\n'), ('                await backfill.waitUntilIdle()\n                while let walk = backfill.oneTimeRepairs.walk { await walk.value }\n            }\n            let result = await XCTWaiter.fulfillment(of: [released], timeout: 120)\n            XCTAssertEqual(result, .completed, "something still holds the tag reader after it was stopped, and with it an open catalog file",\n', '                await boundedTeardownStage("stoppingAtTeardown.waitUntilIdle", seconds: 60) { await backfill.waitUntilIdle() }\n                // N50: this walk await was unbounded - a parked walk burned\n                // the whole test watchdog and named nothing. Bound it like\n                // the stage above (60s, XCTFail on timeout). Weak capture:\n                // if the stage times out and is abandoned, the wrapper task\n                // must not keep the backfill (and with it `maintenance`)\n                // alive into the release wait below; while the stage runs,\n                // the strong `backfill` above keeps it alive as before.\n                await boundedTeardownStage("stoppingAtTeardown.oneTimeRepairsWalk", seconds: 60) { [weak backfill] in\n                    while let walk = backfill?.oneTimeRepairs.walk { await walk.value }\n                }\n            }\n            // N50: name the release wait as a bounded stage too. The\n            // XCTWaiter keeps its own 120s timeout and the assertion below\n            // is unchanged; the 125s outer bound only fires if the waiter\n            // itself never returns, so it cannot pre-empt the 120s verdict.\n            let resultBox = TeardownWaiterResultBox()\n            await boundedTeardownStage("stoppingAtTeardown.maintenanceRelease", seconds: 125) {\n                resultBox.result = await XCTWaiter.fulfillment(of: [released], timeout: 120)\n            }\n            XCTAssertEqual(resultBox.result, .completed, "something still holds the tag reader after it was mirrorStopped, and with it an open catalog file",\n'), ('@MainActor\nprivate func stopAndClose(_ library: MusicLibrary) async {\n    await library.waitForPendingIndex()\n    #if DEBUG\n    await library.waitForCatalogFollowForTesting()\n    #else\n    await library.waitForCatalogMirror()\n    #endif\n    await closeCatalog(of: library)\n', '/// Bound one teardown wait (Buffy N47): a parked continuation in\n/// teardown burned the full 300s watchdog on #55 shard 5 and named\n/// nothing. Each stage logs start/done, and on timeout logs the\n/// stage and fails the test (assertions are strengthened, not\n/// weakened). Returns true only when the work actually finished:\n/// callers must not close a catalog under work that timed out and\n/// may ignore cancellation (Buffy N48). Shared-helper stages get\n/// 60s so a slow runner cannot turn a green large-library test red;\n/// the one-song hero path passes 15s explicitly.\n@MainActor\nprivate final class TeardownStageBox { var finished = false }\n@MainActor\nprivate final class TeardownWaiterResultBox { var result: XCTWaiter.Result? }\n@MainActor\n@discardableResult\nfunc boundedTeardownStage(_ label: String, seconds: Double = 60,\n                          _ work: @escaping @MainActor () async -> Void) async -> Bool {\n    print("[teardown] stage=\\(label) start")\n    let box = TeardownStageBox()\n    let task = Task { @MainActor in await work(); box.finished = true }\n    let deadline = Date().addingTimeInterval(seconds)\n    while !box.finished, Date() < deadline {\n        try? await Task.sleep(for: .milliseconds(20))\n    }\n    if box.finished {\n        print("[teardown] stage=\\(label) done")\n        return true\n    }\n    task.cancel()\n    print("[teardown] stage=\\(label) TIMEOUT after \\(seconds)s - continuing")\n    XCTFail("teardown stage \\(label) did not finish within \\(seconds)s")\n    return false\n}\n\n@MainActor\nprivate func stopAndClose(_ library: MusicLibrary, stageSeconds: Double = 60) async {\n    await boundedTeardownStage("stopAndClose.waitForPendingIndex", seconds: stageSeconds) { await library.waitForPendingIndex() }\n    #if DEBUG\n    await boundedTeardownStage("stopAndClose.waitForCatalogFollowForTesting", seconds: stageSeconds) { await library.waitForCatalogFollowForTesting() }\n    #else\n    await boundedTeardownStage("stopAndClose.waitForCatalogMirror", seconds: stageSeconds) { await library.waitForCatalogMirror() }\n    #endif\n    await closeCatalog(of: library, stageSeconds: stageSeconds)\n'), ('func closeCatalog(of library: MusicLibrary) async {\n    await library.stopCatalogMirror()\n    guard let mirror = library.catalogHost?.mirror else { return }\n    await mirror.waitForLocalizedIndexVerificationForTesting()\n', 'func closeCatalog(of library: MusicLibrary, stageSeconds: Double = 60) async {\n    let mirrorStopped = await boundedTeardownStage("closeCatalog.stopCatalogMirror", seconds: stageSeconds) { await library.stopCatalogMirror() }\n    guard mirrorStopped else {\n        print("[teardown] stage=closeCatalog.skipped-after-timeout")\n        return\n    }\n    guard let mirror = library.catalogHost?.mirror else { return }\n    let indexVerified = await boundedTeardownStage("closeCatalog.waitForLocalizedIndexVerification", seconds: stageSeconds) { await mirror.waitForLocalizedIndexVerificationForTesting() }\n    guard indexVerified else {\n        print("[teardown] stage=closeCatalog.skipped-after-timeout")\n        return\n    }\n'), ('    await history.archiveClassificationTask?.value\n    await history.waitForClassificationRecovery()\n    catalog?.close()\n', '    let archiveSettled = await boundedTeardownStage("closeCatalog.archiveClassificationTask", seconds: stageSeconds) { await history.archiveClassificationTask?.value }\n    guard archiveSettled else {\n        print("[teardown] stage=closeCatalog.skipped-after-timeout")\n        return\n    }\n    let recoverySettled = await boundedTeardownStage("closeCatalog.waitForClassificationRecovery", seconds: stageSeconds) { await history.waitForClassificationRecovery() }\n    guard recoverySettled else {\n        print("[teardown] stage=closeCatalog.skipped-after-timeout")\n        return\n    }\n    catalog?.close()\n    print("[teardown] stage=closeCatalog.catalogClose done")\n')])}

extra = 'P44_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP44_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, **P31_PAIRS, **P32_PAIRS, **P33_PAIRS, **P34_PAIRS, **P35_PAIRS, **P36_PAIRS, **P37_PAIRS, **P38_PAIRS, **P39_PAIRS, **P40_PAIRS, **P41_PAIRS, **P42_PAIRS, **P43_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P44_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', """
    def test_p44_n56_guard_trailing_closure(self):
        patcher.patch(self.root)
        self.assertEqual(len(patcher.P44_PAIRS), 1)
        ct = (self.root / 'PrimuseTests/Support/MusicLibrary+CatalogTestInspection.swift').read_text(encoding="utf-8")
        self.assertNotIn('guard await boundedTeardownStage', ct)
        for name in ('mirrorStopped', 'indexVerified', 'archiveSettled', 'recoverySettled'):
            self.assertIn('let ' + name + ' = await boundedTeardownStage(', ct)
            self.assertIn('guard ' + name + ' else {', ct)
        self.assertEqual(ct.count('closeCatalog.skipped-after-timeout'), 4)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
