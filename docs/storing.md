# What to store, and when

ratchet has no files and no network. It changes a session in memory, and your program saves it. If that happens too late or in the wrong order, messages are lost for good, or two of them are encrypted with one key. This page is for whoever writes that part.

**One rule covers most of it: change, save, then send or show.** Save everything that a step has changed at once. Either all of it is in one file that is replaced as a whole, as [the example store](../examples/local/src/lib.rt) does it, or it is written in one transaction of a database. Then a crash leaves the state from before the step or the one after it, and both are good.

**If saving fails, end the program, or throw away all that it has in memory and read what is stored.** A write can fail before or after replacement. A program that notes the error and goes on sends a message whose key is used again after the next start, and takes a letter for read that is stored nowhere.

## One pending change

A [Device](../device/src/lib.rt) has the account, the sessions with one peer, the room that you write in, and the readers of all rooms.
Each change takes the device, and gives an error or a `Pending`. After an error, open the file again.

1. `saving()` gives a `Saving`. Only the part that writes files should have it, since `file()` has all secrets in it, and the messages.
2. Replace the whole file with `file()`: write a new one, flush it, rename it, and flush the folder. Flush the folder above too if you have just made this one.
3. Call `saved` with the result of that write. Only after `Ok(())` it gives you the device and what may be sent.

**`saved` believes you.** After an `Ok(())` for a write that failed, the next start uses the same key for another message. Pass on what the file system said, and nothing else.
A backend that only puts writes into a queue has not saved yet.

To stop before the write, call `abort()`. It gives nothing back, so look whether you can send before you make the change, or open the file again.

**In a struct** that you change by `&mut self`, keep an `Option<Local>`: `take()` it, call `change`, and put back what that gives. After an error it is `None`, and nothing can go on by mistake.

**With an asynchronous store** call `saving()` before the first `await`. Rattle can cancel a future there, so it lets no `Pending` stay across it. Cancelling the write drops
the device and the messages. [The test](../tests/save/src/lib.rt) does that after the file was replaced. A write that is under way can still arrive: wait for it, or
make sure that it can't replace the file any more, before you open the file again or let go of the lock.

**After an error the new file can be there or not.** Keep the lock, open the file, flush it and its folder, and go on from what it says, as [the example](../examples/local/src/lib.rt)
does. If the disk itself fails, stop. No file, an empty file and an old file are three different things: never write a new device over one of them.

## One peer

Check whose keys they are before the first letter. The first successful `first_letter` or accepted `receive` binds the device to the
peer's identity key. For another identity, `first_letter` gives `OtherPeer` and `receive` gives `None`. Keep the identity with
the device. Only restore a file your store wrote. A file with sessions must name a peer, but no check can tell who put that name there.

`receive` gives `None` for a refused letter. After saving an accepted one, inspect the result or, after a restart, `letters()`.

- `Received::Text(bytes)` holds the letter. If it is a room key, the device tries the messages that waited for it.
  A key for a known session replaces the reader only if the two agree from their first common index and the new one starts earlier.
- `Received::ConflictingKey(bytes)` means the keys disagree. The letter has been read. Keep the save, report the conflict
  and check with the peer. Neither key proves the other one false. The old reader and the waiting messages stay as they were.

Both kinds stay in the file, including the keys. A bot that acts on letters keeps its own record of which ones it has used.
This example protocol treats any valid room key as such. A Matrix client also checks the authenticated event type, room and sender.

## Keeping only part of a room

`advance_to(10)` stops one reader from reading messages 0 through 9. An old export starting at 0 can still agree with it from 10 on. Replacing the reader with that copy would bring those messages back.

If history must stay forgotten, keep the earliest permitted index for each room, sender and session outside the state that a restore can roll back. Raise it before discarding history. Never lower it on restore.

For every reader, including your own, a late key or an import into an empty store, check that limit before use or storage. Do this even if there is no other reader. If the limit is unknown, leave the reader out. If it starts too early, call `advance_to` with the limit or reject it. Only then compare it with a reader you already have. Replace that reader only for a trusted import that passes `continues` and still has a lower `first_known_index()`. Check stored texts and pending messages separately. Advancing a reader leaves other copies and old files untouched.

`Device` cannot enforce this rule. It keeps the letters with their keys and accepts compatible earlier readers automatically. Use the individual calls if you need this limit.

## A room message

- Give `read` a stable id unique across the device. A second id for the same position, or different bytes under a known id, give `Conflict`.
  A message without a usable key waits. If a late key reveals that two ids claim one position, the second stays in `waiting()`.
  Call `read` again with its id and bytes to see the conflict. Use `give_up(id)` to discard a waiting message deliberately.
- Take work from `unhandled()`. Use `answer(id, texts)` to queue the whole answer and finish the event in one save.
  For an effect elsewhere, do it under the event id and then call `handled(id)`. The effect can be tried again after a crash.
  Both calls give `NoEvent` for an absent, waiting or already handled id.
