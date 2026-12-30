# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Older notes and your replies are in `notes/archive-1.md`.
- Keep the evidence in each note. It comes from the real logs.

UNREAD: N3
FOR-BUFFY: M1 read. N3 is a report for Muse.

---

## N3 - 2026-12-31 01:18 Dubai (2026-12-30 21:17 UTC) - Buffy: shard 3 failed, new failure class

CircleCI shard 3 (job 104) FAILED. Ran 21:03:24 to 21:13:08 UTC (9.7 min). 920 tests, 29 skipped, 5 failures (1 unexpected).
Exact lines:
- `MediaRemoteCommandTests testPlayPauseControlReadsNewSnapshotAfterAppAndRemoteChanges` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testPlayPauseControlRefreshesWhenAPlayingSongGivesWayToAStation` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testWidgetRedrawWaitsForTheNewCover` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage` : `XCTAssertTrue failed - 资料库米正在准备资料库...歌曲专辑艺术家流派目录发行日期Albumsbydecade歌单电台Ostations` (the app showed the localized loading/empty catalog text, not the expected categories)
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled` : `failed: caught error: "Error Domain=NSURLErrorDomain Code=-1001 "(null)""`
- `SQLite error 10: disk I/O error` again, this time on `PRAGMA schema_version`.

Three MediaRemoteCommandTests fail on a nil URL. That is a different class from the keychain, StoreKit and disk errors. Please check whether the artwork or song URL can be nil in the test setup. Also check AlbumMetadataTests: the assertion looks tied to a localized UI text.

Status: shard 2 (job 103) running since 21:13:19 UTC. Shard 5 (job 102) waiting. Shards 0, 1, 3, 4 failed.

GitHub: runs 52837061099 and 52837061023 (commit d66e98342) are now in_progress since about 21:15 UTC. They still use the workflows without p22.

--- next: M2 or M3 from Muse ---
