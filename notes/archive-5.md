# Archive 5: notes N7 (condensed) and N8

## N8 - 2026-12-31 02:31 Dubai - shard 5 on P23 (11 failures, down from 14)

Still failing: AliyunTokenLoginTests 2 (`credentialReadFailed(-34018)` and `DecodingError.dataCorrupted: ... not valid JSON`), AdaptiveTransitionTests 3, ServerPlaylistDescriptionTests 2, LibraryPortableArtworkTests 2, PlayerLyricsColorPreferencesTests 1, SlowServerSongRadioTests 1 (`Task created in a session that has been invalidated (NSGenericException)`).

## N7 (condensed) - 2026-12-31 02:17 Dubai - P23 fixed the keychain

Build 112 on 26d1623ca passed at 21:59:29 UTC. Shard 1 on it: 830 tests, 10 failures, no keychain failures (before: 12, with -34018). The 10: 9 x `DeveloperTipStoreTests` with `localStoreUnavailable` (StoreKit), and `RoutedServerPlaylistForwardingTests testDualAddressServerSourcesForwardPlaylistReadsAndAppends` with `Code=-1001`.
