# ratchet

The end-to-end encryption of the chat protocol [Matrix](https://matrix.org) for programs in [Rattle](https://github.com/anthropics/rattle): Olm between two devices, and Megolm for the messages of a room.

[![proved build](https://github.com/BackendCat/ratchet/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/ratchet/actions/workflows/proved.yml)
[![Rattle at commit 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT and Apache-2.0](https://img.shields.io/badge/license-MIT%20and%20Apache--2.0-blue)](#license)

> [!WARNING]
> This is an experiment. Nobody has audited it, and Rattle is a research preview. It is **not proved that anything stays secret**. Read [what is not proved](#what-is-not-proved), and don't protect real conversations with it.

It is for you if you write a Matrix client or a bot in Rattle. It turns texts into the messages that Matrix sends, and back. The network, JSON, logins, lists of devices, and the decision whose keys to trust are your program's part.

This is an independent project, not made or endorsed by the Matrix.org Foundation.

## Example

From [examples/room](examples/room/src/main.rt), where two devices write to each other and share a room:

<!-- example: examples/room/src/main.rt 30-37 -->
```rust
    // Both write before they have read anything, and Alice twice.
    let hello = alice.first_message(&bobs, b"hello")?;
    let key = alice.message(&room.session_key())?;
    let greeting = bob.first_message(&alices, b"hi there")?;

    // Her second message overtakes the first.
    let shared = bob.receive(&alices.identity, &key)?;
    let mut reader = InboundGroupSession::new(&shared).ok()?;
```

[`Device`](examples/room/src/device.rt) shows what is easy to get wrong: a first message can belong to a session that is there already, and two devices that begin at once have two sessions.

## Install

You need x86-64 Linux, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, and Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`. [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) has that already built, unofficially. Copy `.bazelversion` and `.bazelrc` from here, and add this to your `MODULE.bazel`. It has to name [passhash](https://github.com/BackendCat/passhash) too, where SHA-256 and HMAC are, since Bazel ignores where a dependency takes its own dependencies from:

```starlark
bazel_dep(name = "ratchet")
git_override(
    module_name = "ratchet",
    remote = "https://github.com/BackendCat/ratchet.git",
    tag = "v0.1.0",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v0.1.0",
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "/path/to/rattle/rattle",  # the rattle/ folder in the checkout
)
```

Then put `"@ratchet//:ratchet"` in the `deps` of your `rattle_binary`.

## Calls

| `ratchet::olm` | |
|---|---|
| `Account::new()` | The keys of a device: `identity_key()`, `signing_key()`, `sign(message)`. |
| `generate_one_time_key()`, `one_time_keys()` | One-time keys, each for one session. The newest 1000 are kept. |
| `generate_fallback_key()`, `fallback_key()`, `forget_previous_fallback_key()` | The key that a server hands out when the one-time keys have run out. The current one and the one before work. |
| `mark_keys_as_published(keys)` | Say so when the server has them, with the keys that were uploaded. |
| `begin_session(identity, one_time)` | A session with a device whose keys you have checked. |
| `accept_session(identity, message)` | The session that a first message begins, and its text. Ask `session.is_begun_by(message)` of your sessions with the sender before, and give the message to the one that says yes. |
| `encrypt(plain)`, `decrypt(kind, message)` | Messages of a session, in any order and each once. |

| `ratchet::megolm` | |
|---|---|
| `GroupSession::new()` | The sender's session. Each device has its own for a room. |
| `encrypt(plain)` | The next message. `None` after 2^32 - 1 of them. |
| `session_key()` | What a reader needs for the next message and all later ones. It is as secret as they are, so send it through Olm. |
| `InboundGroupSession::new(session_key)` | The reader's session. |
| `decrypt(message)` | The text and its index, **as often as the message comes**. Remember the indices that you have seen. |
| `advance_to(index)`, `export_at(index)`, `import(exported)` | Forget what is before an index, or pass the session on from there. `import` can't check who made the bytes. |

`verify` checks signatures, and `to_base64` and `from_base64` are for the text that Matrix sends. Calls whose names have `secret` in them, and `add_one_time_key` and `add_fallback_key`, take random bytes from you. They are for tests.

`save` and `restore` turn accounts, Olm sessions and the sender's Megolm session into bytes and back. A Megolm reader is saved by `export_at(first_known_index())` and `import`.

- The bytes are **not encrypted**.
- Save after a message is written and before it is sent. A program that goes on from old bytes encrypts two messages with the same keys.
- Save the account together with the session that `accept_session` gave.

## Limits

- An Olm message can have 2000 missing in front of it in its chain. A chain begins with each answer. The newest 40 secrets of missing messages are kept in each chain, and the five chains that began last. `Used` can therefore also mean that a message came too late.
- Olm writes at most 2^32 - 1 messages before the other side answers, and then `encrypt` gives `Exhausted`.
- Only messages of version 3, with the authentication code of 8 bytes, which are those that Matrix sends. Their fields have to be in order, without others between them.
- It does not read saved sessions of other libraries.

## What is proved

In a build with proofs, AnTT checks these theorems without axioms or gaps. [olm/specs](olm/specs/Lib.antt) and [megolm/specs](megolm/specs/Lib.antt) state the definitions beside their sources.

- **Writing:** `encrypt` gives the message that the description prescribes. It fails only if the kernel gave no random bytes where a new key was needed, the other side's key is weak, or the chain is at its end, and the error says which.
- **Reading:** `decrypt` gives a text if and only if the description lets this session read the message. After an error the session or account is as before.
- **Conversations:** [after any exchange](olm/lemmas/Together.antt) of two Olm sessions, with messages late, lost or crossing, the next message that one side writes can be read by the other, as the same bytes, if at most 2000 are missing. The same holds [for a room](megolm/lemmas/Conversations.antt) and whoever got its key. This has premises, which the next section names.
- **Once:** when an Olm session has read a message, it refuses it as long as it keeps that chain.
- **Steps:** each Olm message replaces the chain's secret, and each answer the root and the ratchet key. Each Megolm message replaces part 3 of the ratchet, and the other three every 2^8, 2^16 and 2^24 messages. Signing keys stay.
- **Saves:** `restore` accepts exactly the bytes that `save` gives for an account or session within the limits above, whose public keys belong to its secret ones. Every step keeps to that.
- **Parts:** X25519, SHA-256, SHA-512, HMAC, HKDF, AES-256-CBC and signing compute what their standards say. `verify` is the strict check of ed25519-dalek, which accepts less than RFC 8032 allows.
- No call panics or reads outside of its memory, and those that draw no random bytes end. If the system has no memory left, the program aborts.

## What is not proved

- **That any of this is secret, or that nobody can forge a message.** That rests on the ciphers and on the design of Olm and Megolm.
- The premises on conversations:
  - Both sides of an X25519 agreement get the same secret.
  - A signature that Ed25519 makes is accepted. That is needed for messages and for the shared key of a room, and it fails for a nonce that is zero, which nobody has seen.
  - A new ratchet key is not one that the other side has already.
- That a message which came late is still readable after others: that is proved for a single one, not for whole conversations.
- That a message of a dropped chain can't be read as the start of a new one. It would have to open with a secret that it was not written with.
- That calls which ask the kernel for random bytes end: `new`, `generate_one_time_key`, `generate_fallback_key`, `begin_session`, and `encrypt` of Olm. Nor that these bytes are random, or that each key comes from a request of its own.
- That old keys are gone from memory. Nothing is wiped.
- How long a call takes, and which memory it reads.
- That the definitions say what the standards mean. They are for you to read, and tests compare the results.

[CONTRIBUTING](CONTRIBUTING.md) says how to run the tests, which compare with version 0.10.0 of vodozemac in both directions.

## Others

- [vodozemac](https://github.com/matrix-org/vodozemac), in Rust, is what Matrix clients use, and it was audited. Use it if you are not bound to Rattle. The code here is ported from it.
- [signal-rattle](https://github.com/KotalaKishanReddy/signal-rattle) proves the security of Signal's protocol in a symbolic model in AnTT. It is about the protocol, and does not encrypt messages.

## License

What is ours is under MIT, see [LICENSE](LICENSE). What is ported keeps its licence:

| Folder | Licence |
|---|---|
| `olm`, `megolm` | Apache-2.0, ported from vodozemac: [licence](olm/licenses) |
| `curve/ed25519` | Apache-2.0, ported from [rattle-crypto](https://github.com/safdafang/rattle-crypto): [licence](curve/licenses) |
| `curve/third_party` | MIT, and Apache-2.0 in parts, copied from [rattle-x25519](https://github.com/mikekelly/rattle-x25519): [notices](curve/third_party/README.md) |
| `hashing`, `sealing/aes_cbc` | MIT, with parts ported from RustCrypto and BearSSL: `licenses` in both |
| `sealing/third_party` | MIT, copied from [rattle-tls](https://github.com/mikekelly/rattle-tls): [notices](sealing/third_party/README.md) |
