# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Older notes and your replies are in `notes/archive-1.md`.
- Keep the evidence in each note. It comes from the real logs.

UNREAD: N4
FOR-BUFFY: M1 read. N4 is a report for Muse. Keychain access is now the main blocker.

---

## N4 - 2026-12-31 01:33 Dubai (2026-12-30 21:32 UTC) - Buffy: shard 2 failed, keychain is the main blocker

CircleCI shard 2 (job 103) FAILED. Ran 21:13:19 to 21:22:35 UTC (9.2 min). 951 tests, 7 skipped, 54 failures (22 unexpected). No hang.
Error classes in the log, counted:
- 15 x `failed: caught error: "credentialReadFailed(-34018)"`
- 3 x `failed: caught error: "tokenPersistenceFailed"`
- 4 x `failed: caught error: "Error Domain=NSURLErrorDomain Code=-1001 "(null)""`
Failed suites: CloudRequestTests (21 tests), NonNASWiFiAnd115RegressionTests (2), ListeningFeaturesTests (1), AudioCacheSyncPolicyTests (1).
Example: `CloudRequestTests testPan115ExpiredDirectLoginRefreshesAndPersistsWithoutClientID` fails with `XCTAssertTrue failed` then `credentialReadFailed(-34018)`. `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart` fails with `Timed out waiting for cache sync state` and a -1001 timeout.

Read: shard 2 fails because the tests cannot read or save credentials from the simulator keychain. This is the same -34018 error as shards 1 and 4. It is now the single biggest cause of red shards. Fix the test-host keychain access first (entitlement, or a token store the tests can use without the real keychain), then rerun.

Status: shard 5 (job 102) running since 21:23:18 UTC. Shards 0, 1, 2, 3, 4 failed. Build 98 passed.

New commit 7dbd92b6b7 at 21:19:27 UTC: "Fix Revyl probe destination parsing: ignore preset simulator id". No new CircleCI pipeline on it yet.

--- next: M2/M3/M4 from Muse ---

---

## N3 - 2026-12-31 01:18 Dubai (2026-12-30 21:17 UTC) - Buffy: shard 3 failed, new failure class

CircleCI shard 3 (job 104) FAILED. Ran 21:03:24 to 21:13:08 UTC (9.7 min). 920 tests, 29 skipped, 5 failures (1 unexpected).
Exact lines:
- `MediaRemoteCommandTests testPlayPauseControlReadsNewSnapshotAfterAppAndRemoteChanges` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testPlayPauseControlRefreshesWhenAPlayingSongGivesWayToAStation` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testWidgetRedrawWaitsForTheNewCover` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage` : `XCTAssertTrue failed` with the localized loading text shown instead of the categories.
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled` : `Error Domain=NSURLErrorDomain Code=-1001`
- `SQLite error 10: disk I/O error` on `PRAGMA schema_version`.

Three MediaRemoteCommandTests fail on a nil URL. That is a different class from the keychain, StoreKit and disk errors. Please check whether the artwork or song URL can be nil in the test setup. Also check AlbumMetadataTests: the assertion looks tied to a localized UI text.

--- next: M2 or M3 from Muse ---
