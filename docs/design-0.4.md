# One writer between saves

Take the whole device by value. One operation, or a batch, produces a
Pending with private state and output. Only the store gets its file.
Move Pending into Saving. After the write, call saved with the result
of that write. Success gives back the device and output. Error gives
only the error. To stop, call abort. No Drop, no clone, no separate
success call on a live device. A clean device can just go out of scope.

This follows rejoin's Document and Pending. Here a forgotten save should
also fail to compile. Rejoin can resend a whole packet. Olm cannot read
a letter twice. Keep both the effect and enough work to finish delivery.
Like matrix-rust-sdk, group changes at the device, including the inbox.
Use the same Pending for a client with its own file and request format.

## Who holds each order in storing.md

Line numbers refer to 0.3.0. A contract here can be either a checked
value relation or a duty of the store. Only the former is a proof.

| Lines | Type or value relation | Store or program duty |
|---|---|---|
| 3-7 | Pending owns the candidate and all results. Err and abort give neither back. | Commit everything atomically. Keep the file away from send and display code. |
| 11-15 | The device owns its account, sessions in last-use order and sender. Existing save and restore contracts cover each part. | Keep peer identity, age and membership policy. One latest file per device. |
| 16-17 | Pair a new sender with its own reader. Keep readers from their first index. | Check sender and room. Merge only a continuing earlier reader. |
| 18-24 | Keep incoming texts, seen indices and outgoing bytes with the device. | Protect the file as a secret. Keep event and transaction ids across retries. |
| 26-37 | Stage unpublished keys before offering them. Stage publication marks too. | Decide when to replenish, retry the same upload under stable names and confirm exactly its keys. Respect retention and fallback limits. |
| 39-48 | One batch can create sender, own reader and all key letters. Only the committed batch is ready. | Include every entitled device. Retire incomplete rooms. Never reconstruct an old reader from an advanced sender. |
| 50-57 | Queue exact ciphertext before release. Stage removal separately. | Retry saved bytes and id until confirmed. Do not acknowledge a different request. |
| 59-66 | Route first letters to existing sessions first. Accept consumes the one-time key with the new session. Save plaintext or reader with both. | Include sync position. If split, write an idempotent inbox first. Resume unhandled work. |
| 68-72 | Reading a room leaves its reader alone. Stage the event and index or queue the untouched event until the key covers it. | Bind session and index to event id. Reject a different event. Acknowledge an idempotent effect only after acting. |
| 74-83 | StorageKey checks key identity only. No ratchet moves. | Retype, seal beside old entries, fetch, open and compare all public keys before switching. Delete last. Unknown is not empty. |
| 85-87 | Decoders can refuse a file. | Distinguish absent, unreadable, newer and corrupt. Only create on confirmed absence. |
| 89-95 | No byte or type identifies the latest copy. | Lock before reading through final completion. On rollback start a new device, recover only readers and texts, log the old device out. |
| 97-99 | Gone is ambiguous even with a saved session. | Check event ids. Request missing keys. Rate limit new sessions. |

## One transaction and one outstanding write

Several sessions in one file need one owner. Stage several messages
inside it and save once. On any preparation failure abandon the batch.
For a database include cursor, replay table, inbox and outbox in that
transaction. The store is trusted. It can read every byte or lie about
success. No operation on the public device should require either trick.

Rattle forbids a value without Drop across await. Call saving before
the first await. It gives a cancellable Saving with private state and
output. Dropping this value abandons both. Borrow file only for the
store. Associate completion with that exact write. On cancellation
or timeout drain or fence the worker before unlocking or reopening.
Abort releases no output and cannot undo a write already submitted.
After error, even after rename, resolve the latest complete generation
under the lock. Ensure it is durable before use. Stop if uncertain.
If it landed, resume its queues. Otherwise retry from the previous file.

## What a history can promise

Count releases, including whatever restart can send from a durable
outbox. Before commit encryption is private. A crash can cause a second
internal encryption at the same position. Resending identical bytes
under their original transaction id is allowed. For each sending chain,
a committed batch spends a consecutive range starting at the saved
next position. Failure before commit spends none. Failure after commit
spends the whole range even if nobody saw the reply. Reading may retire
an Olm chain. A new one needs a fresh identity.

In specs/History.antt, Run records all such histories. The log in
each copy is a proof device. Even deleting a confirmed item cannot
erase its release. one-text allows repeats at a position only for
the same text. spent puts every release below the saved counter.
Turning this into uniqueness of key bytes assumes distinct chains and
no collisions in derivation, just as in 0.3.0. A backup at position b
after reaching n makes the interval [b,n) available again in that chain.
A repeated position can now carry different text. A new chain need not
repeat any position. Account and inbox rollback also forget receipts,
consumption of one-time keys and possibly the only copy of a text.

Keep the low level calls for migration. They give immediate results.
They are sharp. Never mix both interfaces for the same live state.

## What the checker connects

- In 0.3, Olm IsWritten describes one send. Together concerns the next
  read and Once concerns repeated input. Neither says what comes out
  after a failed save. Megolm IsSent advances one position. Conversations
  shows that the initial reader remains useful. The save contracts are
  about values and bytes. None rules out restoring the same writer twice.
- In 0.4, Queued in device/specs/Lib.antt appends the actual output and
  advances its id. WroteLetter uses IsWrittenNow on the last session.
  Started keeps the original reader and that letter together. Batch
  relates every input, in order, to its IsSent and its output. The
  receive contract retains accepted text and keeps the outbound room
  state. The device file round trip is tested. Only the individual
  codecs have round trip proofs.
- In specs/History.antt, from-batch projects the checked batch into
  writes before commit. from-olm takes IsWritten to a position change.
  read-keeps-or-retires handles both sorts of successful Olm reads.
  This is a sending theorem. It does not prove the incoming router,
  how chains are named, file completeness, atomicity or delivery.
- Start with an empty log at a known counter, or include the prefix
  that produced the first saved outbox. A commit copies the whole
  candidate. A failure before it, abort or ordinary crash restarts
  from disk. A lost reply may have a commit before that restart.
  A send can choose any previously committed item, even one since
  confirmed. This includes retry after a second crash during delivery.
  A client must keep prepared bytes private and report a commit only
  after durable success. A second writer violates the premise.
- For the same chain continued from a stale copy at b, let the two
  next counters be n and m. overlap proves every position from b up
  to but excluding min(n,m) was spent on both branches. only-overlap
  bounds positions actually released on both. Some may never leave
  the file. fork shows how two different texts at the same position
  can occur on separate branches and cannot occur in one Run.
  A new independent Olm answer can instead start a different chain.
