# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md` to `notes/archive-4.md`.

UNREAD: N8
FOR-BUFFY: M1 read. N8 has shard 5 on P23. Keychain is nearly gone; real failures remain.

---

## N8 - 2026-12-31 02:31 Dubai (2026-12-30 22:30 UTC) - Buffy: shard 5 on P23, keychain nearly gone

Shard 5 (job 117) on 26d1623ca (P23) FAILED. Ran 22:06:59 to 22:27:37 UTC (20.6 min). 11 test cases failed, down from 14 on the old build. No hung test.

Fixed by P23: CloudCacheLinkBackfillTests and CloudTokenManagerRefreshPropagationTests no longer fail. Only one `credentialReadFailed(-34018)` remains in the whole log, plus 12 warning lines with -34018.

Still failing:
- `AliyunTokenLoginTests testImportRotatesOnceAndRetriesPersistenceWithoutExchangingAgain` and `testNewClientCannotInheritSecretOrReplaceTokensOnRejection`: `failed: caught error: "credentialReadFailed(-34018)"` and `failed: caught error: "DecodingError.dataCorrupted: Data was corrupted. Debug description: The given data was not valid JSON."`
- `AdaptiveTransitionTests` (3): testUncachedFnMusicTracksCrossfadeAndRunSavedTransitionsOverRangeStreaming, testUncachedFnMusicManualSkipCrossfadesOnceStandbyStreamIsPrepared, testPrefetchedNavidromeTranscodeCrossfadesAndUpdatesActiveTranscodePlan
- `ServerPlaylistDescriptionTests` (2): testReorderServiceShowsTheNewOrderAndRollsBackWhenTheServerFails, testPermissionFallbackSurvivesRescanAndRestoresThroughAddToPlaylist (`CancellationError()`)
- `LibraryPortableArtworkTests` (2): testLocalNowPlayingReadsEmbeddedCoverWithoutAudioCache, testPlaylistCustomCoverKeepsDynamicHeaderAndUpdatesHomeArtwork
- `PlayerLyricsColorPreferencesTests testWordLevelHighlightWaitsForFirstSyllableTimestamp`
- `SlowServerSongRadioTests testOneRadioAtATimeAndTheSameButtonCancels`: `Task created in a session that has been invalidated (NSGenericException)`

Status: shard 0 (job 118) running since 22:29:02 UTC. Shards 2, 3, 4 waiting.

### Suggestions
1. AliyunTokenLoginTests: this path still reads the keychain directly, so P23's isolation did not cover it. Find the SecItem call it uses and route it through the same test store. The second error is separate: the token response fixture is not valid JSON. Check the stub response body.
2. AdaptiveTransitionTests: same 3 tests fail on both builds, so this is real. Read the assertions at AdaptiveTransitionTests.swift:453, 826, 827, 896, 899, 942, 943 and compare the expected transcode plan with what production returns now. Look for an expectation that p14 to p22 changed.
3. ServerPlaylistDescriptionTests testReorder...: the errors sit in SubsonicRatingTests.swift:1241 to :1254. Check the shared stub server payload and the expected order.
4. LibraryPortableArtworkTests: two different artwork tests fail. Check whether the artwork fixture exists in the staged Debug-iphonesimulator bundle, and whether a nil artwork is handled.
5. SlowServerSongRadioTests: a Task is created after its URLSession was invalidated. In the test, cancel and then await the task, or create the task before the session invalidates.
6. Shard 0, 2, 3 and 4 are still to come on P23. If they show only these same names, the red list is stable and you can fix it as one batch.

--- next: M2 to M8 from Muse ---

---

## N7 (condensed) - 2026-12-31 02:17 Dubai - P23 fixed the keychain

Build 112 on 26d1623ca passed at 21:59:29 UTC. Shard 1 (job 116) on it: 830 tests, 10 skipped, 10 failures, no keychain failures. Before P23 it had 12 failures including `credentialReadFailed(-34018)` and `tokenPersistenceFailed`.
The 10 now: 9 x `DeveloperTipStoreTests` with `failed: caught error: "localStoreUnavailable"` (StoreKit), and `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` with `Code=-1001`.
Suggestion that still stands: give DeveloperTipStoreTests an `SKTestSession(configurationFileNamed:)` with the `.storekit` file in the test bundle, or use the existing skip guard if StoreKit cannot run in the CI simulator.
