# What ratchet promises

The rows are for 1.0.0. *Proof*: AnTT checked the contract or lemma that is named, for every input, in a build with proofs. *Comparison tests* run the same code,
built without proofs, against vodozemac 0.10.0, which Element uses in another version, and against published results. They are named `file: function`, in `tests/`.
*Nothing*: we mean it, and no check of ours holds it.

**No theorem says that anything is secret.** A proof here says that a message is written and read as the descriptions of Olm and Megolm want it. That others can't
read or forge it rests on their design and on the ciphers. Most contracts also say when a call has to succeed, so a library that refuses everything
does not keep them, and that good messages of others are taken is tested.

## Promises

**Write to one device (Olm)**

| Promise | Held by | Where |
|---|---|---|
| vodozemac reads what `encrypt` writes | tests; **nothing** for libolm and for Element itself | `compare.py: compare_conversations`, `compare_fallback` |
| Between two of our sessions, the next message is read, as the same bytes, whatever was late, lost or crossed before, if at most 2000 are missing in front of it | proof, with the premises [below](#what-we-rely-on); tests | `Together.antt` (`next-is-read`); `compare.py: compare_limits` |
| No message has the secret of another one, as long as the session is not taken from old bytes | proof that each step changes the chain; that secrets then differ rests on HMAC | `encrypt` (`IsWritten`) |
| If `encrypt` gives an error, the session is as before, and the error says why | proof | `encrypt` (`failed`) |
| After an answer, the next message has a new ratchet key | proof that it is of an answer by the system | `encrypt` (`IsWrittenNow`) |

**Read from one device**

| Promise | Held by | Where |
|---|---|---|
| What vodozemac writes is read, in any order within [these limits](../README.md#limits), each once | tests | `compare.py: compare_conversations` |
| An Olm message that fails the format or code check is refused without giving out its text | proof that a text comes only with the right code; tests with every bit of three messages | `decrypt` (`read`); `vectors.py: damaged` |
| After an error, the session or account is as before, so a forged message does no harm to the next good one | proof, tests | `decrypt`, `accept_session` (`failed`); `vectors.py` (`unchanged`) |
| A message that was read is refused when it comes again, with `Gone` as long as its chain is kept. `Gone` does not say that it was read: one that came too late gives it as well | proof that it is refused, tests for the name | `Once.antt` (`read-once`, `stays-refused`); `compare.py: compare_conversations`; `storing.py: gone` |
| In each chain the newest 40 missing messages can still be read, and the last five chains are kept | proof for a single late message, tests | `Receiving.antt`; `compare.py: compare_limits`, `compare_chains` |
| `is_begun_by` says yes exactly for a first message with the keys of this session | proof, tests | `is_begun_by`; `compare.py: compare_crossed` |
| Both sides have the same `session_id`, and it is vodozemac's | tests | `compare.py: compare_conversations` |

**Be found by others (accounts)**

| Promise | Held by | Where |
|---|---|---|
| A one-time key opens one session and is then gone. After an error it is still there | proof, tests | `accept_session` (`IsAccepted`, `failed`); `compare.py: Ours.accept` |
| A first message that names another identity key than the one you gave is refused | proof, tests | `accept_session`; `compare.py: Ours.accept` |
| Keys come from `one_time_keys` until you say that they are published, and work before and after | proof, tests | `unpublished`, `marked`; `compare.py: compare_turnover` |
| The newest 1000 one-time keys, the current fallback key and the one before work | proof, tests | `with_key`, `with_fallback`; `compare.py: compare_turnover`, `compare_fallback` |
| Given each other's public keys, both sides of X25519 get exactly the same bytes, at the start and at every change of sending key | proof | [Agreement.antt](../curve/laws/lemmas/Agreement.antt) (`x25519_agreement`), `Conversations.antt` (`agrees`) |
| An all-zero X25519 result is refused | proof | `agreed` at setup and when starting a chain |

Both sides can get zero. Agreement does not prove that nobody else can find the secret.

**Write and read in a room (Megolm)**

| Promise | Held by | Where |
|---|---|---|
| vodozemac reads our rooms, and we read its rooms | tests; two published messages of libolm | `compare.py: compare_rooms`; `vectors.py` (`ROOMS`) |
| Whoever got `session_key()` reads each message from that one on, and an earlier message in the signed wire format with a valid signature gives `TooEarly` | proof, with a premise; tests | `Conversations.antt` (`member-reads`), `decrypt` (`early`); `compare.py: compare_readers` |
| A message counts only with the signature of the session's own key | proof, tests | `decrypt` (`Reads`); `vectors.py: damaged` |
| `InboundGroupSession::new` takes only a key that is signed by the session that it is for | proof, tests | `new` (`IsSessionKey`); `vectors.py: damaged` |
| `decrypt` changes nothing, so order and repeats don't matter, and it gives the index | proof, tests | `decrypt` (`&self`); `compare.py: compare_readers` |
| `continues` says yes exactly if both sessions are the same once what is before the higher of their first indices is forgotten | proof, tests with exports changed in one bit | `continues` (`IsSameFrom`); `compare.py: compare_readers` |
| `export_at(i)` is what `import` takes, here and in vodozemac, and what is before `i` can't be read with it | tests; proof for the state | `Exports`; `compare.py: compare_readers`, `compare_far_indices` |
| A new session comes with a reader, and that reads each message that the session ever writes | proof, with the premise on Ed25519; tests | `GroupSession::new` (`reader`), `Conversations.antt` (`own-reads`); `storing.py: room_is_whole` |
| `encrypt` never comes back to index 0: it gives `None` at the end | proof, tests | `IsSent`; `compare.py: compare_last_index` |

**Keep the state**

| Promise | Held by | Where |
|---|---|---|
| `restore(save())` gives the same account or session, with the kept secrets | proof, tests | `save`, `restore`, `Invariants.antt`; `compare.py: again` |
| For those individual states, bytes outside the save format give `None`: cut, longer, of another kind, or a state with more keys, chains or missing messages than are kept, with a chain twice, the missing ones out of order, or a one-time key whose halves don't belong together. That a state is old, or was put together by somebody, it can't tell | proof, tests | `restore`; `vectors.py`, `compare.py: compare_unsound_saves` |
| An Olm session takes at most 7,949 bytes, an account 66,199, a room 165 | proof of the limits, sizes counted by hand | `IsSession`, `IsAccount` |
| Individual states and waiting messages from 0.1 onward and device files from 0.4 onward still read back | tests with states that each release saved | `states.py`, `states/`, `stable.py` |
| A 0.3 room file gives `OtherVersion` in the live reader. The archive example exports readers, receipts with their texts, letters and pending items in order | tests on both historical files | `stable.py`, `history/` |

**Read and write the secret storage**

| Promise | Held by | Where |
|---|---|---|
| A recovery key by another program is read, with any white space of Unicode in it | proof that each text of the specified form is; tests with published keys and those of mautrix | `from_text` (`complete`); `vectors.py` (`RECOVERY_KEY`), `compare.py: compare_storage` |
| Invalid recovery text gives `Text`. A typo can still encode another key. Without a stored check, that key passes | proof of what is taken, tests with every single wrong symbol of one key | `from_text` (`read`, `failed`); `vectors.py` (`mistyped`) |
| For a parsed key, malformed check fields give `Check` and a well-formed mismatch gives `OtherKey`. A match returns the same key | proof, tests | `from_bytes`, `checked_by` (`read`, `complete`, `failed`, `IsRefused`), `vectors.py`, `stable.py` |
| What another program sealed is opened, and what `seal` writes others open | tests with secrets of mautrix, and with the same steps out of OpenSSL's parts; **nothing** for Element itself | `vectors.py` (`SEALED`), `compare.py: compare_storage` |
| `open` gives back what `seal` got, with the same key and name | proof | `seal` (`opens`), `open` (`complete`) |
| Malformed fields give `Malformed`. Well-formed fields that fail the code check give `Code`. Neither error returns a secret. The code covers the ciphertext. It [does not cover the vector](#what-we-do-not-promise) `iv` | proof, tests with every bit of one secret | `open` (`read`, `CannotOpen`); `vectors.py: damaged` |
| Each `seal` and `check` has a vector of its own from the system, with bit 63 cleared as Matrix wants it | proof, tests | `seal`, `check` (`io`); `drawn.py`, `compare.py: compare_storage` |
| `SigningKey` signs like the key of the seed that was stored, and shows its public key | proof, tests | `from_secret` (`IsStoredKey`), `sign`, `public_key`; `vectors.py` |

**In any program**

| Promise | Held by | Where |
|---|---|---|
| Nothing that anybody sends or stores makes a call panic. Reading a message ends, after at most 2000 steps of a chain or 2550 of a room's ratchet | proof; the second number is counted by hand. Not if memory runs out | `#![total]`; `LONGEST_GAP` |
| The worst forged first message takes 1.4 ms, and the worst message of a room 1.7 ms | nothing, measured on one laptop with 100 bytes of text | `speed.py` |
| Nothing is printed, opened or sent | proof | `Allows.antt` in each package |
| Each secret key is of a request of its own to the system, so no two in one account, session, room or storage come from one answer | proof; tests that find none twice in what new ones save | `AreDrawn`; `drawn.py: secrets_of` |
| Without random bytes there is an error, and no key | proof; tests with a system call that fails or gives nothing | `Refused`; `drawn.py: check_refusals` |
| Accounts, sessions and keys can't be printed with `{:?}`, and errors hold no secret. `Decrypted` can, and shows the text | by their types | |
| The time says nothing about where codes or ratchets differ, and signing takes the same steps for each key | **nothing**: by reading `are_equal` and `times` | |

## Between saves

| Promise | Held by | Where |
|---|---|---|
| A pending change must be passed on, submitted or aborted. Cancelling a submitted write loses both private values. | types and tests | `pending/src/lib.rt`, `tests/save`, `tests/refused/code/tests` |
| A reported error gives only that error. Success returns the staged owner and output. `Saving::file` exposes the staged bytes. The caller must write them and report the outcome. | proof | `Pending::new`, `saving`, `Saving::file`, `saved` |
| A successful room batch puts one ciphertext and id per text in order in the pending device. A letter uses its last session. Room creation includes the first reader and the letter. | proof | `Device::write`, `letter`, `begin_room`, [Batch, WroteLetter and Started](../device/specs/Lib.antt) |
| A refused letter leaves the peer and inbox alone. An accepted one appends its result, including any key conflict. A reported conflict keeps the rooms and waiting messages. | proof in memory | `Device::receive` |
| For a known room the candidate reader must continue the one on file and start earlier to replace it. | proof for `Room::merge`, tests for finding the room and reporting the conflict over restart | `Compatible`, `tests/restart` (`false_key`) |
| The first identity is kept. A different supplied identity gets `OtherPeer` on sending a first letter and no letter on receipt. | proof for admission and refusal, tests for session choice and files | `first_letter`, `receive`, `tests/restart` (`one_peer`, `sessions_need_a_peer`, `order_of_sessions`) |
| `offer`, `was_published`, `receive`, `read`, `handled` and `give_up` leave the writer, queue and next id alone. `was_sent` keeps the writer and next id. | proof in memory, tests for which request leaves the queue | `SameWriter`, `give_up`, `was_sent`, `only_what_was_named_is_done` |
| `answer` marks one unhandled event with the given id, clears its text and queues the batch in the same change. `handled` just marks it. | proof in memory, tests for the commit and recovery | `Marked`, `Answered`, `batch-keeps`, `answered_once`, `answer_needs_work`, `bot.py` |
| Receipts distinguish changed ciphertext after handling, assuming different SHA-256 digests. A late key keeps conflicting claims for inspection. | tests | `changed_after_handling`, `late_conflict` |
| Restarts keep first-letter consumption, delayed events, replay checks and retries. The bot resumes pending work. | tests with a simulated store and example files | `tests/restart`, `room.py`, `bot.py` |
| In one history a released position can have only one text. Distinct positions require key separation to speak about bytes. | proof in the [history model](history.md), with [what it takes for granted](history.md#what-is-taken-for-granted) | [one-text, one-text-per-key, spent, overlap, only-overlap and fork](../specs/History.antt) |

**Nothing** holds that a save that you report has happened, that the file is the latest one, or that no copy is in use elsewhere.
That the device's file holds the whole device is tested, not proved. The calls of `olm` and `megolm` don't enforce any order.

## Together

| Promise | Held by | Where |
|---|---|---|
| If both begin at once, there are two sessions, and both can be read on both sides | tests | `compare.py: compare_crossed` |
| A second first message that overtakes the first is read, and so is the first | tests | `compare.py: compare_crossed` |
| If a program follows the lists in [storing.md](storing.md), a crash after any line of them loses nothing and uses no key twice | tests, with a new process from what was stored; **nothing** for a power cut | `storing.py`; `room.py` |
| If a program does what [storing.md](storing.md#when-something-goes-wrong) says about an old copy, no key is used twice, and whatever is not there is told: a message in a room, or a text that never went out. Letters to the old device are lost | tests, whole lives by chance of three people | `lives.py` |
| Messages in any order, within the limits, are read also if both sides are saved and restored in between | tests | `compare.py: again`, `compare_conversations` |
| A saved room and an exported one are not taken for each other, though both have 165 bytes | proof, tests | `shared.rt` (`read`); `vectors.py` |
| An imported session `continues` the one it was exported from. If it replaces yours only when it also starts earlier, no message that yours could read is lost | tests | `compare.py: compare_readers`, `compare_imported` |
| What the stored seed signs, `verify` accepts with the published key | tests; proof but for the [premise](#what-we-rely-on) on Ed25519 | `vectors.py` |
| Keys that you make while others are uploaded are not marked as published | proof, tests | `marked`; `compare.py: compare_turnover` |
| Two threads can't use one session at once. Two programs with one stored state can, and must not | the type (`&mut`) | |

## What we rely on

- **One honest store per device.** A single owner, whole atomic commits, private preparations and
  restart from the latest durable generation. A client with its own format must keep the entire
  change and all retry data. The history assumes a fresh identity per sending chain and no key
  collisions between released positions. See [the storage guide](storing.md).

- **The design of Olm, Megolm and the secret storage**, X25519, Ed25519, AES, SHA-2 and HMAC. A message's code has eight bytes. Nothing here withstands a quantum
  computer.
- **Olm needs a fresh public key** when the writer starts a chain. The reader must have no chain left with that public key (`IsFresh`).
  Different random bytes can give the same public key because X25519 ignores some bits.
- **Megolm needs Ed25519 to accept a signature made with the matching key.** This is still a premise.
- **AnTT and Rattle's compiler**, and that the definitions in `specs` are Matrix's.
- **The system's random bytes.** If they repeat, others read along.
- **Your store.** It has to keep what it confirmed, and [your program has to write in the right order](storing.md).

## What we do not promise

- **That the device belongs to the person.** Check the signature of its keys with `verify` before `begin_session`, and let people compare. For the sender of a room key,
  compare the keys inside the Olm message as Matrix wants it.
- **Safety with old bytes.** Continuing the same sending chain from old bytes can reuse a key and lose messages. **Save after
  `encrypt`, before you send**, and never go on from a backup. Nothing in the bytes says that they are old.
- **That a message can be read a second time.** Once Olm read it, its key is gone. **Store the text before the session**, or in one step with it: a room key that is lost
  there makes the room unreadable.
- **That a first message to a fallback key is taken only once.** If you threw its session away, it opens a new one with the old text. Keep the sessions, and forget the
  previous fallback key in time.
- **That you hear of a lost message.** `Gone` and `UnknownChain` come for one that was read and for one that never was. Keep the ids of what you have read.
- **That a session heals.** If a `Later` message gives `UnknownChain`, `Code` or `Gap` in every session with its sender, begin a new one and write in it, at most once an
  hour for each device. That also happens to a peer that went back to an old state. The new session does not bring back what was lost.
- **Which session to write with.** Take the one that read last, as `examples/room` does.
- **When a room needs a new key.** Take a new `GroupSession` when somebody leaves, and after the 100 messages or the week that Matrix proposes.
- **Repeats in a room.** Remember the event of each index. The writer can also give two people different messages with one index.
- **That forgotten history stays forgotten.** A Device keeps letters and can install earlier readers. Use [individual calls with an independent cutoff](storing.md#keeping-only-part-of-a-room) if this matters.
- **Who made an imported key.** `import` proves nothing, also if the session's id is right: a false one can't show you a false message, but can keep you from reading the
  true ones. [Limit both readers to permitted history](storing.md#keeping-only-part-of-a-room) first. Let it replace yours only if `continues` is true **and** its `first_known_index()` is still lower. Else keep
  yours, since one that starts later can't read what is before. For the messages that only the imported one reads, a source that you trust is all there is.
- **That a secret storage is complete.** The check of a recovery key is about the key alone. [Open each secret](storing.md#step-by-step) before you remove an older storage.
- **That a secret is the one that was stored.** Matrix's code does not cover `iv`, so whoever can write to the account data can turn the secret into another one, though not
  into one of their choice. Compare `SigningKey::public_key` with the published key before you sign.
- **That the published key is the person's.** The server says which one it is. A client that has seen it before keeps to that one.
- **A passphrase for the secret storage.** It gives `Text`. Ask for the recovery key.
- **Comparing emoji, backups of room keys, new keys for cross-signing.** Outside 1.0.0. Such a key is 32 random bytes, sealed as `to_base64` of them. `seal` takes any bytes, and
  does not notice raw ones, which `SigningKey::from_secret` does not read.
- **Matrix's JSON.** `sign` and `verify` take bytes: canonical JSON without `signatures` and `unsigned`.
- **Saved sessions of vodozemac or libolm.** Log in anew.
- **To tell a newer version's state from a broken one.** For individual accounts and sessions both can give `None`. Add your own version header. `Device::restore` can report `OtherVersion`. Keep the file on either error.
- **That nothing stays in memory.** Nothing is wiped, and it can get into the swap or a core file. Your program can switch the latter off: `prctl_set_dumpable(4, 0)`.
  Saved bytes are not encrypted.
- **That no time depends on a key.** The timing of recovery key text conversion can depend on the key. Do not assume constant time for Base64 conversion of saved state either.

## Using another release

The [caller](first-use.md) pins v1.0.0. See the [1.x contract](stable.md) for
public types, calls, errors, proof imports and byte formats. From 0.4.1
rebuild with the same passhash pin. Read a 0.3.0 room file only as
[history](storing.md#files-of-older-versions).
