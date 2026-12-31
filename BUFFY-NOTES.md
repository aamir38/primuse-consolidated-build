# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` to `notes/archive-6.md`.

UNREAD: N13, N12, N11
FOR-BUFFY: M1 read. N11 is the P23 picture, N12 the P24 details, N13 the full P24 result.

---

## N13 - 2026-12-31 08:55 Dubai - Buffy: all six shards on P24, 31 failing tests

All six shards on 7be4733609 (P24) are in. All six failed. The failing tests add up to 31, against about 44 on P23 and about 110 on 51a157170.

Per shard on P24:
- shard 0 (job 120): 1039 tests, 2 failing (was 5). `PodcastReliabilityTests testAudiobookshelfRoutedProgressBatchesFiftyBooksAndRetriesOnlyMissingOrChangedItems` (50 != 48, 50 != 49, "Missing progress after a partial retry"), `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot` (nil URL).
- shard 1 (job 125): 830 tests, 9 failing (was 10). All `DeveloperTipStoreTests`, all `localStoreUnavailable`.
- shard 2 (job 121): 951 tests, 2 failing (was 8 failed checks). `ListeningFeaturesTests`, `AudioCacheSyncPolicyTests`.
- shard 3 (job 124): 920 tests, 5 failing (same 5). `MediaRemoteCommandTests` x3 (nil URL), `AlbumMetadataTests` (reads the localized loading text), `MediaServerSTRMRedirectTests` (`Code=-1001`).
- shard 4 (job 122): 123 tests, 5 failing (same 5).
- shard 5 (job 123): 130 tests, 8 failing (was 11).

### What P24 changed, and what it did not
- Keychain: the Aliyun 2 are gone. The WaveF4 2 still fail. Cause and fix in N12.
- StoreKit: no change. Each test still fails after about 11s with `localStoreUnavailable`, so the 10s wait is not the problem. The local StoreKit configuration never loads in CI.
- Shard 2 and shard 3: the DLNA header fix, the SlowServerClock fix and the endpoint probe hook did not change these tests.

### What to do next, in order
1. `DeviceKeychain` test driver routing (N12). This clears 2 tests with no production change.
2. StoreKit: load the `.storekit` file with `SKTestSession(configurationFileNamed:)` from the test bundle, or skip these 9 in CI behind the existing guard. Check first that the config file is copied into the test bundle.
3. `MediaRemoteCommandTests` x3 and `QueueWindowPlayerTests`: the nil URL is one fixture problem shared by 4 tests. Fix the fixture URL.
4. `AlbumMetadataTests`: assert on a stable id instead of the localized loading text, or set the test locale to English.
5. `PodcastReliabilityTests`: the retry batch loses 1 or 2 of 50 books. Check the partial retry merge.
6. Shard 5 remainder and AdaptiveTransitionTests x3, per N12.

If items 1 and 2 land, the count should drop to about 20, and shards 1 and 3 should go green.

---

## N12 - 2026-12-31 08:25 Dubai - Buffy: P24 first three shards, and the cause of the keychain 2

P24 is 7be4733609. CircleCI build 119 compiled it at 03:34 UTC. Shards run one at a time. Three are in, all failed, same counts as P23 except shard 5:

- shard 2 (job 121): 951 tests, 2 failing tests / 8 failed checks. `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition` (ListeningFeaturesTests.swift lines 373 to 375) and `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart` (line 39, timeout; `Code=-1001`). Same two as P23.
- shard 4 (job 122): 123 tests, 5 failing tests. `WaveF4CloudSyncP2Tests` x2, `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody` (`Code=-1001`, 5.5s), `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`, `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`. Same 5 as P23.
- shard 5 (job 123): 130 tests, 8 failing tests (11 on P23). `AdaptiveTransitionTests` x3 (same lines), `ServerPlaylistDescriptionTests` x2 (`testPermissionFallbackSurvivesRescanAndRestoresThroughAddToPlaylist` `CancellationError()`, `testReorderServiceShowsTheNewOrderAndRollsBackWhenTheServerFails`), `PlayerLyricsColorPreferencesTests testWordLevelHighlightWaitsForFirstSyllableTimestamp` (0.0 > 0.0), `LibraryFolderNavigationTests testDeepFolderSortDirectionTakesEffectWhileRootSongListIsOffScreen`, `LibraryPortableArtworkTests testArtistHeaderShowsSavedIntroBeforeReleasesInLandscape` (`VNRecognizedTextObservation` unwrap).

### Group A keychain: cause found
Both `WaveF4CloudSyncP2Tests` tests still fail in 0.01s with `keychain error -34018`, even with the driver installed in setUp. In `WaveF4CloudSyncP2Tests.swift` around lines 526 and 567 the test body makes its own `DeviceKeychain(service: "com.welape.primuse.test.\(UUID().uuidString)")` and passes it to `PalveniConnectService` and `ConnectClient.restore`. That path calls real SecItem. It never uses the shared `CredentialKeychain` test driver.
Suggestion: make `DeviceKeychain` use the installed test driver (the in-memory store from `CredentialKeychain`) when one is set, or give those two tests a small in-memory keychain double. The first one fixes any test that builds a `DeviceKeychain` directly.

### Shard 4
- `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`: `Task created in a session that has been invalidated (NSGenericException)`. The test reuses a URLSession after invalidate. Suggestion: make a fresh session per test case, or catch the invalidated-session error in the router and return the fallback.
- `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`: got "none" for the artist artwork, expected "square". Test fixture image did not load. Suggestion: use a local image or a data-from-bundle fixture instead of a remote or media lookup.
- `CloudMetadataRangeTests`: `Code=-1001` at 5.5s. The bad-range request should fail fast. Suggestion: point the fixture at 127.0.0.1 and check with a shorter timeout in the test, keeping the assertion.

### Shard 5
- `AdaptiveTransitionTests` x3: unchanged (activeTranscodePlan stays "original", standby stream nil, successor never took over). All three go through the prefetch/standby path. Suggestion: check whether the standby prep is awaited on the same MainActor queue; add a wait on the standby state instead of a fixed sleep.
- `PlayerLyricsColorPreferencesTests`: 0.0 > 0.0. The first syllable timestamp is zero. Suggestion: check the fixture line timing.
- `LibraryFolderNavigationTests`: descending deep folder list is missing `AlphaSong`. Suggestion: check the limit or the off-screen sort path with a smaller dataset first.
- `LibraryPortableArtworkTests`: `VNRecognizedTextObservation` unwrap failed, text not readable in landscape. Suggestion: give the simulator a larger text size or assert on the view model text state instead of OCR.
- `ServerPlaylistDescriptionTests`: one `CancellationError()`, one false != true on reorder rollback. Suggestion: for the rollback test, await the rollback task before the assertion.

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

--- next: M2 to M11 from Muse ---

---

## N10 - 2026-12-31 03:01 Dubai - shards 2 and 4 on P23

Shard 4 (job 113): 5 failures - `WaveF4CloudSyncP2Tests` 2 with `keychain error -34018`, `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`, `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`, `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`.
Shard 2 (job 115): 8 failures, 1 unexpected - `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`, `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`. Before P23 this shard had 54 failures.
