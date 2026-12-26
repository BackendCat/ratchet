# Changelog

## 0.4.0 - unreleased

- A [Device](device/src/lib.rt) takes its account, sessions and queues through one save.
  A successful change returns a `Pending` without Drop. Abort it or call `saving()`.
  Only `saved(Ok(()))` after a durable write gives the device and output back.
  If the outcome is uncertain, [reopen under the lock](docs/storing.md#one-pending-change).
- [Room](examples/room/src/main.rt) writes a batch and retries the original ids and ciphertexts.
  [Bot](examples/bot/src/main.rt) handles a command whose key arrives later, across restarts.
  A client with more peers can use `Pending` with its own file.
- The [history theorem](docs/design-0.4.md) covers repeated saves, failure and restart from the
  latest copy. It assumes an honest store. Restoring an old writer can still reuse keys.
- The immediate Olm and Megolm calls remain available as sharp calls for migration.
  The bytes of accounts, sessions and exported readers from 0.1 through 0.3 are unchanged.
  The example device reads its earlier file and writes version 2 with transaction and event ids.

## 0.3.0 - 2026-12-26

A program that followed the README could lose the history of a room that it wrote itself. Two changes break the build of a program for 0.2.0, on purpose. States
that 0.1.0 and 0.2.0 saved are read, and 0.2.0 reads those of 0.3.0.

- **`GroupSession::new` gives a pair: the session, and your own reader of it.** Write `let (session, reader) = GroupSession::new()?;`, and save the reader by
  `export_at(0)` before the first message. In 0.2.0 you had to make it yourself from `session_key()` before the first `encrypt`. If you did that, use the new
  one in its place. If you did not, your device can't read what it wrote in rooms before, and no version can change that: take a new session for each room
  instead of the saved one. Proved: the reader reads each message that the session writes, with the premise that Ed25519 accepts its own signatures.
- **`olm::ReadError::Used` is called `Gone`.** It never meant that a message was read: one that came too late, with 40 newer ones missing too, gives it as well.
  The README said that nothing is to be done then. Now it says how to find out whether something is lost.
- New page [docs/storing.md](docs/storing.md): what a program keeps, in which order it is written before what is sent, and what happens if some of it is lost,
  comes back from a backup, or is used by two programs. **Compare your program with it:** what does it do when saving fails, when it stops before the key of a
  new room is sent, and when a message comes before its key?
- `examples/room` keeps each device in a file, goes on from it after a restart, ends when it can't save, and marks only the keys as published that the server has.
- Tests play each list of that page with a crash after every line, and the wrong orders too.
- Both sides of X25519 get the same bytes. [The proof](curve/laws) now covers the start of an Olm session and each new chain.
  It gives no guarantee of secrecy. The all-zero check stays.
- AnTT callers drop the `Agree` parts from `agrees`, `Begins` and `IsFresh`. `IsFresh` still wants a public key that is absent from the reader's kept chains.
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
