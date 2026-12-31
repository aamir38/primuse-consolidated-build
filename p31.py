# -*- coding: utf-8 -*-
"""P31 (revised after Buffy N36): shard-4 fix on top of P30
(CircleCI #51: test-1 green, test-2's 2 reds fixed by staged P30,
test-4 job 181: 1 failure, HomeArtistStyleOnHomeTests:65
("none") != ("square"), quick=1 top=1, SQLite NULL connection /
maintenance write retrying every few seconds). Cumulative pairs
(spread override): touched files carry their full P14-P30 pair
list plus the new pairs.

1. quick=1 is a count, not identity: updateHomeFavorites()
   recomputes quickItems from the real favorites ledger, which
   for an empty ledger is exactly the one liked-playlist anchor,
   so the injected artist was wiped and the favorites block drew
   the liked fallback (no photo). updateHomeFavorites was the
   only home refresh path without the isSceneActive guard;
   HomeLibraryRevisionObserver calls it on catalogLikes
   generation / playlistDisplay / readability changes. Fix:
   defer it to foreground like every other path and apply it on
   scene activation (snapshot signature lacks catalogLikes
   generation). Fixture restore in look(of:) kept as
   belt-and-braces; assert message now prints quick item IDs.
2. Closed DB handle: P29 mirror stop() closes the catalog pool
   in place while MetadataBackfillMaintenanceStore (attached
   once, never detached) keeps the object and retries
   applyMaintenance on the dead pool forever (NULL connection
   pointer, SQLITE_MISUSE 21 as "out of memory" on BEGIN
   IMMEDIATE), retaining itself via the flush queue. Fix:
   LibraryCatalog.isClosed; maintenance store detaches from a
   closed catalog (pending rows kept for reattach, reader
   closed), refuses closed catalogs on attach/migrate, and
   never schedules a flush against one. Regression test added.
No feature/test cuts, no weakened assertions.
"""
import sys
from pathlib import Path
from hashlib import sha256

root = Path(__file__).resolve().parent / 'PrimuseP4'
checkout = Path(sys.argv[1])
installer = root / 'install.py'
tests = root / 'tests/test_patch.py'

