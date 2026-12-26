# Upgrading to ratchet 1.x

In 1.x the public names, types, signatures and error cases exported by
`@ratchet//:ratchet` stay compatible, as do saved bytes and message formats.
From 0.4.1, change the [pin](first-use.md) to `v1.0.0` and rebuild your
program and proofs. If you name passhash yourself, use `v1.0.0`.
No conversion is needed.

## Recovery keys

* Parse with `secret_storage::StorageKey::from_text(text, None)`.
  Err(KeyError::Text) means the text failed. Ok means a possible key.
* With a stored KeyCheck, call `key.checked_by(&check)`. It consumes
  the parsed key and returns Result<StorageKey, KeyError>. Check means
  invalid fields. OtherKey means well-formed fields that do not match.
  The one-step `from_text(text, Some(&check))` keeps that order.
  `key.check()` creates new fields. Never substitute these for stored ones.
* Keep `to_text`, KeyCheck (iv, mac), Sealed (iv, ciphertext, mac)
  and `open`. OpenError distinguishes Malformed from Code. Confirm the
  recovered signing key against the published key. A storage check alone
  does not authenticate the account or the IV of a sealed secret.

## Files and messages

Olm Account and Session and Megolm GroupSession retain save/restore.
InboundGroupSession keeps export_at/import. Read individual states and
messages from 0.1 onward directly. Keep each sending session's own reader.
The sender alone cannot recover messages it has already written.
An earlier room key can still restore access to them.
Storage text and fields work from 0.2 onward.

Device::restore accepts `ratchet-device 1` from 0.4 onward. OtherVersion
means a different header. An empty file, invalid UTF-8 or a body that
cannot be decoded gives Damaged. Keep the original on either error.
A successful restore does not show that a file is current or authentic.
For 0.3 example files see [read-only history](storing.md#files-of-older-versions).
Never resume a writer from an old copy. Pending::saving, Saving::file
and Saving::saved stay. Report success only after durable replacement
under one lock. On uncertainty reopen the latest committed state.

A Device can install an earlier compatible reader automatically and
keeps letters containing room keys. If older messages must stay forgotten,
use the [individual calls and a persistent cutoff](storing.md#keeping-only-part-of-a-room).
Check the cutoff before opening a backup or exporting history.

## Proof imports

Proofs using `Rattle.megolm.specs.Lemmas.Conversations` keep `own-reads`
and `member-reads`. Depend directly on `@ratchet//megolm`. Their signature
premise stays. No promise of secrecy from these lemmas, disk durability,
foreign session formats, generated goals, tactics or a compiler ABI.
