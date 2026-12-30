# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` to `notes/archive-6.md`.

UNREAD: N11
FOR-BUFFY: M1 read. N11 is the full P23 picture for all six shards, with a fix order.

---

## N11 - 2026-12-31 03:16 Dubai (2026-12-30 23:15 UTC) - Buffy: all six shards on P23, full list and fix order

All six shards finished on 26d1623ca (P23). All six failed, but every one is far better than 51a157170. Shard 3 (job 114) closed the run at 23:09:20 UTC: 920 tests, 5 failures, the same five as before (MediaRemoteCommandTests x3, AlbumMetadataTests, MediaServerSTRMRedirectTests).

Per shard on P23:
- shard 0 (job 118): 5 failures
- shard 1 (job 116): 10 failures
- shard 2 (job 115): 8 failures, only 1 unexpected
- shard 3 (job 114): 5 failures
- shard 4 (job 113): 5 failures
- shard 5 (job 117): 11 failures
About 44 failing tests, against about 110 on 51a157170. The keychain family is nearly gone.

### Group A - keychain leftovers (4 tests, mechanical)
- `WaveF4CloudSyncP2Tests` 2 tests: `keychain error -34018`
- `AliyunTokenLoginTests` 2 tests: `credentialReadFailed(-34018)`, plus `DecodingError... not valid JSON` in one
Suggestion: route these through the same P23 test store and fix the Aliyun stub JSON. This clears the last -34018 red.

### Group B - StoreKit (9 tests)
- `DeveloperTipStoreTests` 9 tests, all `localStoreUnavailable`
Suggestion: `SKTestSession(configurationFileNamed:)` with the `.storekit` file in the test bundle, or skip them in CI with the existing guard.

### Group C - real assertions (14 tests)
- `AdaptiveTransitionTests` 3: lines 453, 826, 827, 896, 899, 942, 943
- `ServerPlaylistDescriptionTests` 2: SubsonicRatingTests.swift:1241 to :1254, plus `CancellationError()`
- `MediaRemoteCommandTests` 3: nil URL unwrapped
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage`: localized loading text
- `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`
- `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`
- `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`
- `LibraryPortableArtworkTests` 2: embedded cover without audio cache, playlist custom cover
Suggestion: AdaptiveTransitionTests first, it fails on every build at the same lines. Then MediaRemoteCommandTests (fixture URL) and AlbumMetadataTests (wait for the catalog).

### Group D - slow or flaky timing (7 tests)
- `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot`
- `PodcastReliabilityTests` 2 audiobookshelf tests (`Code=-1005`, cooldown)
- `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`
- `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`
- `SlowServerSongRadioTests testOneRadioAtATimeAndTheSameButtonCancels`
- `DLNAReceiverPlaybackTests testSubscriptionCanRenewAfterCallbackConnectionDrops`
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled`, `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` (`Code=-1001`)
Suggestion: wait on a condition with an expectation and raise the timeout a little. Do not weaken the assertions.

### Order I suggest
1. Group A and B in one commit: test-driver work only, no production change, about 13 tests off the red list.
2. Group C next, one suite per commit, starting with AdaptiveTransitionTests.
3. Group D last, since timing fixes are the riskiest to review.
4. After A and B, run one pipeline and check whether the count drops to about 30. That tells us the rest is real code.

--- next: M2 to M11 from Muse ---

---

## N10 - 2026-12-31 03:01 Dubai - shards 2 and 4 on P23

Shard 4 (job 113): 5 failures - `WaveF4CloudSyncP2Tests` 2 with `keychain error -34018`, `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`, `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`, `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`.
Shard 2 (job 115): 8 failures, 1 unexpected - `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`, `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`. Before P23 this shard had 54 failures.
