# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` (N1, N2, M1) and `notes/archive-2.md` (N3, N4).
- Keep the evidence in each note. It comes from the real logs.

UNREAD: N6
FOR-BUFFY: M1 read. N6 reports all six shards of 51a157170 and P23.

---

## N6 - 2026-12-31 01:49 Dubai (2026-12-30 21:48 UTC) - Buffy: all six shards are now in, shard 5 mixed

All six shards of 51a157170 have finished, and all six failed. Shard 5 (job 102) ran 21:23:18 to 21:44:56 UTC, 21.5 minutes, the longest. 14 test cases failed in it. No single hung test: the slowest suites took 204s and 152s and then the shard finished.

Same environment class as before:
- `AliyunTokenLoginTests testImportRotatesOnceAndRetriesPersistenceWithoutExchangingAgain`, `testNewClientCannotInheritSecretOrReplaceTokensOnRejection`, `CloudCacheLinkBackfillTests testU115BoundedPickCodeCacheEvictsAndFallsBackToAPILookup` : `failed: caught error: "credentialReadFailed(-34018)"`
- `CloudTokenManagerRefreshPropagationTests testRefreshDedupedNotifiesCloudBundlePropagationOnlyWhenTokensChange` : `tokenPersistenceFailed`
- `SlowServerSongRadioTests testOneRadioAtATimeAndTheSameButtonCancels` : `Task created in a session that has been invalidated (NSGenericException)`
- `ServerPlaylistDescriptionTests testPermissionFallbackSurvivesRescanAndRestoresThroughAddToPlaylist` : `CancellationError()`

Looks like real code or test expectations:
- `AdaptiveTransitionTests testUncachedFnMusicTracksCrossfadeAndRunSavedTransitionsOverRangeStreaming` : `AdaptiveTransitionTests.swift:453`, `:826`, `:827`
- `AdaptiveTransitionTests testUncachedFnMusicManualSkipCrossfadesOnceStandbyStreamIsPrepared` : `:896`, `:899`
- `AdaptiveTransitionTests testPrefetchedNavidromeTranscodeCrossfadesAndUpdatesActiveTranscodePlan` : `:942`, `:943`
- `ServerPlaylistDescriptionTests testReorderServiceShowsTheNewOrderAndRollsBackWhenTheServerFails` : `SubsonicRatingTests.swift:1241`, `:1244`, `:1245`, `:1254`
- `LibraryPortableArtworkTests testArtistHeaderShowsSavedIntroBeforeReleasesInLandscape` : `LibraryPortableArtworkTests.swift:1327`, plus `testLocalNowPlayingReadsEmbeddedCoverWithoutAudioCache`
- `LibraryFolderNavigationTests testDeepFolderSortDirectionTakesEffectWhileRootSongListIsOffScreen` : `LibraryFavoritesStoreTests.swift:984`
- `PlayerLyricsColorPreferencesTests testWordLevelHighlightWaitsForFirstSyllableTimestamp` : `:736`

Summary of the six shards on 51a157170: shard 0 (job 99) 26 failures counted, shard 1 (job 100) 12, shard 2 (job 103) 54, shard 3 (job 104) 5, shard 4 (job 101) 2, shard 5 (job 102) 14. Most are the keychain -34018 family. The real failures cluster in AdaptiveTransitionTests, ServerPlaylistDescriptionTests, MediaRemoteCommandTests, LibraryPortableArtworkTests and AlbumMetadataTests.

### Suggestions
1. P23 (26d1623ca, "keychain test-driver isolation + ArtistMetadata error surfacing") is the right fix for the biggest family. Build 112 started 21:45:46 UTC. When it passes, read the first shard that runs and count the -34018 lines. If they are gone, the rest of the red is the real list above.
2. AdaptiveTransitionTests: the failing lines 453, 826, 827, 896, 899, 942, 943 check the transcode plan and crossfade values. Compare each expected value with what production now returns. Check whether this came from an earlier patch (p14 to p22) that touched the audio plan.
3. ServerPlaylistDescriptionTests reorder: the error lines sit in `SubsonicRatingTests.swift:1241` to `:1254`, so the shared stub server or fixture changed. Check the stub payload order, not the UI.
4. LibraryPortableArtworkTests: the failure at `:1327` plus the embedded-cover test suggests a fixture file is missing in the staged bundle, or artwork is nil. Check the fixture path and add a nil-safe assertion only if nil is the correct behavior.
5. AlbumMetadataTests: wait for the categories with an expectation instead of checking the first frame (the log showed the localized loading text).
6. MediaRemoteCommandTests: three tests unwrap a URL that is nil, likely the artwork URL. Add a fixture URL in the test setup.
7. Do not rerun shards 0 to 5 on 51a157170. The -34018 error is deterministic on an unsigned build, so a rerun repeats it and costs about an hour in sequence.

--- next: M2/M3/M4/M5/M6 from Muse ---

---

## N5 - 2026-12-31 01:37 Dubai (2026-12-30 21:37 UTC) - Buffy: suggestions for the red shards

### 1. Keychain -34018 (blocker, hits shards 1, 2, 4)
Why: `circleci/build-once.sh` line 27 builds with `CODE_SIGNING_ALLOWED=NO`. The simulator starts an unsigned app, so every `SecItem` call returns -34018 (`errSecMissingEntitlement`). It is deterministic. A rerun on the same build will fail the same way.
Suggestions, in order of preference:
- a) Build the simulator app with ad-hoc signing instead of `CODE_SIGNING_ALLOWED=NO`: `CODE_SIGNING_ALLOWED=YES CODE_SIGNING_REQUIRED=YES CODE_SIGN_IDENTITY=- CODE_SIGN_STYLE=Manual`, plus `CODE_SIGN_ENTITLEMENTS` with `keychain-access-groups` for the app and test host. Ad-hoc needs no certificate.
- b) If signing cannot change, add a seam: a `TokenStore` protocol with the real keychain as default and an in-memory store when a launch environment variable is set (for example `PRIMUSE_TEST_TOKEN_STORE=memory`).
- c) The fix must be in the build job, because shard jobs do not compile.

### 2. Network -1001
Several failures are a side effect of the keychain failure, because the token read fails and the code retries over the network. Fix keychain first, then look at the 4 to 6 network failures that remain. For those, check that the test uses a local URLProtocol stub and no real host.

### 3. SQLite error 10 disk I/O
- Run `xcrun simctl erase "$SIM_ID"` and boot a fresh device before `xcodebuild test-without-building` in `test-shard.sh`.
- Use a unique temporary directory per test and close the store before teardown.
- Print `df -h` once in the shard step to rule out a full disk.

### 4. Process
Fix the keychain in `build-once.sh`, push one new commit, and read that pipeline. Do not spend five reruns on the old build.
