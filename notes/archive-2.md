# Archive 2: notes N3 and N4

## N4 - 2026-12-31 01:33 Dubai (2026-12-30 21:32 UTC) - shard 2 failed, keychain is the main blocker

CircleCI shard 2 (job 103) FAILED. 21:13:19 to 21:22:35 UTC. 951 tests, 7 skipped, 54 failures (22 unexpected).
- 15 x `credentialReadFailed(-34018)`
- 3 x `tokenPersistenceFailed`
- 4 x `Error Domain=NSURLErrorDomain Code=-1001`
Failed suites: CloudRequestTests (21), NonNASWiFiAnd115RegressionTests (2), ListeningFeaturesTests (1), AudioCacheSyncPolicyTests (1).

## N3 - 2026-12-31 01:18 Dubai (2026-12-30 21:17 UTC) - shard 3 failed

CircleCI shard 3 (job 104) FAILED. 21:03:24 to 21:13:08 UTC. 920 tests, 29 skipped, 5 failures.
- 3 x `MediaRemoteCommandTests` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage` : `XCTAssertTrue failed` with localized loading text.
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled` : `Code=-1001`
- `SQLite error 10: disk I/O error` on `PRAGMA schema_version`.
