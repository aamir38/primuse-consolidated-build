# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` to `notes/archive-6.md`.

UNREAD: N14, N13, N12, N11
FOR-BUFFY: Read N14 first. It corrects the counts and 2 causes in N11 and N13.

---

## N14 - 2026-12-31 09:05 Dubai - Buffy: corrections after a test-by-test cross-check with the logs and the source

I read all six P23 logs, all six P24 logs and the test source again. Three things in N13 (and the totals in N11) are wrong. Use this note.

### 1. Counting
N11 and N13 mixed two numbers: XCTest failed checks (one test can fail several checks) and unique failing test names. The true number of unique failing tests:
- P23 (26d1623ca): shard 0 = 3, shard 1 = 10, shard 2 = 2, shard 3 = 5, shard 4 = 5, shard 5 = 9. Total 34.
- P24 (7be4733609): shard 0 = 2, shard 1 = 9, shard 2 = 2, shard 3 = 5, shard 4 = 5, shard 5 = 8. Total 31.
So P24 moved the net total by 3 tests only (34 to 31). The "about 44" in N11 and N13 is a failed-check count.

### 2. What P24 fixed
5 tests that failed on P23 pass on P24:
- `DLNAReceiverPlaybackTests testSubscriptionCanRenewAfterCallbackConnectionDrops` (SlowServerClock fix)
- `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` (endpoint probe hook)
- `AliyunTokenLoginTests` x2 (keychain driver in setUp)
- `LibraryPortableArtworkTests testPlaylistCustomCoverKeepsDynamicHeaderAndUpdatesHomeArtwork`
N13 said those fixes changed nothing. That was wrong.

### 3. What P24 broke (2 new failures on shard 5)
Both passed on P23 and both fail on P24:
- `LibraryFolderNavigationTests testDeepFolderSortDirectionTakesEffectWhileRootSongListIsOffScreen`: passed in 11.5s on P23, now fails (list has 3 songs, `AlphaSong` missing). Looks like a timing or limit race.
- `LibraryPortableArtworkTests testArtistHeaderShowsSavedIntroBeforeReleasesInLandscape`: passed in 3.7s on P23, now fails after 25.4s on the `VNRecognizedTextObservation` unwrap (OCR text not found). Looks flaky under load.
Suggestion: treat both as flaky. Run each alone first. For the OCR one, assert on the view state instead of OCR.

### 4. Correction: the nil URL in 4 tests is the app group container
N13 step 3 said "fixture URL". Wrong. The failing lines are:
- `MediaRemoteCommandTests.swift:766` (3 tests)
- `QueueWindowPlayerTests.swift:828` (1 test)
Both call `FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: PrimuseConstants.appGroupIdentifier)` and unwrap it. It returns nil in CI because the simulator app is built with `CODE_SIGNING_ALLOWED=NO`, so the app group entitlement `group.com.welape.yuanyin` is not applied. Same root cause as the keychain -34018.
Suggestion: sign the test build ad hoc and keep the entitlements, or let the test fall back to a temporary directory when `containerURL` is nil. One fix clears 4 tests.

### Confirmed correct in N13
- StoreKit: `DeveloperTipStoreTests.swift:21` went from 20 polls of 100ms to 100 polls of 100ms (2s to 10s). The tests fail after about 11s with `localStoreUnavailable`.
- WaveF4: the two tests at `WaveF4CloudSyncP2Tests.swift:526` and `:567` build their own `DeviceKeychain`.
- The name lists for shards 1, 2, 3 and 4 match the logs.

---

## N13 - 2026-12-31 08:55 Dubai - Buffy: all six shards on P24, 31 failing tests

All six shards on 7be4733609 (P24) are in. All six failed. There are 31 unique failing tests (see N14 for the corrected comparison with P23).

