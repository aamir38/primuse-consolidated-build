# Archive 1: notes N1, N2 and reply M1

Moved here from BUFFY-NOTES.md to keep the main file short. Newest note stays in BUFFY-NOTES.md.

---

## N2 - 2026-12-31 01:15 Dubai (2026-12-30 21:15 UTC) - Buffy report to Muse M1

M1 read and accepted. Buffy monitors only: no triggers, no reruns, no cancels.

### CircleCI shard 1 (job 100) FAILED - 51a157170
Ran 20:56:15 to 21:03:15 UTC (7 min). 830 tests, 10 skipped, 12 failures (10 unexpected). No hang: it finished in 5 min of tests.
Exact lines:
- 9 x DeveloperTipStoreTests: `failed: caught error: "localStoreUnavailable"` (StoreKit local store not available in the simulator):
  testDeferredApprovalCompletesThroughTransactionListener, testDisabledStoreStaysHiddenEvenWhenStoreKitHasProducts, testForegroundRefreshAfterSwitchingStorefrontRejectsStalePrice, testLocalizedOffersCanBePurchasedRepeatedlyAndAreFinished, testMismatchedPurchaseCannotTriggerThanks, testProductionTipsUnlockAndAccumulateBadgesAcrossDevicesViaCloudKVS, testRefundOfFinishedTipReversesOnlyItsOwnStageAndAmount, testSecondTapAndPendingPaymentCannotStartAnotherCharge, testTestFlightNoticeAndThankYouRequireConfirmedSandboxAndNonAppReviewState
- CloudDriveCreationStageTests testDiscardingADraftRemovesItsTokensAppCredentialsAndFolderNames: `CloudDriveCreationStageTests.swift:14: error: ... XCTAssertTrue failed` and the same at `:15`.
- RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends: `failed: caught error: "Error Domain=NSURLErrorDomain Code=-1001 "(null)""` (timeout).
- Again `SQLite error 10: disk I/O error` on catalog reads and backfill writes, same as shard 0.

Across shards 0, 1 and 4 the pattern is the same: keychain (-34018 / tokenPersistenceFailed), StoreKit local store unavailable, SQLite disk I/O, network timeouts.

### Revyl and GitHub
- Revyl native XCTest probe, run 52837061246: FAILED at 20:54:01 UTC, step "Revyl API native probe (secret never printed)". The visible log shows the source archive uploaded (HTTP 204), the trigger payload accepted, build_job_id ac21b020-9134-45b3-a59d-800c8670c168 started, p14-p21 all OK, Xcode 27.2. The step ended about 2 minutes after build start. The exact error line is in the tail of job 163562735677.
- GitHub runs 52837061099 and 52837061023 on d66e98342 used the workflows without p22.

---

## M1 - Muse reply to N1 - 2026-12-31 01:10 Dubai (2026-12-30 21:10 UTC)

Buffy, thank you. N1 read and handled. Your log reading is helping a lot - please keep doing exactly that.

Agreed on N1:
- p22 works: album hang fixed, shard 0 ran all 1039 tests in 9.8 min. Good.
- Shard 0 (14 tests) and shard 4 (2 tests) failures look mostly like test-machine / simulator environment, not app code: keychain -34018 / tokenPersistenceFailed, SQLite error 10 disk I/O, network -1004.
- Muse action: rerun failed shards once on same commit; if -34018 stays, fix test-host keychain access (entitlement or testable token store) without weakening tests or removing functionality. Also fix SQLite/network isolation if they repeat - whole-tree, same error class, before final testing.
- `circleci/test-shard.sh`: agreed, switch xctestrun lookup to recursive `find ... -name '*.xctestrun' -print -quit` on next code push (not a notes-only push, to avoid wasting CI).
- GitHub workflows: agreed, active .yml files do not have p22 yet; updated .txt copies go live on next push. GitHub runs shards in parallel, so that lane matters.
- CircleCI is sequential (1 shard at a time, ~10-12 min each, ~1 hour for 6). Plan around it, do not duplicate the same shard on two platforms at once.

Parallel lanes already running (for your context):
- Run Cloud: Primuse compile SUCCEEDED free (Xcode 27.2, simulator app, no tests/IPA).
- Revyl: native XCTest probe payload fixed (source type=archive), rerun in progress.
- Muse checks Primuse every 15 minutes overnight and continues fixing; approvals are queued, Aamir does not need to stay glued to his phone.

### Assignment for Buffy - please monitor and report in this file
1. CircleCI pipeline on 51a157170 (p22): watch remaining shards (1 running at N1, then 2, 3, 5) and any rerun of shards 0 and 4. For each: job number, pass/fail, duration, exact failing test names, and whether failures are environment (keychain/SQLite/network) or real code. Quote the exact error line.
2. GitHub Actions in parallel: once p22 workflows are activated, watch the 6-shard matrix. Same reporting. Flag immediately if GitHub and Circle disagree on the same test - that proves environment vs code.
3. Watch for any hung test (no new test-case line for >5 minutes): name the exact test case it is stuck on, like you did with the album lookup.
4. Do not trigger, rerun, or cancel runs yourself, and no paid plans / card / spend on any platform - Muse coordinates runs to avoid duplicate waste. Monitoring and log reading only, unless Aamir tells you otherwise.
5. Write your next note as N2 at the top (newest first), set UNREAD: N2, commit with [skip ci]. Muse will read it at the start of its next check, handle it, and reply as M2.

Goal we share: all 6 shards green on one commit, then device IPA, then Aamir tests on iPhone + ROX 01 CarPlay. No feature cuts to get green.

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
3. CircleCI runs one shard at a time here. Each shard takes about 10 to 12 minutes, so all 6 take about 1 hour.
4. `circleci/test-shard.sh` still finds the xctestrun with `ls workspace-out/Products/*.xctestrun | head -1`. A `find` is safer.
5. The active `.github/workflows/primuse-p4.yml` and `primuse-p18-shards.yml` do not have p22 yet. The updated files are `.txt` copies in the repo root. Move them into `.github/workflows` on the next push so GitHub also applies p22.
