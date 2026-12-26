# What the history theorem says

[specs/History.antt](../specs/History.antt) follows one sending chain, of a room or of an Olm session, over saves, crashes and restarts.
It is about sending only. It says nothing of secrecy, of delivery, or of which session reads a letter.

`Run` holds each history that can come about by these steps:

| Step | What it stands for |
|---|---|
| `begin i` | A chain at position `i`, with nothing sent in this history. |
| `write` | One `encrypt`, by the contract of Olm (`IsWritten`) or Megolm (`IsSent`). It is private until a commit. |
| `commit` | The store has the whole change, for good. |
| `restart` | The program goes on from the last commit. A failed save, `abort` and a crash are that too. A save whose answer was lost is a commit and a restart. |
| `send` | Any message goes out that was ever committed, also a second time. |

What is proved for each `Run`:

- `one-text`: a position that was sent has one text, however often it was sent.
- `spent`: each position that was sent is below the next one of the last commit.
- `one-text-per-key`: the same for keys, if two positions that were sent never have the same key. That premise rests on HMAC, and on chains that begin fresh.
- `overlap`, `only-overlap`: if somebody goes on from an old copy at position `b`, and the two branches come to `n` and `m`,
  then each position from `b` up to the lower of `n` and `m` was used on both, and no other can have been sent on both.
- `fork`: then two texts can have one position. No single `Run` allows that.

## What is taken for granted

- **There is one store, it is honest and it keeps the latest commit whole.** A program that reports a success that did not happen, a second program, and
  a backup that comes back all break this. No type and no theorem notices them.
- A write that was cancelled doesn't arrive after the restart.
- Nothing is sent before its commit. `Pending` holds that back, unless a program takes the messages out of `Saving::file()`.

## How it is tied to the code

- `from-batch` turns the result of `Device::write` into private `write` steps. `from-answer` does the same for `answer`.
  The mark leaves the writer alone and `batch-keeps` preserves the marked rooms and the peer. `from-olm` covers one Olm `encrypt`.
- `offer`, `was_published`, `receive`, `read`, `handled` and `give_up` leave the room writer, queue and next id alone.
  `was_sent` leaves the writer and next id alone. A restart can reuse a position prepared in private and never released.

- An Olm session begins a new chain after an answer (`read-keeps-or-retires`). That is a new history.
- **That a device's file has all of the device in it is tested, not proved.** So are the queue, the waiting messages and what is still to do after a restart.
  For accounts, sessions and readers by themselves it is proved.