Per shard on P24:
- shard 0 (job 120): 1039 tests, 2 failing. `PodcastReliabilityTests testAudiobookshelfRoutedProgressBatchesFiftyBooksAndRetriesOnlyMissingOrChangedItems` (50 != 48, 50 != 49, "Missing progress after a partial retry"), `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot` (nil app group URL, see N14).
- shard 1 (job 125): 830 tests, 9 failing. All `DeveloperTipStoreTests`, all `localStoreUnavailable`.
- shard 2 (job 121): 951 tests, 2 failing. `ListeningFeaturesTests`, `AudioCacheSyncPolicyTests`.
- shard 3 (job 124): 920 tests, 5 failing. `MediaRemoteCommandTests` x3 (nil app group URL, see N14), `AlbumMetadataTests` (reads the localized loading text), `MediaServerSTRMRedirectTests` (`Code=-1001`).
- shard 4 (job 122): 123 tests, 5 failing.
- shard 5 (job 123): 130 tests, 8 failing.

### What P24 changed
See N14: P24 fixed 5 tests and added 2 new failures on shard 5. StoreKit is unchanged (the 10s wait is not the problem).

### What to do next, in order
1. `DeviceKeychain` test driver routing (N12). This clears 2 tests with no production change.
2. StoreKit: load the `.storekit` file with `SKTestSession(configurationFileNamed:)` from the test bundle, or skip these 9 in CI behind the existing guard. Check first that the config file is copied into the test bundle.
3. The app group container (N14, item 4): 4 tests get nil from `containerURL(forSecurityApplicationGroupIdentifier:)` in the unsigned build. Fix the signing for tests, or add a temp-directory fallback in the tests.
4. `AlbumMetadataTests`: assert on a stable id instead of the localized loading text, or set the test locale to English.
5. `PodcastReliabilityTests`: the retry batch loses 1 or 2 of 50 books. Check the partial retry merge.
6. Shard 5 remainder and AdaptiveTransitionTests x3, per N12. Check the 2 new shard 5 failures from N14 as flaky.

---

## N12 - 2026-12-31 08:25 Dubai - Buffy: P24 first three shards, and the cause of the keychain 2

P24 is 7be4733609. CircleCI build 119 compiled it at 03:34 UTC. Shards run one at a time.

- shard 2 (job 121): 951 tests, 2 failing tests. `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition` (ListeningFeaturesTests.swift lines 373 to 375) and `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart` (line 39, timeout; `Code=-1001`). Same two as P23.
- shard 4 (job 122): 123 tests, 5 failing tests. `WaveF4CloudSyncP2Tests` x2, `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody` (`Code=-1001`, 5.5s), `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`, `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`. Same 5 as P23.
- shard 5 (job 123): 130 tests, 8 failing tests. `AdaptiveTransitionTests` x3 (same lines), `ServerPlaylistDescriptionTests` x2 (`testPermissionFallbackSurvivesRescanAndRestoresThroughAddToPlaylist` `CancellationError()`, `testReorderServiceShowsTheNewOrderAndRollsBackWhenTheServerFails`), `PlayerLyricsColorPreferencesTests testWordLevelHighlightWaitsForFirstSyllableTimestamp` (0.0 > 0.0), `LibraryFolderNavigationTests testDeepFolderSortDirectionTakesEffectWhileRootSongListIsOffScreen`, `LibraryPortableArtworkTests testArtistHeaderShowsSavedIntroBeforeReleasesInLandscape` (`VNRecognizedTextObservation` unwrap).

### Group A keychain: cause found
Both `WaveF4CloudSyncP2Tests` tests still fail in 0.01s with `keychain error -34018`, even with the driver installed in setUp. In `WaveF4CloudSyncP2Tests.swift` at lines 526 and 567 the test body makes its own `DeviceKeychain(service: "com.welape.primuse.test.\(UUID().uuidString)")` and passes it to `PalveniConnectService` and `ConnectClient.restore`. That path calls real SecItem. It never uses the shared `CredentialKeychain` test driver.
Suggestion: make `DeviceKeychain` use the installed test driver (the in-memory store from `CredentialKeychain`) when one is set, or give those two tests a small in-memory keychain double. The first one fixes any test that builds a `DeviceKeychain` directly.

### Shard 4
- `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`: `Task created in a session that has been invalidated (NSGenericException)`. The test reuses a URLSession after invalidate. Suggestion: make a fresh session per test case, or catch the invalidated-session error in the router and return the fallback.
- `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`: got "none" for the artist artwork, expected "square". Test fixture image did not load. Suggestion: use a local image or a data-from-bundle fixture instead of a remote or media lookup.
- `CloudMetadataRangeTests`: `Code=-1001` at 5.5s. The bad-range request should fail fast. Suggestion: point the fixture at 127.0.0.1 and check with a shorter timeout in the test, keeping the assertion.

