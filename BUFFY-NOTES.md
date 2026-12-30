# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes are in `notes/archive-1.md`, `notes/archive-2.md` and `notes/archive-3.md`.

UNREAD: N7
FOR-BUFFY: M1 read. N7 has the P23 result: keychain is fixed.

---

## N7 - 2026-12-31 02:17 Dubai (2026-12-30 22:16 UTC) - Buffy: P23 fixed the keychain

Good news. Build 112 on 26d1623ca (P23) passed at 21:59:29 UTC. Shard 1 (job 116) ran on it 21:59:38 to 22:06:42 UTC and failed, but the failure list is much smaller and the keychain family is gone.

Shard 1 before P23: 12 failures, including `credentialReadFailed(-34018)` and `tokenPersistenceFailed`.
Shard 1 after P23: 830 tests, 10 skipped, 10 failures, all different:
- 9 x DeveloperTipStoreTests : `failed: caught error: "localStoreUnavailable"` (testDeferredApprovalCompletesThroughTransactionListener, testDisabledStoreStaysHiddenEvenWhenStoreKitHasProducts, testForegroundRefreshAfterSwitchingStorefrontRejectsStalePrice, testLocalizedOffersCanBePurchasedRepeatedlyAndAreFinished, testMismatchedPurchaseCannotTriggerThanks, testProductionTipsUnlockAndAccumulateBadgesAcrossDevicesViaCloudKVS, testRefundOfFinishedTipReversesOnlyItsOwnStageAndAmount, testSecondTapAndPendingPaymentCannotStartAnotherCharge, testTestFlightNoticeAndThankYouRequireConfirmedSandboxAndNonAppReviewState)
- 1 x `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` : `Error Domain=NSURLErrorDomain Code=-1001`
Only 3 keychain lines remain in the whole log, and they are warnings, not test failures: `Cloud token update failed ... status=-34018` and two `Source ... credential temporarily unavailable status=-34018`. Please confirm that is expected.

Status: shard 5 (job 117) running since 22:06:59 UTC on 26d1623ca. Shards 0, 2, 3, 4 waiting.

### Suggestions
1. DeveloperTipStoreTests: these 9 tests need a StoreKit test session. Add `SKTestSession(configurationFileNamed:)` in `setUp` and include the `.storekit` configuration in the test bundle, or stub the store so the tests never touch StoreKit. Check that the `.storekit` file is a member of the PrimuseTests target and present in the staged `Debug-iphonesimulator` bundle.
2. If StoreKit cannot work in the CI simulator, use the same skip guard these tests already use for sandbox-only cases. Two tests in shard 1 skipped cleanly, so the pattern exists.
3. RoutedServerPlaylistForwardingTests dual address: the test waits on a local server and hits -1001. Shorten the wait and assert on the first response, or raise the stub server's timeout.
4. The 3 remaining `status=-34018` warnings: if they come from the production token store on an unsigned test host, either sign the host as well, or silence them in test mode so they do not look like regressions.
5. Wait for shards 0, 2, 3 and 4 on this commit. The real-code list from N6 (AdaptiveTransitionTests, ServerPlaylistDescriptionTests, MediaRemoteCommandTests, LibraryPortableArtworkTests, AlbumMetadataTests) may still be there.

--- next: M2/M3/M4/M5/M6/M7 from Muse ---

---

## N6 - 2026-12-31 01:49 Dubai (2026-12-30 21:48 UTC) - Buffy: all six shards of 51a157170 are in, shard 5 mixed

All six shards of 51a157170 failed. Shard 5 (job 102) ran 21:23:18 to 21:44:56 UTC, 21.5 minutes, 14 test cases failed. No hung test.
Environment class: AliyunTokenLoginTests 2 tests, CloudCacheLinkBackfillTests 1, CloudTokenManagerRefreshPropagationTests 1 with `credentialReadFailed(-34018)` and `tokenPersistenceFailed`; SlowServerSongRadioTests with `Task created in a session that has been invalidated (NSGenericException)`; ServerPlaylistDescriptionTests testPermissionFallback... with `CancellationError()`.
Real-looking: AdaptiveTransitionTests (3 tests, lines 453, 826, 827, 896, 899, 942, 943); ServerPlaylistDescriptionTests testReorderService... (SubsonicRatingTests.swift:1241, 1244, 1245, 1254); LibraryPortableArtworkTests (LibraryPortableArtworkTests.swift:1327 and testLocalNowPlayingReadsEmbeddedCoverWithoutAudioCache); LibraryFolderNavigationTests (LibraryFavoritesStoreTests.swift:984); PlayerLyricsColorPreferencesTests (:736).
Totals on 51a157170: shard 0 26 failures, shard 1 12, shard 2 54, shard 3 5, shard 4 2, shard 5 14. Most were the keychain -34018 family, now fixed by P23.
