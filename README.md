# ratchet

The end-to-end encryption of the chat protocol [Matrix](https://matrix.org) for programs in [Rattle](https://github.com/anthropics/rattle): Olm between two devices, Megolm for the messages of a room, and the secret storage from which a client takes the key to verify itself.

To use it in your own Rattle project, copy the [complete example](docs/first-use.md) and build it. Before you move to a newer version, read [what can change](docs/guarantees.md#using-another-release).

[![proved build](https://github.com/BackendCat/ratchet/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/ratchet/actions/workflows/proved.yml)
[![Rattle at commit 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT and Apache-2.0](https://img.shields.io/badge/license-MIT%20and%20Apache--2.0-blue)](#license)

> [!WARNING]
> This is an experiment. Nobody has audited it, and Rattle is a research preview. It is **not proved that anything stays secret**. Read [what it does not promise](docs/guarantees.md#what-we-do-not-promise), and don't protect real conversations with it.
>
> Device files are unencrypted. Keys can remain in memory and affect conversion times. Keep one writer and never resume sending from an old copy. It can reuse keys. A device keeps room keys and can recover messages you meant to forget. See [what a backup can bring back](docs/storing.md#keeping-only-part-of-a-room).

It is for you if you write a Matrix client or a bot in Rattle. It turns texts into Matrix's messages, and back. The network, JSON, logins, lists of devices, and the decision whose keys to trust are your program's part.

This is an independent project, not made or endorsed by the Matrix.org Foundation.

## Example

A bot queues one answer to `!status` across restarts. If delivery is retried, the server must recognize the same transaction id to avoid a second delivery.

<!-- example: examples/bot/src/main.rt 49-59 -->
```rust
/// Answers what is new. The event is done and its answer waits in one save, so a restart doesn't answer twice.
#[unconfined]
fn work(mut bot: Local) -> Result<Local, Trouble> {
    while let Some(event) = bot.device().unhandled() {
        let id = event.id;
        let known = event.text.plain.as_slice() == b"!status";
        let texts: &[&[u8]] = if known { &[b"online"] } else { &[] };
        (bot, _) = bot.change(|d| d.answer(id, texts))?;
    }
    Ok(bot)
}
```

In the [whole example](examples/bot/src/main.rt), Alice's `!status` comes before the key that opens it, and the bot is stopped and started again three times. Alice gets one answer.

`Local` is [a file with a lock](examples/local/src/lib.rt) around a [Device](device/src/lib.rt). Copy the source files for it and the [bot](examples/bot/src/main.rt). Create a new file only for a new device.
A device has your account, one peer and the rooms with that peer. Each successful change takes the device and gives a `Pending`.
The compiler requires you to pass it on, submit it for saving or abort it. You get the device and the result back only by reporting a successful save.
After a save error, wait for the write and call `Local::open` again. Stop if the lock is busy.

Keep `Saving::file()` private to the store. Its bytes include the messages and the keys. Sending from them, reporting a save that failed,
using two copies or restoring an old one can reuse a key. See [what to store, and when](docs/storing.md).

**Upgrading.** From 0.4.1, rebuild with the new tag. [Calls and saved bytes](docs/stable.md) stay compatible.
Use the [read-only archive example](docs/storing.md#files-of-older-versions) for 0.3.0 room files. They lack destinations for pending letters.

In [room](examples/room/src/main.rt) two devices share a room over a bad network.

## Install

Start in an empty directory on x86-64 Linux with AVX2. You need Bash, Git, GCC, Python 3, curl, GNU tar, zstd, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, and Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`. [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) has that already built, unofficially. These lines fetch it and the bot, and let it answer:

```sh
curl -fL https://github.com/BackendCat/ratchet/archive/refs/tags/v1.0.0.tar.gz | tar -xz &&
  cd ratchet-1.0.0 && mkdir -p .cache/upstream &&
  curl -fL https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/rattle-3237c1496-linux-x86_64.tar.zst |
  tar --zstd -xC .cache/upstream &&
  bazel run //examples/bot -- "$PWD/devices"
```

It says `to Alice: online`, once. The files of both devices are then in `devices`, which has to be new for each run. The first run also checks Rattle's library. With empty caches and the older `room` example that took 7 minutes, and it takes up to 14 GiB of memory.

For a program of your own, copy `.bazelversion`, `.bazelrc` and `.bazelignore` from the unpacked release to your project root. Add this to the root `MODULE.bazel`. Replace the example path with the absolute path to the unpacked `.cache/upstream/rattle`. The root module has to name [passhash](https://github.com/BackendCat/passhash) too, where SHA-256, SHA-512 and HMAC are, since Bazel ignores a dependency's own overrides. An older passhash than 0.3.0 has no SHA-512:

```starlark
bazel_dep(name = "ratchet")
git_override(
    module_name = "ratchet",
    remote = "https://github.com/BackendCat/ratchet.git",
    tag = "v1.0.0",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v1.0.0",
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "/path/to/rattle/rattle",  # the rattle/ folder in the checkout
)
```

Then put `"@ratchet//:ratchet"` in the `deps` of your `rattle_binary`.
For Megolm alone, depend on `"@ratchet//megolm"` and use `megolm` directly.
This leaves out Olm and the proof that the two devices can read each other's letters.

## Calls

Start with `ratchet::device::Device`. It is for one peer:

| `ratchet::device::Device` | |
|---|---|
| `new()`, `restore(file)` | A new device, or the one in the file. Begin anew only if there is no file. |
| `offer()`, `was_published(keys)` | An unused, unpublished key repeats. A first letter can consume it before upload confirmation. |
| `first_letter(keys, text)`, `letter(text)`, `begin_room()` | A letter to the peer. `begin_room` queues the key of a new room, for `write` from then on. Follow the room's rotation limits. |
| `receive(identity, letter)`, `letters()` | `None` for a refused letter. Accepted letters stay as `Received::Text` or `Received::ConflictingKey`. [Report a conflict](docs/storing.md#one-peer) after saving. |
| `write(texts)`, `read(id, message)` | Messages of the room. A message without its key waits. |
| `waiting()`, `give_up(id)` | Inspect waiting messages or discard one. |
| `unhandled()`, `answer(id, texts)`, `handled(id)` | Act on a pending event once. `answer` queues the answer and marks the event in one save. Both ways of marking drop the text and keep the receipt. |
| `unsent()`, `was_sent(id)` | What to send, again with the same id and bytes, until the server confirms it. |

Authenticate the peer first. After the first accepted or queued letter, `first_letter` for another identity gives `OtherPeer` and `receive` from it gives `None`.

A `Device` retains letters and may accept an earlier room reader automatically. For a [limit on readable history](docs/storing.md#keeping-only-part-of-a-room), use the individual calls.

For more peers, put your own state into a [`Pending`](docs/storing.md#a-client-with-many-peers), and change it with the calls below. The 0.3.0 calls still work. `StorageKey::checked_by` is new in 1.0.0.
**These calls give the new state and the message at once, so nothing but your program keeps the order.** Never use them on state that another owner has too.

| `ratchet::olm` | |
|---|---|
| `Account::new()` | The keys of a device: `identity_key()`, `signing_key()`, `sign(message)`. |
| `generate_one_time_key()`, `one_time_keys()` | One-time keys, each for one session. The newest 1000 are kept. |
| `generate_fallback_key()`, `fallback_key()`, `forget_previous_fallback_key()` | The key for when the one-time keys have run out. It and the one before work. |
| `mark_keys_as_published(keys)` | Call it once the server has these keys. Save the account [before you upload them](docs/storing.md#step-by-step), too. |
| `begin_session(identity, one_time)` | A session with a device. Check its keys before. |
| `accept_session(identity, message)` | The session that a first message begins, and its text. Before, ask your sessions with the sender `is_begun_by(message)`, and give it to the one that says yes. |
| `encrypt(plain)`, `decrypt(kind, message)` | Messages of a session, in any order and, [within the limits](#limits), each once. |

| `ratchet::megolm` | |
|---|---|
| `GroupSession::new()` | The sender's session, one for each device and room, and **your own reader of it**. Save both before you write: later nobody can make a reader for the first messages. Rotate at the room limits (defaults 100 messages or a week), on departures or when visibility changes `shared_history`. |
| `encrypt(plain)` | The next message. `None` after 2^32 - 1 of them. |
| `session_key()` | What a reader needs from the next message on. It is as secret as they are, so send it by Olm. |
| `InboundGroupSession::new(session_key)` | The reader's session. |
| `decrypt(message)` | The text and its index, **as often as the message comes**. Remember the indices that you have seen. If you have no reader for a message, keep it: its key can come later. |
| `advance_to(index)`, `export_at(index)`, `import(exported)` | Advance this reader alone, or pass the session on from an index. Old exports still work. `import` can't check who made the bytes. |
| `continues(other)` | Whether both read the same, from the higher of their first indices on. First [limit both readers](docs/storing.md#keeping-only-part-of-a-room) to permitted history. Replace yours only if they agree and the trusted import still starts earlier. |

| `ratchet::secret_storage` | |
|---|---|
| `StorageKey::from_text(text, check)` | Parse the recovery key. With `None` this checks only its encoding. Supply the stored key check when both `iv` and `mac` are present. Use `open` on each secret before changing keys. |
| `key.checked_by(&check)` | Check a previously parsed key against the stored fields. [Recovery errors](docs/stable.md). |
| `open(name, sealed)`, `seal(name, secret)` | A secret in the account data, such as `m.cross_signing.self_signing`. A key goes in as `to_base64` of its bytes. |
| `SigningKey::from_secret(secret)` | A key for cross-signing. Compare `public_key()` with the published one, then `sign` the keys of your own device. |
| `StorageKey::new()`, `to_text()`, `check()` | For a new storage: its key, the text to write down, and what to publish. It makes no keys for cross-signing: each is 32 random bytes. |

`verify` checks signatures. It and `sign` take exact bytes: for Matrix, canonical JSON without `signatures` and `unsigned`. `to_base64` and `from_base64` are for the text that Matrix sends. Calls whose names have `secret` or `with_iv` in them, and `add_one_time_key` and `add_fallback_key`, are for tests, except `SigningKey::from_secret`.

`save` and `restore` turn accounts, Olm sessions and the sender's Megolm session into bytes and back. A Megolm reader is saved by `export_at(first_known_index())` and `import`.

- The bytes are **not encrypted**.
- **After writing:** save, then send. A program that goes on from old bytes encrypts two messages with the same keys.
- **After reading:** save text with the session. That session cannot read the letter twice.
- **Never go on from a backup** or with two programs at once. `None` from `restore` can also mean that a newer version wrote the bytes, so don't begin anew because of it.

[docs/storing.md](docs/storing.md) has each step in its order, and what happens if something is lost.

| `decrypt` of Olm gives | What to do |
|---|---|
| `Gone` | If you have stored what this message said, nothing. Else it came too late and is lost: ask again for a room key that you lack. |
| `OtherSession` | It begins one: see `accept_session`. |
| `UnknownChain`, `Code`, `Gap` | Try other sessions. For `Gap`, keep the letter and retry after earlier letters arrive. If needed, also for `UnknownKey`, start at most one session per hour per device. A new session cannot recover old letters. |
| `Malformed`, `WeakKey`, `Text` | Drop the message. |

## Limits

- Olm accepts a gap of up to 2000 messages in one chain. A new chain begins when the direction changes. Each chain keeps the newest 40 secrets of missing messages, and a session its last five chains. What comes later than that is `Gone` or `UnknownChain`, even if it was never read.
- `encrypt` of Olm gives `Exhausted` after 2^32 - 1 messages without answer.
- Only version 3 messages with an 8-byte authentication code are supported.
- No saved sessions of other libraries, and no passphrases: ask for the recovery key.

[Medians](tests/speed.py), 100 bytes on a Core Ultra 9 285H. Here the driver uses a separate process. Vodozemac 0.10.0 runs in Python.

| | here | vodozemac |
|---|---|---|
| begin a session | 0.16 ms | 0.24 ms |
| write to a device | 0.05 ms | 0.02 ms |
| write to a room, read there | 0.17 ms, 0.17 ms | 0.03 ms, 0.05 ms |
| a forged first message | 1.4 ms | |
| a late room message | 1.7 ms | |

## Guarantees

In a build with proofs, AnTT checks without axioms or gaps, for every input:

- `encrypt` gives the message that the description prescribes, and `decrypt` a text if and only if the description lets this session read it. After an error, nothing has changed.
- With each other's public keys, [both sides of X25519 get the same bytes](curve/laws). Olm still refuses an all-zero result.
- [After any exchange](olm/lemmas/Together.antt) of two Olm sessions, with messages late, lost or crossing, the next message is read by the other side, if at most 2000 are missing. A new public ratchet key must be absent from the reader's kept chains. [Reading in a room](megolm/lemmas/Conversations.antt) relies on Ed25519 accepting the writer's signature.
- For individual accounts and sessions, `restore` accepts exactly the bytes that `save` can give.
- In [one history of saves, crashes and restarts](docs/history.md), all messages sent at the same position in a chain have the same text.
  This assumes one honest store, whole commits and no sending before commit. A later draft can reuse a discarded draft's position.
  Tests check that the device file holds the whole device.
- A new room session comes with the reader that reads it from its first message on, if Ed25519 accepts its signatures.
- A recovery key and a secret are read if and only if Matrix's specification says so, and what was sealed is opened again.
- Each secret key comes from a request of its own to the kernel.
- No call panics or reads outside of its memory, unless memory runs out.

**Not proved** is that anything is secret, that nobody can forge a message, that no time depends on a key, and that old keys are gone from memory. [docs/guarantees.md](docs/guarantees.md) has each promise with what holds it, the premises, and what to do about the rest.

[CONTRIBUTING](CONTRIBUTING.md) says how to run the tests, which compare with vodozemac 0.10.0.

## Others

- [jiayaoqijia/x25519-dalek-rattle](https://github.com/jiayaoqijia/x25519-dalek-rattle/blob/dfebfe20910df773034c4a8795cb7296be8b1f21/x25519_dalek/specs/Lemmas/Agreement.antt)
  has proved agreement for 32-byte keys since 21 December 2026. It uses its own X25519 definition and also treats a general starting point.
  Ours uses the RFC function in our contracts, for any input lists. Keys on the wire still have 32 bytes.
- [vodozemac](https://github.com/matrix-org/vodozemac), in Rust, is what Matrix clients use, and it was audited. Use it if you can. The code here is ported from it.
- [signal-rattle](https://github.com/KotalaKishanReddy/signal-rattle) proves the security of Signal's protocol in a symbolic model in AnTT. It is about the protocol, and does not encrypt messages.

## License

What is ours is under MIT, see [LICENSE](LICENSE). What is ported keeps its licence:

| Folder | Licence |
|---|---|
| `olm`, `megolm` | Apache-2.0, ported from vodozemac: [licence](olm/licenses) |
| `curve/ed25519` | Apache-2.0, ported from [rattle-crypto](https://github.com/safdafang/rattle-crypto): [licence](curve/licenses) |
| `curve/laws` | MIT, with parts adapted from Mike Kelly's rattle-ed448 and from vintage. [Sources and licences](curve/third_party/README.md) |
| `curve/third_party` | MIT, and Apache-2.0 in parts, copied from [rattle-x25519](https://github.com/mikekelly/rattle-x25519): [notices](curve/third_party/README.md) |
| `sealing/aes_cbc` | MIT, with parts ported from RustCrypto and BearSSL: [notices](sealing/licenses) |
| `tests/vectors.py` | Apache-2.0 for the recovery keys, from [matrix-rust-sdk](https://github.com/matrix-org/matrix-rust-sdk) |
| `sealing/third_party` | MIT, copied from [rattle-tls](https://github.com/mikekelly/rattle-tls): [notices](sealing/third_party/README.md) |

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