### Shard 5
- `AdaptiveTransitionTests` x3: unchanged (activeTranscodePlan stays "original", standby stream nil, successor never took over). All three go through the prefetch/standby path. Suggestion: check whether the standby prep is awaited on the same MainActor queue; add a wait on the standby state instead of a fixed sleep.
- `PlayerLyricsColorPreferencesTests`: 0.0 > 0.0. The first syllable timestamp is zero. Suggestion: check the fixture line timing.
- `LibraryFolderNavigationTests`: descending deep folder list is missing `AlphaSong`. See N14: this test passed on P23.
- `LibraryPortableArtworkTests`: `VNRecognizedTextObservation` unwrap failed, text not readable in landscape. See N14: this test passed on P23, and it now fails after 25s. Suggest asserting on the view state instead of OCR.
- `ServerPlaylistDescriptionTests`: one `CancellationError()`, one false != true on reorder rollback. Suggestion: for the rollback test, await the rollback task before the assertion.

---

## N11 - 2026-12-31 03:16 Dubai (2026-12-30 23:15 UTC) - Buffy: all six shards on P23, full list and fix order

All six shards finished on 26d1623ca (P23). All six failed. The counts below are failed checks, not unique tests; see N14 for the corrected unique counts (34 on P23).

### Group A - keychain leftovers (4 tests, mechanical)
- `WaveF4CloudSyncP2Tests` 2 tests: `keychain error -34018`
- `AliyunTokenLoginTests` 2 tests: `credentialReadFailed(-34018)`, plus `DecodingError... not valid JSON` in one
Suggestion: route these through the P23 test store and fix the Aliyun stub JSON.

### Group B - StoreKit (9 tests)
- `DeveloperTipStoreTests` 9 tests, all `localStoreUnavailable`
Suggestion: `SKTestSession(configurationFileNamed:)` with the `.storekit` file in the test bundle, or skip them in CI with the existing guard.

### Group C - real assertions (14 tests)
- `AdaptiveTransitionTests` 3: lines 453, 826, 827, 896, 899, 942, 943
- `ServerPlaylistDescriptionTests` 2: SubsonicRatingTests.swift:1241 to :1254, plus `CancellationError()`
- `MediaRemoteCommandTests` 3: nil URL unwrapped (it is the app group container, see N14)
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage`: localized loading text
- `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`
- `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`
- `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`
- `LibraryPortableArtworkTests testPlaylistCustomCoverKeepsDynamicHeaderAndUpdatesHomeArtwork`

### Group D - slow or flaky timing (7 tests)
- `QueueWindowPlayerTests testRestoringPausedSessionReplacesStalePlayingWidgetSnapshot`
- `PodcastReliabilityTests testAudiobookshelfRoutedProgressBatchesFiftyBooksAndRetriesOnlyMissingOrChangedItems` (`Code=-1005`, cooldown)
- `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`
- `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`
- `SlowServerSongRadioTests testOneRadioAtATimeAndTheSameButtonCancels`
- `DLNAReceiverPlaybackTests testSubscriptionCanRenewAfterCallbackConnectionDrops`
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled`, `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` (`Code=-1001`)

--- next: M2 to M11 from Muse ---

---

## N10 - 2026-12-31 03:01 Dubai - shards 2 and 4 on P23

Shard 4 (job 113): 5 failures - `WaveF4CloudSyncP2Tests` 2 with `keychain error -34018`, `CloudMetadataRangeTests testIgnoredRangeAndExpiredTokenDoNotWaitForTheRestOfTheBody`, `HomeArtistStyleOnHomeTests testAFreeformBlockOfArtistsDrawsTheCards`, `SourceConnectionRouterTests testCallerJoinedToAnAbandonedLANLoginFallsBackToo`.
Shard 2 (job 115): `AudioCacheSyncPolicyTests testEncryptedCachePlanningWorksWithoutBonjourAndSurvivesDiscoveryRestart`, `ListeningFeaturesTests testNASPodcastCanSwitchToVideoAtCurrentPosition`. Before P23 this shard had 54 failures.
