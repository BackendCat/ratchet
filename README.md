# ratchet

The end-to-end encryption of the chat protocol [Matrix](https://matrix.org) for [Rattle](https://github.com/anthropics/rattle) programs: Olm between two devices, Megolm for the messages of a room. What it computes is proved equal to a definition of both, written out in [olm/specs](olm/specs) and [megolm/specs](megolm/specs) beside their public descriptions. That it keeps anything secret is not proved.

> [!WARNING]
> This is an experiment. Nobody has audited it, and Rattle is a research preview. Read [what is not proved](#what-is-not-proved), and don't protect real conversations with it.

## Example

[examples/room](examples/room/src/main.rt) has two devices and a room in one process. Alice begins an Olm session with Bob and sends the key of the room through it:

```rust
let mut session = account.begin_session(&to.identity, &to.one_time).ok()?;
session.encrypt(&room.session_key()).ok()
```

Bob opens it, and can read the room from then on:

```rust
let (_, key) = account.accept_session(from, &message.bytes).ok()?;
InboundGroupSession::new(&key).ok()
```

Then one message is late, one is lost, one comes twice, and one is changed on the way:

```text
0: first
2: third
1: late
4: twice
4: seen already
not read: Signature
```

## Calls

| `ratchet::megolm` | |
|---|---|
| `GroupSession::new()` | The sender's session. Each device has its own for a room. |
| `encrypt(plain)` | The next message. `None` after 2^32 - 1 of them. |
| `session_key()` | What a reader needs for the next message and all later ones. It is as secret as they are, so send it through Olm. |
| `InboundGroupSession::new(session_key)` | The reader's session. |
| `decrypt(message)` | The text and its index, in any order, **and as often as the message comes**. Remember the indices that you have seen. |
| `advance_to(index)`, `export_at(index)`, `import(exported)` | Forget what is before an index, or pass the session on from there. `import` can't check who made the bytes. |

| `ratchet::olm` | |
|---|---|
| `Account::new()` | The keys of a device: `identity_key()`, `signing_key()`, `sign(message)`. |
| `generate_one_time_key()`, `one_time_keys()`, `mark_keys_as_published()` | One-time keys, each for one session. The account keeps the newest 100. |
| `begin_session(identity, one_time)` | A session with a device whose keys you have checked. |
| `accept_session(identity, message)` | The session that a first message begins, and its text. The one-time key is gone afterwards. |
| `encrypt(plain)`, `decrypt(kind, message)` | Messages of a session, in any order and each once. |

After an error, a session or an account is as it was before.

`save` and `restore` turn accounts, Olm sessions and the sender's Megolm session into bytes and back. A Megolm reader is saved by `export_at(first_known_index())` and `import`. The bytes are **not encrypted**. Save after each message, and never go on from old bytes: the same keys would then encrypt two messages.

Calls whose names have `secret` in them take the random bytes from you. They are for tests. All others draw them from the kernel.

`to_base64` and `from_base64` are for the text that Matrix sends. Checking whose keys they are is up to your program, with `verify` for the signatures. Logins, rooms, lists of devices, comparing emoji, key backups and cross-signing are not here either.

## Limits

- A message can come up to 2000 places after the newest one of its chain. Of those that are missing, a chain keeps the last 40 readable, and a session keeps five chains. Older ones are lost. vodozemac does the same.
- Only messages with the 8-byte authentication code (version 3), which are those that Matrix sends. No fallback keys, and no saved sessions of other libraries.

## What is proved

AnTT checks these theorems without axioms or gaps, in a build with proofs.

- `encrypt` gives the message that the description prescribes, and `decrypt` gives a text if and only if the message is one that the description lets this session read.
- What one side writes, the other reads as the same bytes, also when messages before it are lost or late, within the limits. This needs two facts that are premises: that Ed25519 accepts the signatures that it makes, and that both sides of an X25519 agreement get the same secret.
- After an Olm session has read a message, it has no secret for it any more, and refuses it as long as it keeps that chain.
- After an error, nothing has changed.
- After a step, a session holds the new keys and not the old ones, apart from the secrets of missing messages.
- `restore` accepts the bytes that `save` gives, and gives back the same session.
- X25519, Ed25519, SHA-256, SHA-512, HMAC, HKDF and AES-256-CBC compute what their standards say. No call panics, reads outside of its memory, or runs forever. (If the system has no memory left, the program aborts.)

## What is not proved

- **That any of this is secret, or that nobody can forge a message.** That rests on the ciphers and on the design of Olm and Megolm.
- The two premises above. Tests against other implementations cover them.
- That a message of a dropped chain can't be read as the start of a new one. It would have to open with a secret that it was not written with.
- That old keys are gone from memory. They are not in the session any more, but nothing overwrites the memory that held them.
- How long a call takes, and which memory it reads. The code avoids branches on keys, but nothing checks that.
- That the kernel's random bytes are random, and that the definitions in the `specs` folders say what the standards mean.

## Tests

`tests/run.sh` builds the calls without proofs. It compares them with [vodozemac](https://github.com/matrix-org/vodozemac) in both directions, in long random conversations with messages that are late, lost, repeated or changed, and with sessions that are saved and restored on the way. It also checks vectors of RFC 7748, RFC 8032 and libolm, and every cut and every flipped bit of some messages and keys.

## Sources

Olm and Megolm are ported from vodozemac (Apache-2.0), and their contracts are from the [public descriptions](https://gitlab.matrix.org/matrix-org/olm/-/tree/master/docs). X25519 is [rattle-x25519](https://github.com/mikekelly/rattle-x25519) (MIT), [copied](curve/third_party/README.md). Ed25519 is ported from [rattle-crypto](https://github.com/safdafang/rattle-crypto) (Apache-2.0). SHA-256 and HMAC are from [passhash](https://github.com/BackendCat/passhash). Notices are in the `licenses` folders and beside the copies.
