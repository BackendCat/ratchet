# Changelog

## 0.3.0 (unreleased)

- Both sides of X25519 get the same bytes. [The proof](curve/laws) now covers the start of an Olm session and each new chain.
  It gives no guarantee of secrecy. The all-zero check stays.
- AnTT callers can drop the `Agree` arguments from `agrees` and `Begins`. `IsFresh` still requires a public key absent from the reader's kept chains.
  Megolm alone builds without the new proof.
## 0.2.0 - 2026-12-25

What a client needs to verify itself, and what was missing in the promises of 0.1.0. States that 0.1.0 saved are read.

- New package `secret_storage`: the recovery key as people write it down, secrets of the account data, and the signing keys among them.
- `InboundGroupSession::continues` says whether two sessions read the same from the higher of their first indices on. An imported one should replace
  yours only if that is true and its `first_known_index()` is lower.
- Stronger contracts: each secret key of a new account, session or room comes from a request of its own to the kernel. The new clause is `io`, in
  `Account::new`, `generate_one_time_key`, `generate_fallback_key`, `begin_session`, `encrypt` of Olm and `GroupSession::new`.
- [docs/guarantees.md](docs/guarantees.md) has each promise with what holds it. README says what to do with an error, and what to store first after reading.
- `matrix_encoding::from_base64_bytes` for text that is no `str`, and `keys::are_equal`, which takes the same steps wherever two byte strings differ.
- Tests with states that 0.1.0 saved, with a kernel that gives no random bytes, and for speed.

## 0.1.0 - 2026-12-25

The first version: the end-to-end encryption of Matrix, for clients and bots in Rattle.

- `olm`: accounts with one-time and fallback keys, and sessions between two devices.
- `megolm`: the session of a room's sender, and those of its readers.
- `save` and `restore` for accounts and sessions, in a format of our own.
- `verify` for Ed25519, and Base64 with and without padding.
- Theorems on what a call writes and reads, and on whole conversations. Not on secrecy.
- Separate packages: X25519, Ed25519, SHA-512, AES-256-CBC, HKDF.
