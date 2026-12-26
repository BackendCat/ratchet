# What to store, and when

ratchet has no files and no network. It changes a session in memory, and your program saves it. If that happens too late or in the wrong order, messages are lost for good, or two of them are encrypted with one key. This page is for whoever writes that part.

**One rule covers most of it: change, save, then send or show.** Save everything that a step has changed at once. Either all of it is in one file that is replaced as a whole, as [examples/room](../examples/room/src/place.rt) does it, or it is written in one transaction of a database. Then a crash leaves the state from before the step or the one after it, and both are good.

**If saving fails, end the program, or throw away all that it has in memory and read what is stored.** The memory is ahead of it then. A program that notes the error and goes on sends a message whose key is used again after the next start, and takes a letter for read that is stored nowhere.

## What there is to keep

| What | Its bytes | If it is lost | If an old copy comes back |
|---|---|---|---|
| The account | `Account::save` | The device is gone. Log in as a new one. | Letters to one-time keys that were made since can't be read. |
| Each session with a device, with whose it is, and which one read last | `Session::save` | What the other side writes in it can't be read, until one of you begins a new one. | It writes with keys that were used already, and the other side reads only one letter for each. |
| Your session for writing in a room, with its age, and whether its key is on the way to everybody | `GroupSession::save` | Nothing. Take a new one, and give its key to everybody again. | Two messages have one index and one key. |
| **Your own reader of that session** | `export_at(first_known_index())` | You can't read what you wrote yourself. | It is good. A reader does not change by reading. |
| The readers that others gave you, each with its room and who sent it | the same | Their messages can't be read. Ask for the key again. | They are good, but newer ones are missing. |
| The texts that letters brought | yours | Olm never reads a letter again. | The newer ones are missing. |
| Which index of a room was which event | yours | A repeated message looks like a new one. | The same, for the newer ones. |
| What you wrote and the server has not confirmed, as it was encrypted | yours | It never arrives. | It goes out again. The server knows it by its id, if it still remembers. |

None of these bytes are encrypted, and whoever has them reads along. Let only the owner open the file.

A "letter" is a message between two devices (Olm) here, and a "message" is one in a room (Megolm).

## Step by step

A crash can come between any two of these lines. [tests/storing.py](../tests/storing.py) tries that for each list.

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

**The file can't be used.** `restore` gives `None` for damaged bytes and for those of a newer version. So put a line with a version of your own in front, and look at that first. A program that takes "can't be read" for "nothing there" and begins anew writes over the only copy. Begin anew only if there is no file.

**An old copy comes back**, from a backup or a snapshot. Its account and its sessions are of no use any more, as the table says, and no byte in them tells that they are old. So a program can't find out by itself, and whoever restores a backup has to say so:

1. Log in as a new device, with a new `Account`.
2. Take only the readers and the texts out of the backup. `import` each reader. If there is one for its session already, put it in the place of that one only if `continues` is true and its `first_known_index()` is lower.
3. Log the old device out, so that nobody writes to it any more.

**Two programs use one state.** Each does to the other what an old copy does, from the first message on. Take a lock before you read the file, and keep it until the program ends, as [examples/room](../examples/room/src/place.rt) does. A lock does not help against a copy on another computer: that is a second device, and needs its own login.

**`decrypt` gives `Gone`.** The secret for this letter is not there any more. Most often you have read it, and the server has sent it again. But it can also have come too late: a session keeps the secrets of only the 40 newest letters that are missing in a chain. Then **you have never seen it**. The session can't tell, and a forged letter can give this answer too. So look whether you have the id of its event. If not, treat it as lost: if you lack the key of a room, ask for it again.

**`UnknownKey`, or no session reads a letter.** What it said is lost. Begin a new session with the sender and write in it, at most once an hour, so that the next one arrives. That does not bring the lost letter back: ask for the keys of rooms that are missing.
