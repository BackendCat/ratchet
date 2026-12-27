# Changelog

## 1.0.1 - 2026-12-27

The setup guide clarifies dependency versions and the steps for a new caller.

## 1.0.0 - 2026-12-26

The [1.x contract](docs/stable.md) keeps public calls, types, errors,
named proof imports, saved bytes and messages compatible. From 0.4.1,
change the tag and rebuild. It now uses passhash v1.0.0.

- `StorageKey::checked_by` checks an already parsed key against stored fields.
  `from_text` still accepts an optional check in one call.
- The [archive example](docs/storing.md#files-of-older-versions) reads a copy
  of a 0.3.0 room file. The live reader refuses it because pending letters
  have no destination. Keep the original and review outstanding items.
- The [storage guide](docs/storing.md#keeping-only-part-of-a-room) explains
  how an earlier reader can restore discarded history. A Device can install
  one automatically. Use individual calls for a retention limit.

## 0.4.1 - 2026-12-26

No call, no saved state and no message changes.

- **What to do when an old copy comes back** was incomplete in [the storage guide](docs/storing.md#when-something-goes-wrong). Whoever took over only the readers
  and the texts lost, without a word, what waited for a key, what came after the backup, and what the server had not confirmed. An old message that somebody sent
  again looked new. No key was used twice. If your program follows that list, compare it with the new one. The library has not changed.
- **It needs [passhash](https://github.com/BackendCat/passhash) 0.3.0.** Name `tag = "v0.3.0"` for it in your own `MODULE.bazel`: your program's choice wins over
  ours. With an older one the build stops, since `hashing/sha2_512` is missing there.
- SHA-512, which signs and checks for Ed25519, comes from there. `@ratchet//hashing/sha2_512` still names it. Before, a program with the SHA-512 of
  both libraries did not link.
- `InboundGroupSession::decrypt` promises one thing more: a well-formed message of an earlier index whose signature is right gives `TooEarly`. The code did that before.
- [What ratchet promises](docs/guarantees.md) says that a damaged secret gives `Malformed` if its fields are no Base64 or of a wrong length, and `Code` otherwise, and that
  `Saving::file` only shows the bytes: your program writes them.

## 0.4.0 - 2026-12-26

**The new room example cannot open the device files of the 0.3.0 example.** Use the old code to read them.
One file could hold sessions with several peers, with no address on a letter that still had to go out.
The new `Device` gives `OtherVersion`. [How to keep the old data](docs/storing.md#files-of-older-versions).

The calls of `olm` and `megolm` stay the same. The individual accounts, sessions and readers saved by 0.1.0 through 0.3.0 still open.

- `ratchet::device::Device` holds the sessions with one peer. A change takes the device. A successful save report
  gives back the device and the result. Retry unconfirmed messages with their original bytes and transaction ids.
- `answer(id, texts)` queues the replies and marks one pending event in the same save. A handled event keeps a receipt
  without the text. A late key can unlock waiting messages. A contradictory key leaves the reader in place and a warning in `letters()`.
- `ratchet::Pending` gives a client with its own store the same order of calls. The [room](examples/room) and
  [bot](examples/bot) examples share a [file store](examples/local).
- In [one history](docs/history.md), each sending position released after a commit has just one text.
  This assumes a single honest store and private preparations. [What to store, and when](docs/storing.md)
  covers failed writes, copies, backups and cancelled saves.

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