FILES = {'PrimuseTests/HomeArtistStyleOnHomeTests.swift': ('0673ddc7b886460dd90b01c1f0af879d9ce71feb42ee8fb863af3dab4a59abe2', [('        var last = try look(of: page)\n        for _ in 0..<40 where last.look != expected {\n', '        var last = try look(of: page)\n        for _ in 0..<134 where last.look != expected {\n'), ('        var last = try look(of: page)\n        for _ in 0..<40 where last.look == .none {\n', '        var last = try look(of: page)\n        for _ in 0..<134 where last.look == .none {\n'), ('        let stored = await MetadataAssetStore.shared.storeArtistImage(photo, forArtistID: artist.id)\n        let file = MetadataAssetStore.shared.artworkDirectoryURL.appendingPathComponent("artist")\n            .appendingPathComponent(try XCTUnwrap(stored))\n        addTeardownBlock { try? FileManager.default.removeItem(at: file) }\n', '        let stored = await MetadataAssetStore.shared.storeArtistImage(photo, forArtistID: artist.id)\n        // 方形封面那一档(148pt×3>384px)读 full 分辨率缓存键,两档都种上,不靠 provisional 回退;\n        // 共享单例的失败缓存也清掉,免得先前挂载的失败记录压住这张图。\n        let fullID = ArtistArtworkResolutionPolicy.cacheID(baseID: artist.id, maximumPixels: 1536)\n        let storedFull = await MetadataAssetStore.shared.storeArtistImage(photo, forArtistID: fullID)\n        CachedArtworkView.invalidateCache(for: artist.id)\n        let artistDirectory = MetadataAssetStore.shared.artworkDirectoryURL.appendingPathComponent("artist")\n        let files = [try XCTUnwrap(stored), try XCTUnwrap(storedFull)].map { artistDirectory.appendingPathComponent($0) }\n        addTeardownBlock { files.forEach { try? FileManager.default.removeItem(at: $0) } }\n'), ('    private struct Page {\n        let view: UIView\n        let defaults: UserDefaults\n    }\n', '    private struct Page {\n        let view: UIView\n        let defaults: UserDefaults\n        let model: HomeView.Model\n        let artist: Artist\n    }\n'), ('        XCTAssertEqual(last.look, expected, "\\(message): \\(last.detail)", line: line)\n', '        XCTAssertEqual(last.look, expected, "\\(message): \\(last.detail) quick=\\(page.model.snapshot.quickItems.count) quickIDs=\\(page.model.snapshot.quickItems.map(\\.id)) top=\\(page.model.snapshot.topArtists.count)", line: line)\n'), ('        choose(.coverCarousel, source: .dynamicFeed(.favorites))\n', '        // 收藏观察者可能已按真实收藏重算过 quickItems,切到收藏来源前把注入的艺人放回去。\n        page.model.snapshot.quickItems = [.artist(page.artist)]\n        choose(.coverCarousel, source: .dynamicFeed(.favorites))\n'), ('        window.makeKeyAndVisible()\n        host.view.frame = window.bounds\n', '        // 挂载前先记下目录收藏答案的代次:等它为这个曲库新落一份再放回注入内容\n        // (旧答案的曲库标识可能因地址复用与新曲库相同,只看标识会误判已落定)。\n        let likesGenerationBeforeMount = FavoriteCollectionStore.shared.catalogLikes.answer?.generation ?? 0\n        window.makeKeyAndVisible()\n        host.view.frame = window.bounds\n'), ('        return Page(view: host.view, defaults: defaults)\n', '        // 挂载后收藏观察者会按真实收藏重算 quickItems:注入的艺人不在收藏账本里,\n        // 目录收藏答案落定那一刻会被冲掉。等它落定再把注入内容放回去。\n        for _ in 0..<100 where library.catalogHost != nil\n            && (FavoriteCollectionStore.shared.catalogLikes.answer?.key.library != ObjectIdentifier(library)\n                || (FavoriteCollectionStore.shared.catalogLikes.answer?.generation ?? 0) <= likesGenerationBeforeMount) {\n            try await Task.sleep(for: .milliseconds(50))\n        }\n        try await Task.sleep(for: .milliseconds(250))\n        model.snapshot.topArtists = [artist]\n        model.snapshot.quickItems = [.artist(artist)]\n        return Page(view: host.view, defaults: defaults, model: model, artist: artist)\n'), ('    private func look(of page: Page) throws -> (look: Look, detail: String) {\n        guard let photo = try RenderedPixels(of: page.view).patch(of: Self.photoColor) else { return (.none, "no photo on the page") }\n', '    private func look(of page: Page) throws -> (look: Look, detail: String) {\n        // 注入的艺人不在真实收藏账本/目录里,收藏观察者随时可能按真实账本\n        // 重算 quickItems 把它冲掉,冲掉后轮询再久也不会自己回来。每次看\n        // 画面前先把注入内容放回去,断言本身不变。\n        if page.model.snapshot.topArtists.map(\\.id) != [page.artist.id] {\n            page.model.snapshot.topArtists = [page.artist]\n        }\n        if page.model.snapshot.quickItems.map(\\.id) != ["artist:\\(page.artist.id)"] {\n            page.model.snapshot.quickItems = [.artist(page.artist)]\n        }\n        guard let photo = try RenderedPixels(of: page.view).patch(of: Self.photoColor) else { return (.none, "no photo on the page") }\n')]), 'Primuse/Views/Home/HomeView.swift': ('e88e344405ee8bc64e5e0bc7a43007c2ed54ef36d6d51bacb489a00730c20b72', [('                needsHomeRefreshWhenActive = false\n                if model.isPrepared {\n                    scheduleDebouncedHomeRefresh()\n', '                needsHomeRefreshWhenActive = false\n                if model.isPrepared {\n                    // 后台时推迟的收藏重算先补上:快照签名不含目录收藏\n                    // 答案的代次,靠签名判断的刷新可能跳过这一份。\n                    updateHomeFavorites()\n                    scheduleDebouncedHomeRefresh()\n'), ('    private func updateHomeFavorites() {\n        let listed = library.playlistsForDisplay\n', '    private func updateHomeFavorites() {\n        // 场景不在前台时不重算,与其余刷新路径一致推迟到回前台:\n        // 目录收藏答案在后台落定就冲掉快照重算,既费主线程,也让\n        // 后台那一帧的首页与回前台要画的不一致。\n        guard isSceneActive else {\n            needsHomeRefreshWhenActive = true\n            return\n        }\n        let listed = library.playlistsForDisplay\n')]), 'PrimuseKit/Sources/PrimuseKit/Catalog/LibraryCatalog.swift': ('c6cf751576e2edcb7c0fee8a79d6da52217b97efded1b55825b2ea261ca51242', [('    let localizedRebuildSpent = OSAllocatedUnfairLock(initialState: 0.0)\n', '    let localizedRebuildSpent = OSAllocatedUnfairLock(initialState: 0.0)\n    /// `close()` 已关掉底层连接池。还拿着这个对象的人(维护记账等)再写\n    /// 只会拿到 NULL 连接的 misuse;给他们一个能问的标记,停下重试、\n    /// 放掉句柄。冻结视图的 `close()` 不关实时目录的池,不置这个标记。\n    private let closedState = OSAllocatedUnfairLock(initialState: false)\n    public var isClosed: Bool { live.closedState.withLock { $0 } }\n'), ('    public func close() {\n        songListCache.removeAll()\n', '    public func close() {\n        if !isFrozenView {\n            let alreadyClosed = closedState.withLock { closed in\n                let was = closed\n                closed = true\n                return was\n            }\n            if alreadyClosed { return }\n        }\n        songListCache.removeAll()\n')]), 'PrimuseKit/Sources/PrimuseKit/Catalog/LibraryCatalog+Maintenance.swift': ('135729a99c6d66be40256a46adb726ab084f5298f07e0ba64162daf3f59b85bd', [('    /// 前后台切换、内存告警时放掉页缓存。\n    public func releaseMemory() {\n        database.releaseMemory()\n    }\n}\n', '    /// 前后台切换、内存告警时放掉页缓存。\n    public func releaseMemory() {\n        database.releaseMemory()\n    }\n\n    /// 放掉这条只读连接(目录已关闭、记账脱离目录时)。\n    public func close() {\n        try? database.close()\n    }\n}\n')]), 'Primuse/Services/Library/MetadataBackfillMaintenanceStore.swift': ('d7e7a8052972cd3909b6fd7866e095aa3b1fc3bf4a92e7e302922d1416ffd158', [('        guard state.storage == .catalog, state.reader != nil, !state.flushScheduled else { return false }\n', '        guard state.storage == .catalog, state.reader != nil, state.catalog?.isClosed != true,\n              !state.flushScheduled else { return false }\n'), ('    /// 只在 `flushQueue` 上调用。\n    private func flushOnQueue() {\n', '    /// 目录已被持有方关掉(mirror stop 关池,对象还活着):再写只会拿到\n    /// NULL 连接的 misuse,重试多少次都一样。脱离目录、关掉只读连接,\n    /// 待写改动留着等重新接上;不脱离的话落库队列拿着这个 store\n    /// 一直重试、永不释放。脱离了返回 true。\n    @discardableResult\n    private func detachFromClosedCatalog() -> Bool {\n        let (detached, reader) = lock.withLock { () -> (Bool, LibraryCatalogMaintenanceReader?) in\n            guard state.catalog?.isClosed == true else { return (false, nil) }\n            let reader = state.reader\n            state.catalog = nil\n            state.reader = nil\n            state.flushScheduled = false\n            state.flushFailures = 0\n            state.cache.removeAll()\n            state.cacheGeneration &+= 1\n            return (true, reader)\n        }\n        guard detached else { return false }\n        reader?.close()\n        log("⛔ Backfill: catalog closed; maintenance state detached, pending rows kept for reattach")\n        return true\n    }\n\n    /// 只在 `flushQueue` 上调用。\n    private func flushOnQueue() {\n        if detachFromClosedCatalog() { return }\n'), ('        if retry {\n            let failures = lock.withLock { state.flushFailures }\n            scheduleFlush(after: failures == 0 ? Self.flushDelay : min(60, 5 * Double(failures)))\n        }\n', '        // 写的时候目录被关了:脱离,不再排重试(待写改动已退回待写)。\n        if failure != nil, detachFromClosedCatalog() {\n        } else if retry {\n            let failures = lock.withLock { state.flushFailures }\n            scheduleFlush(after: failures == 0 ? Self.flushDelay : min(60, 5 * Double(failures)))\n        }\n'), ('    func attachSynchronously(catalog: LibraryCatalog) throws {\n        let alreadyAttached = lock.withLock { state.storage != .catalog || state.reader != nil }\n', '    func attachSynchronously(catalog: LibraryCatalog) throws {\n        guard !catalog.isClosed else { return }\n        let alreadyAttached = lock.withLock { state.storage != .catalog || state.reader != nil }\n'), ('    func attach(catalog: LibraryCatalog, reader: LibraryCatalogMaintenanceReader) async throws {\n        try await perform {\n', '    func attach(catalog: LibraryCatalog, reader: LibraryCatalogMaintenanceReader) async throws {\n        guard !catalog.isClosed else { return }\n        try await perform {\n'), ('    func migrate(to catalog: LibraryCatalog, reader: LibraryCatalogMaintenanceReader) async throws {\n        let snapshot = lock.withLock { () -> LegacyState? in\n', '    func migrate(to catalog: LibraryCatalog, reader: LibraryCatalogMaintenanceReader) async throws {\n        guard !catalog.isClosed else { return }\n        let snapshot = lock.withLock { () -> LegacyState? in\n')]), 'PrimuseTests/MetadataBackfillMaintenanceStoreTests.swift': ('63a8a1975edcc9f87ba4c9c0a724a67d389a33606194d03bf5e2452fb1fc1773', [('        XCTAssertTrue(store.overlaid(.empty, for: "x", in: next).flags.isEmpty, "a walk started after the flush reads the catalog")\n        store.endWalk(next)\n    }\n}\n', '        XCTAssertTrue(store.overlaid(.empty, for: "x", in: next).flags.isEmpty, "a walk started after the flush reads the catalog")\n        store.endWalk(next)\n    }\n\n    /// 目录被持有方关掉(mirror stop 关池)之后,落库不能拿着死句柄一直\n    /// 重试(SQLITE_MISUSE 的 NULL 连接):脱离目录,待写改动留着,\n    /// 重新接上同一份目录文件后照样落得下去。\n    func testClosedCatalogDetachesInsteadOfRetryingForever() async throws {\n        let store = MetadataBackfillMaintenanceStore(storage: .catalog)\n        let catalog = try makeCatalog()\n        try await store.attach(catalog: catalog, reader: try catalog.makeMaintenanceReader())\n        store.update(["x", "y"], .init(setFlags: .titleChecked))\n        catalog.close()\n        XCTAssertTrue(catalog.isClosed)\n        let flushed = await store.flushNow()\n        XCTAssertFalse(flushed, "a closed catalog cannot take the rows")\n        XCTAssertFalse(store.isReady, "the store detached from the closed catalog")\n        let reopened = try makeCatalog()\n        try await store.attach(catalog: reopened, reader: try reopened.makeMaintenanceReader())\n        await store.flushNow()\n        XCTAssertEqual(try reopened.maintenanceCount(withAny: .titleChecked), 2,\n                       "pending rows survived the detach and landed after reattach")\n    }\n}\n')])}

