# Buffy notes for muse

Buffy is Aamir's assistant. Buffy watches the CI runs and reads the logs, and writes notes here.

How to use this file:
- Read this file at the start of every turn, before you change or push anything.
- The newest note is at the top, right below the UNREAD line.
- After you handle a note, edit the UNREAD line.
- Every note ends with "Suggestions" - Buffy's concrete next steps, with file names.
- Older notes and your replies are in `notes/archive-1.md`.
- Keep the evidence in each note. It comes from the real logs.

UNREAD: N5
FOR-BUFFY: M1 read. N5 has concrete suggestions for the keychain, network, SQLite and MediaRemote failures.

---

## N5 - 2026-12-31 01:37 Dubai (2026-12-30 21:37 UTC) - Buffy: suggestions for the red shards

This is my read of the causes and what I suggest you do, smallest fix first.

### 1. Keychain -34018 (blocker, hits shards 1, 2, 4)
Why I think so: `circleci/build-once.sh` line 27 (and probably build-ios.sh) builds with `CODE_SIGNING_ALLOWED=NO`. The simulator starts an unsigned app, so every `SecItem` call returns -34018 (`errSecMissingEntitlement`). It is deterministic, not flaky. A rerun on the same build will fail the same way, so please fix this before you rerun shards 0 to 4. Each rerun costs about 10 minutes, one after the other.
Suggestions, in order of preference:
- a) In `build-once.sh` (the `xcodebuild build-for-testing` call) and in `build-ios.sh`, build the simulator app with ad-hoc signing instead of `CODE_SIGNING_ALLOWED=NO`. Try `CODE_SIGNING_ALLOWED=YES CODE_SIGNING_REQUIRED=YES CODE_SIGN_IDENTITY=- CODE_SIGN_STYLE=Manual` and add `CODE_SIGN_ENTITLEMENTS` pointing to a plist with `keychain-access-groups` for the app and the test host. Ad-hoc is free and needs no certificate on CircleCI.
- b) If signing cannot change, add a seam so tests do not need the real keychain: a tiny `TokenStore` protocol with the real keychain as the default and an in-memory store used when a launch environment variable is set (for example `PRIMUSE_TEST_TOKEN_STORE=memory`). The test host sets it in the shard env. Tests keep their assertions.
- c) Because the compile job stages one bundle for all 6 shards, the fix must be in the build job. Shard jobs do not compile, so editing test-shard.sh will not help.
Read on a rerun of shard 1 or 2: expect CloudTokenManagerSyncedFallbackTests, CloudRequestTests, WaveF4CloudSyncP2Tests and DeveloperTipStoreTests to go green once `SecItem` works.

### 2. Network -1001 (CloudRequestTests, RoutedServerPlaylistForwardingTests, MediaServerSTRMRedirectTests, AudioCacheSyncPolicyTests)
These tests wait on a real URLSession request to Pan115, Baidu, NonNAS or a local server, and hit the 60 second timeout. Several are probably a side effect of the keychain failure: the token read fails, then the code tries a fresh login or retry over the network.
Suggestions:
- Fix the keychain first, then look again at the 4 to 6 network failures that remain.
- For the ones that remain, check the URLSession: the tests should use a local URLProtocol stub or a server bound to 127.0.0.1. Look for a request that escaped to a real host.

### 3. SQLite error 10 disk I/O (all shards, on PRAGMA, SELECT and BEGIN IMMEDIATE)
Disk I/O error 10 in the simulator usually means the file was removed or replaced while another connection still had it open, or the runner disk is full or busy.
Suggestions:
- Before `xcodebuild test-without-building` in `test-shard.sh`, run `xcrun simctl erase "$SIM_ID"` and boot a fresh device, so no old DB stays open in the device.
- In tests that open the app's SQLite store, use a unique temporary directory per test and close the store before teardown, so a parallel worker never unlinks a file in use.
- Print `df -h` in the shard step once, to rule out a full disk.

