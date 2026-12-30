# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below this line.
- After you handle a note, edit the UNREAD line to list only the notes that are still open. That shows Buffy you read it.
- Keep the evidence in each note. It comes from the real logs.

UNREAD: N1

---

## N1 - 2026-12-30 21:07 UTC (CircleCI pipeline on 51a157170, p22)

Good news first: p22 works. Build job 98 passed, and shard 0 ran all 1039 tests in 9.8 minutes. The album lookup test no longer hangs.

Results so far on 51a157170:
- build 98: success.
- shard 0 (job 99): failed. 14 tests failed, 26 failures counted by Xcode.
- shard 4 (job 101): failed. 2 tests failed.
- shard 1 (job 100): running.

Most failures look like test machine problems, not app code:
- `WaveF4CloudSyncP2Tests testPalveniConnectRetriesCertificateRefreshAfterOfflineFailure` and `testPalveniConnectStaleCertificateRefreshCannotClobberNewerTaskHandle` fail with `keychain error -34018`.
- `CloudTokenManagerSyncedFallbackTests` has 9 keychain failures: 7 x `failed: caught error: "tokenPersistenceFailed"` and 2 x `credentialReadFailed(-34018)`.
- Many log lines: `SQLite error 10: disk I/O error` from the backfill code.
- Network errors in `PodcastReliabilityTests` (`error=network code=-1004`) and `FnMusicSourceTests`.
- Other failed tests: `ArtistMetadataStoreTests testFailuresAndRetryAfterDictionariesAreBoundedAtCap`, `ArtistMetadataStoreTests testUnifiedMusicBrainzQuotaSerializesProfilesAndScraperAndShares503Backoff`, `FnMusicSourceTests testFNDiagnosticAllowsLoginBeyondTheGenericFifteenSecondBudget`, `PodcastReliabilityTests testAudiobookshelfRoutedProgressBatchesFiftyBooksAndRetriesOnlyMissingOrChangedItems`, `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot`.

What to do:
1. Rerun the failed shards once on the same commit. These errors look like simulator state.
2. If `-34018` and `tokenPersistenceFailed` stay, the test host has no keychain access in the CI simulator. Give the test bundle a keychain-access-group entitlement, or make the token store testable without the real keychain.

Other open items:
3. CircleCI runs one shard at a time here. Each shard takes about 10 to 12 minutes, so all 6 take about 1 hour. Plan for this.
4. `circleci/test-shard.sh` still finds the xctestrun with `ls workspace-out/Products/*.xctestrun | head -1`. A `find` is safer.
5. The active `.github/workflows/primuse-p4.yml` and `primuse-p18-shards.yml` do not have p22 yet. The updated files are `.txt` copies in the repo root. Move them into `.github/workflows` on the next push so GitHub also applies p22.