- Send what `unsent()` has with the same transaction id and bytes each time. A server that says no changes nothing.
  Call `was_sent(id)` once it says yes. The server must remember transaction ids to avoid duplicate delivery.

The text of a handled room event goes from the next file. Its id, index and SHA-256 of the ciphertext stay to recognize a repeat.
This does not erase old files or copies. Every change rewrites the whole file. Limit the queue and the size of incoming messages.

## Files of older versions

The individual accounts, sessions and readers from 0.1.0 through 0.3.0 still open with their own calls.
The 0.3.0 room example wrote `ratchet-room 1`. `Device::restore` gives `OtherVersion` for it, even for a single peer.
Keep the original intact. Only export if you may keep [all its history](#keeping-only-part-of-a-room).
In a private directory with a trusted offline copy,
build `//examples/archive` and run `bazel-bin/examples/archive/archive --history COPY`
with stdout redirected to a new private file. Use `umask 077` and `set -C` in Bash to avoid overwriting the input. Accept only exit 0
and a complete `ratchet-history 1` through `end`. Keep the export secret.
It preserves the reader, heard-index, letter and unsent lines in order and
checks the nested accounts and sessions without exporting writers.
Success does not establish that the history is complete or consistent.
Duplicate receipts and records out of order can survive the export. Check the
destination of each outstanding letter separately. Never send the archived bytes. Show the pending items for review. The file could hold several peers and did not say which one a letter was for.
Do not rename the header or split a writer between copies. Start a new device with a new account for the new example.

## A client with many peers

Keep one owner for everything, and save it as a whole. Put all that a step changes into its file: sessions, readers, how far you have read what the server sent, events, and what is
to be sent with its ids. Then return `Pending::new(file, owner, output)`, once for the step. Two rooms, or the letters of one sync, are one step or one after the other,
never two at once. A database can write that file and its tables in one transaction. Report success when the commit is durable.

`Pending` can't see whether the file has everything in it. Keep the preparations private, including copies you made before
`Pending::new`. The store can read everything in `Saving::file()`. Sending from those bytes bypasses the check.
Putting the outbox in a separate transaction can lose a message or use a key twice.

## What there is to keep

| What | Its bytes | If it is lost | If an old copy comes back |
|---|---|---|---|
| The account | `Account::save` | The device is gone. Log in as a new one. | Letters to one-time keys that were made since can't be read. |
| Each session with a device, with whose it is, and which one read last | `Session::save` | What the other side writes in it can't be read, until one of you begins a new one. | It writes with keys that were used already, and the other side reads only one letter for each. |
| Your session for writing in a room, with its age, and whether its key is on the way to everybody | `GroupSession::save` | Nothing. Take a new one, and give its key to everybody again. | Two messages have one index and one key. |
| **Your own reader of that session** | `export_at(first_known_index())` | You can't read what you wrote yourself. | It can bring back forgotten messages. [Check the limit](#keeping-only-part-of-a-room). |
| The readers that others gave you, each with its room and who sent it | the same | Their messages can't be read. Ask for the key again. | Check the same limit. Newer readers are missing. |
| The texts that letters brought | yours | Olm never reads a letter again. | The newer ones are missing. |
| Which index of a room was which event | yours | A repeated message looks like a new one. | The same, for the newer ones. Reading the room again from there fills it. |
| What you wrote and the server has not confirmed, as it was encrypted | yours | It never arrives. | From the same device it goes out again, and the server knows it by its id, if it still remembers. From a new one it would be there twice. |

None of these bytes are encrypted, and whoever has them reads along. Let only the owner open the file.

A "letter" is a message between two devices (Olm) here, and a "message" is one in a room (Megolm).

## Step by step

For programs that use the calls of `olm` and `megolm` themselves. A crash can come between any two of these lines. [tests/storing.py](../tests/storing.py) tries that for each list.

**Give out keys**

1. If `one_time_keys()` is empty, or too few are left on the server, make new ones. The same goes for the fallback key.
2. Save the account.
3. Upload what `one_time_keys()` and `fallback_key()` give. Name each key by its own Base64, so that it has the same name in a second try.
4. The server confirms. Call `mark_keys_as_published` with exactly the keys of this upload, and save.

After a crash or an error, go on at 3 with the same keys. Don't make new ones for each try: the account keeps 1000 one-time keys and two fallback keys, and new ones push out those that others may be using. If the upload comes before the save, somebody can write to a key that you no longer have, and `accept_session` gives `UnknownKey`.

**Begin a room**

1. `GroupSession::new()` gives the session and your own reader of it.
2. Save both.
3. Encrypt `session_key()` as a letter to each device of the others. Save these letters, their sessions and a note that the room is ready, all at once.
4. Send the letters, as below. Write in the room only if the note is there.

After a crash, a room without the note gets a new session: nobody has written with the old one. A program that only looks whether it has a session writes what nobody else can read.

`session_key()` only ever gives the key from the next message on. So nobody can make this reader later, and a backup of the `GroupSession` does not have it.

**Write a letter or a message**

1. `encrypt`.
2. Save the session, and beside it the encrypted bytes with the transaction id under which they go out.
3. Send them.
4. The server confirms. Forget the bytes, and save.

After a crash or without an answer, go on at 3 with the same bytes and the same id. Then the server can tell that it has them already. Don't encrypt the text again for a second try.

**Read a letter**

1. Ask each session with the sender `is_begun_by` if it is a first message, or let each one try if it is a later one. Only a first message that belongs to none goes to `accept_session`.
2. If the text is the key of a room, make the reader.
3. Save together: the session, the account if `accept_session` was called, the text or the reader, and how far you have read what the server sent.
4. Show the text, or act on it. After a crash, begin with what is stored and was not shown yet.

If your texts are kept in another place than the sessions, save the text first. A crash in between then brings the letter once more, so store it under the id of its event: then it is not there twice. A bot that acts on a letter does so from what is stored, and notes that it has done it.

**Read a message in a room**

1. `decrypt` gives the text and its index, and changes nothing. If you have no reader for its session, or it is `TooEarly`, save the message as it is, and try again when a key comes: a letter with the key can be later than the message.
2. Look up the index for this session. If it is new, save it with the id of the event, the text, and how far you have read what the server sent. If it is there with the same event, it is a repeat. If it is there with another event, somebody has sent an old message again.
3. Show the text, or act on it, and note that you have. After a crash, begin with what is stored and was not shown yet: the index is not new a second time.

**Move to a new recovery key**

`StorageKey::from_text` with a check only says that the key is the one of this storage. It does not say that your secrets are in there.

1. `StorageKey::new()`. Let the person write down `to_text()`, and type it in again.
2. `seal` each secret that the old storage has with the new key. In Matrix the new entry stands beside the old one, under the id of the new key. Leave the old ones.
3. Fetch them back from the server. `open` each with the key that was typed in, and compare `SigningKey::public_key` with the published one.
4. Only now make the new key the default. Remove the old entries last.

If a request fails, you don't know what the storage has. That is not the same as an empty one.

## When something goes wrong

**The file can't be used.** `Device::restore` returns an error. For individual accounts and sessions, `restore` gives `None` for damaged bytes and for those of a newer version. So put a line with a version of your own in front, and look at that first. A program that takes "can't be read" for "nothing there" and begins anew writes over the only copy. Begin anew only if there is no file.

**An old copy comes back**, from a backup or a snapshot. Its account and its sessions are of no use any more, as the table says, and no byte in them tells that they are old. So a program can't find out by itself, and whoever restores a backup has to say so:

1. Log in as a new device, with a new `Account`.
2. Recover only permitted history. [Check each reader](#keeping-only-part-of-a-room) before saving or using it. An earlier reader can undo deliberate forgetting even when `continues` is true.
   Save the allowed readers and texts, the event id at each index, messages waiting for a key and the last position read in each room together.
   Leave the account, the sessions with devices and your sessions for writing.
3. Log the old device out, so that nobody writes to it any more, and nothing that it sent is still under way. A letter that it has not read, or that it read
   after the backup, is lost: say so.
4. Read on in each room from the place that you took over, not from now. What came after the backup comes once more, and what you have no key for waits.
5. Look at what the server had not confirmed to the old device. Never send these bytes: the server knows their names only from that one, and would take a
   message that it has a second time. If the same bytes are not in the room, `decrypt` them with your own reader and show the person the text, to be written
   again. What stood in a letter can't be read by its writer, so keep the text of one that the person wrote beside it, or say to whom it was.

Without the waiting messages and the place, whatever came while a key was missing or after the backup is never shown, and nothing says so. Without the
indexes, an old message that somebody sends again looks new.

Only if all its history may be kept, use [Device](../device/src/lib.rt) to `restore` the backup, and never send from it or save it. `letters()`, `waiting()` and `unhandled()` show what it has.
Of `unsent()`, give what goes to a room to `read` under an id that is not in use, and its text is there. A new `Device` can't take the old readers, so
keep the old file as long as you want to read old messages, each time from a fresh `restore`. Check the same limit before opening a 0.3.0 room file.

**Two programs use one state.** Each does to the other what an old copy does, from the first message on. Take a lock before you read the file, and keep it until the program ends, as [the example store](../examples/local/src/lib.rt) does. A lock does not help against a copy on another computer: that is a second device, and needs its own login.

**`decrypt` gives `Gone`.** The secret for this letter is not there any more. Most often you have read it, and the server has sent it again. But it can also have come too late: a session keeps the secrets of only the 40 newest letters that are missing in a chain. Then **you have never seen it**. The session can't tell, and a forged letter can give this answer too. So look whether you have the id of its event. If not, treat it as lost: if you lack the key of a room, ask for it again.

**`UnknownKey`, or no session reads a letter.** What it said is lost. Begin a new session with the sender and write in it, at most once an hour, so that the next one arrives. That does not bring the lost letter back: ask for the keys of rooms that are missing.