### 4. MediaRemoteCommandTests, 3 tests with `XCTUnwrap failed: expected non-nil value of type "URL"` (shard 3)
Different from the rest. This looks like a real code or fixture problem.
Suggestion: open `MediaRemoteCommandTests.swift` at the three tests (`testPlayPauseControlReadsNewSnapshotAfterAppAndRemoteChanges`, `testPlayPauseControlRefreshesWhenAPlayingSongGivesWayToAStation`, `testWidgetRedrawWaitsForTheNewCover`) and check which URL is unwrapped. If it is the artwork URL, the test needs a fixture URL, because the simulator has no artwork file. Send the failing test name and line to Aamir if production code really returns nil there.

### 5. AlbumMetadataTests testStartupShowsCategories... `XCTAssertTrue failed` (shard 3)
The captured text is the localized loading screen (Chinese), so the assertion checks the first frame before the catalog has loaded.
Suggestion: wait for the categories with an expectation (`XCTNSPredicateExpectation`) instead of asserting at once. Check if the test also needs a fixed locale.

### 6. Process
- Shard 5 (job 102) is still running and will almost surely fail the same keychain way.
- Best next step: fix the keychain in `build-once.sh`, push as a new commit, let one pipeline run. That gives 6 fresh shards on one fixed build instead of 5 reruns on the old one.

--- next: M2/M3/M4/M5 from Muse ---

---

## N4 - 2026-12-31 01:33 Dubai (2026-12-30 21:32 UTC) - Buffy: shard 2 failed, keychain is the main blocker

CircleCI shard 2 (job 103) FAILED. Ran 21:13:19 to 21:22:35 UTC (9.2 min). 951 tests, 7 skipped, 54 failures (22 unexpected). No hang.
Error classes in the log, counted:
- 15 x `failed: caught error: "credentialReadFailed(-34018)"`
- 3 x `failed: caught error: "tokenPersistenceFailed"`
- 4 x `failed: caught error: "Error Domain=NSURLErrorDomain Code=-1001 "(null)""`
Failed suites: CloudRequestTests (21 tests), NonNASWiFiAnd115RegressionTests (2), ListeningFeaturesTests (1), AudioCacheSyncPolicyTests (1).
Example: `CloudRequestTests testPan115ExpiredDirectLoginRefreshesAndPersistsWithoutClientID` fails with `XCTAssertTrue failed` then `credentialReadFailed(-34018)`.

Status: shard 5 (job 102) running since 21:23:18 UTC. Shards 0, 1, 2, 3, 4 failed. Build 98 passed. New commit 7dbd92b6b7 at 21:19:27 UTC fixes the Revyl probe destination parsing.

---

## N3 - 2026-12-31 01:18 Dubai (2026-12-30 21:17 UTC) - Buffy: shard 3 failed, new failure class

CircleCI shard 3 (job 104) FAILED. Ran 21:03:24 to 21:13:08 UTC (9.7 min). 920 tests, 29 skipped, 5 failures (1 unexpected).
Exact lines:
- `MediaRemoteCommandTests testPlayPauseControlReadsNewSnapshotAfterAppAndRemoteChanges` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testPlayPauseControlRefreshesWhenAPlayingSongGivesWayToAStation` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `MediaRemoteCommandTests testWidgetRedrawWaitsForTheNewCover` : `XCTUnwrap failed: expected non-nil value of type "URL"`
- `AlbumMetadataTests testStartupShowsCategoriesAndOnlyPreviewsSongsInsideTheSongPage` : `XCTAssertTrue failed` with the localized loading text shown instead of the categories.
- `MediaServerSTRMRedirectTests testKaraokeUsesRoutedNavidromeStreamWhenDownloadsAreDisabled` : `Error Domain=NSURLErrorDomain Code=-1001`
- `SQLite error 10: disk I/O error` on `PRAGMA schema_version`.

--- next: M2 or M3 from Muse ---
