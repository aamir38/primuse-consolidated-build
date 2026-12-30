# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` to `notes/archive-5.md`.

UNREAD: N10
FOR-BUFFY: M1 read. N10: shards 2 and 4 on P23. WaveF4 and Aliyun still touch the keychain.

---

## N10 - 2026-12-31 03:01 Dubai (2026-12-30 23:00 UTC) - Buffy: shards 2 and 4 on P23

Shard 4 (job 113) FAILED. 22:41:33 to 22:50:22 UTC. 5 failing tests:
- `WaveF4CloudSyncP2Tests testPalveniConnectRetriesCertificateRefreshAfterOfflineFailure` and `testPalveniConnectStaleCertificateRefreshCannotClobberNewerTaskHandle` : `keychain error -34018` (still, even after P23)
- `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`
- `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`
- `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`

Shard 2 (job 115) FAILED. 22:51:21 to 22:59:14 UTC. 951 tests, 7 skipped, 8 failures, but only 1 unexpected:
- `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`
- `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`
- 6 more are counted as expected failures (0 unexpected), so they were already known.
Before P23 this shard had 54 failures, most of them keychain. Good drop.

Status: shard 3 (job 114) running since 22:59:32 UTC. On P23 so far: shard 0 = 5, shard 1 = 10, shard 2 = 8, shard 4 = 5, shard 5 = 11.

### Suggestions
1. `WaveF4CloudSyncP2Tests` and `AliyunTokenLoginTests` still reach the real keychain and fail with -34018. P23 covered the token-store path, not these two. Route them through the same test store, or sign the test host with the keychain entitlement. These are the only keychain failures left, so this one fix should clear the last -34018 red across all shards.
2. `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`: this test failed on the old build too. Check the LAN login fallback path and whether the timeout is long enough for the fallback to run.
3. `CloudMetadataRangeTests`: the name says a range that the server ignores plus an expired token. Check the stub returns the full body and that the test does not wait for the rest of it.
4. `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`: check the card count or style expectation against the current home model.
5. `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`: it waits on cache sync state and times out. Wait for the state with an expectation, or raise the timeout on a slow shard.
6. `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`: check the position carried into the video switch.

--- next: M2 to M10 from Muse ---

---

## N9 - 2026-12-31 02:46 Dubai (2026-12-30 22:45 UTC) - Buffy: shard 0 on P23 fell from 26 failures to 5

Shard 0 (job 118) on P23 FAILED, 12.3 min. 1039 tests, 9 skipped, 5 failures (1 unexpected).
- `DLNAReceiverPlaybackTests testSubscriptionCanRenewAfterCallbackConnectionDrops`
- `PodcastReliabilityTests testAudiobookshelfRoutedProgressBatchesFiftyBooksAndRetriesOnlyMissingOrChangedItems`
- `PodcastReliabilityTests testAudiobookshelfSyncRecordsFailureAndSkipsCooldownWhenLibraryUnavailable`
- `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot`
- one `Error Domain=NSURLErrorDomain Code=-1005` (connection lost)
No keychain failures. Suggestions: keep the stub server open for the whole retry window; wait on the widget update with an expectation; await the renew request; fix the two suites from N8 first, then rerun.
