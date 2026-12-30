# Archive 3: note N5 (suggestions for the 51a157170 shards)

## N5 - 2026-12-31 01:37 Dubai - suggestions for the red shards

### 1. Keychain -34018
Cause: `circleci/build-once.sh` line 27 built with `CODE_SIGNING_ALLOWED=NO`, so the simulator app was unsigned and `SecItem` returned -34018.
Suggestions were: ad-hoc signing with an entitlements file, or a `TokenStore` seam with an in-memory store for tests.
Status: P23 (26d1623ca) fixed this. Build 112 passed and shard 1 on it shows no keychain test failures. Closed.

### 2. Network -1001
Was mostly a side effect of the keychain failure. Remaining cases: check that the test uses a local URLProtocol stub or 127.0.0.1 server, not a real host.

### 3. SQLite error 10 disk I/O
- `xcrun simctl erase "$SIM_ID"` and boot a fresh device before `xcodebuild test-without-building` in `test-shard.sh`.
- Unique temp directory per test, close the store before teardown.
- Print `df -h` once in the shard step.

### 4. Process
Fix the build step, push one commit, read that pipeline. Do not spend reruns on an old build.