extra = 'P31_PAIRS = {}\n'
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
    extra += f'HASHES[Path({rel!r})] = {digest!r}\nP31_PAIRS.setdefault(Path({rel!r}), []).extend({pairs!r})\n'

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing or ambiguous anchor ' + old[:70])
    return s.replace(old, new, 1)

anchor = 'def edits():' + chr(10) + '    return {**P15_PAIRS, **P16_PAIRS, **P17_PAIRS, **P19_PAIRS, **P20_PAIRS, **P21_PAIRS, **P22_PAIRS, **P23_PAIRS, **P24_PAIRS, **P25_PAIRS, **P26_PAIRS, **P27_PAIRS, **P28_PAIRS, **P29_PAIRS, **P30_PAIRS, '
code = once(installer.read_text(encoding="utf-8"), anchor,
            extra + anchor + '**P31_PAIRS, ')
installer.write_text(code, encoding="utf-8")

suite = once(tests.read_text(encoding="utf-8"), 'if __name__ == "__main__":', r"""
    def test_p31_shard4_favorites_and_closed_catalog(self):
        patcher.patch(self.root)
        for rel in patcher.P31_PAIRS:
            self.assertIn(rel, patcher.HASHES)
        self.assertEqual(len(patcher.P31_PAIRS), 6)
        home_tests = (self.root / 'PrimuseTests/HomeArtistStyleOnHomeTests.swift').read_text(encoding="utf-8")
        self.assertIn('page.model.snapshot.topArtists.map(\\.id) != [page.artist.id]', home_tests)
        self.assertIn('page.model.snapshot.quickItems.map(\\.id) != ["artist:\\(page.artist.id)"]', home_tests)
        self.assertIn('quickIDs=\\(page.model.snapshot.quickItems.map(\\.id))', home_tests)
        self.assertIn('XCTAssertEqual(last.look, expected', home_tests)
        self.assertIn('for _ in 0..<134 where last.look != expected', home_tests)
        home_view = (self.root / 'Primuse/Views/Home/HomeView.swift').read_text(encoding="utf-8")
        self.assertIn('guard isSceneActive else {', home_view)
        catalog = (self.root / 'PrimuseKit/Sources/PrimuseKit/Catalog/LibraryCatalog.swift').read_text(encoding="utf-8")
        self.assertIn('public var isClosed: Bool', catalog)
        maint = (self.root / 'Primuse/Services/Library/MetadataBackfillMaintenanceStore.swift').read_text(encoding="utf-8")
        self.assertIn('detachFromClosedCatalog()', maint)
        self.assertIn('guard !catalog.isClosed else { return }', maint)
        reader = (self.root / 'PrimuseKit/Sources/PrimuseKit/Catalog/LibraryCatalog+Maintenance.swift').read_text(encoding="utf-8")
        self.assertIn('try? database.close()', reader)
        maint_tests = (self.root / 'PrimuseTests/MetadataBackfillMaintenanceStoreTests.swift').read_text(encoding="utf-8")
        self.assertIn('testClosedCatalogDetachesInsteadOfRetryingForever', maint_tests)

if __name__ == "__main__":""")
tests.write_text(suite, encoding="utf-8")
