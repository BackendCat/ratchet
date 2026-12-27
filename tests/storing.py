"""Plays the lists of `docs/storing.md`, each with a crash after every line of it. After a crash, a new process goes on from what was
stored, and the list has to end as if nothing had happened. Then come the wrong orders that the page warns of: each has to lose what the
page says, or the page would warn of nothing.

Usage: storing.py PROGRAM
"""

import sys
from base64 import b64encode

from driver import Driver, Refused

SELF_SIGNING = b"m.cross_signing.self_signing"
MASTER = b"m.cross_signing.master"
count = 0


class Crash(Exception):
    pass


class Device:
    """One run of a program: a process, which forgets everything at its end, and a disk, which doesn't."""

    def __init__(self, disk, lines_before_crash=None):
        self.disk = disk
        self.left = lines_before_crash
        self.call = (driver := Driver(sys.argv[1])).call
        self.process = driver.process

    def line_done(self):
        """Stands behind each line of a list."""
        if self.left == 0:
            raise Crash
        if self.left is not None:
            self.left -= 1

    def save(self, **changed):
        """All at once, as in one transaction."""
        self.disk.update(changed)

    def end(self):
        self.process.kill()
        self.process.communicate()


def check(found, wanted, what):
    global count
    count += 1
    if found != wanted:
        sys.exit(f"storing: {what}: {str(found)[:200]}, and {str(wanted)[:200]} was expected")


def refused(name, what, call, *words):
    try:
        call(*words)
    except Refused as error:
        return check(str(error), name, what)
    sys.exit(f"storing: {what}: it was not refused")


def crash_anywhere(what, new_world, program, is_well):
    """`new_world` gives the disk and everything outside of the program, `program` plays the list, and `is_well` looks at the end."""
    lines = 0
    while True:
        disk, outside = new_world()
        device = Device(disk, lines)
        try:
            program(device, outside)
            has_crashed = False
        except Crash:
            has_crashed = True
        device.end()
        if has_crashed:
            device = Device(disk)
            program(device, outside)
            device.end()
        device = Device(disk)
        is_well(device, outside, f"{what}, crash after line {lines}" if has_crashed else what)
        device.end()
        if not has_crashed:
            check(lines > 1, True, f"{what} has lines to crash after")
            return
        lines += 1


other = Device({}).call


def letter_to(identity, key, *texts):
    """A device that nobody knows yet writes these, in one session. Its identity key, and the letters."""
    account = other("new_account")
    session = other("begin", account, identity, key)
    return other("identity_key", account), [other("encrypt", session, text).split(" ") for text in texts]


# ---- Give out keys

def give_out_keys(device, server):
    call, disk = device.call, device.disk
    if "account" not in disk:
        device.save(account=call("save_account", call("new_account")))
    account = call("restore_account", disk["account"])
    if "is_done" in disk:
        return
    if call("one_time_keys", account) == "-":
        call("new_one_time", account)
        call("new_fallback", account)
        device.line_done()
        device.save(account=call("save_account", account))
        device.line_done()
    keys = call("one_time_keys", account) + call("fallback_key", account)
    server["identity"] = call("identity_key", account)
    server["uploads"].append(keys)
    device.line_done()
    call("published", account, keys)
    device.save(account=call("save_account", account), is_done=True)
    device.line_done()


def keys_are_there(device, server, what):
    account = device.call("restore_account", device.disk["account"])
    check(len(set(server["uploads"])), 1, f"{what}: each try has the same keys")
    check(device.call("one_time_keys", account), "-", f"{what}: nothing is left to upload")
    for at in (0, 64):
        sender, [(_, letter)] = letter_to(server["identity"], server["uploads"][0][at:at + 64], b"hello")
        check(device.call("accept", account, sender, letter).split(" ")[1], b"hello".hex(), f"{what}: a key that was given out works")


def keys_in_the_wrong_order():
    device = Device({})
    account = device.call("new_account")
    device.save(account=device.call("save_account", account))
    device.call("new_one_time", account)
    uploaded = device.call("one_time_keys", account)
    device.end()
    device = Device(device.disk)
    account = device.call("restore_account", device.disk["account"])
    sender, [(_, letter)] = letter_to(device.call("identity_key", account), uploaded, b"hello")
    refused("UnknownKey", "a key that was uploaded before it was saved", device.call, "accept", account, sender, letter)

    # New keys for each try push out the one that the server has.
    device.call("new_fallback", account)
    uploaded = device.call("fallback_key", account)
    sender, [(_, letter)] = letter_to(device.call("identity_key", account), uploaded, b"hello")
    for _ in range(2):
        device.call("new_fallback", account)
    refused("UnknownKey", "a fallback key after two newer ones", device.call, "accept", account, sender, letter)
    device.end()


# ---- Begin a room, and write

MESSAGES = 3


def new_room():
    """A session with another device on the disk, and outside its other end."""
    ours, theirs = pair()
    return {"session": other("save_session", ours)}, {"theirs": theirs, "letters": [], "messages": []}


def write_in_a_room(device, server):
    call, disk = device.call, device.disk
    if "is_ready" not in disk:
        sender, reader = call("new_room").split(" ")
        device.line_done()
        device.save(sender=call("save_sender", sender), reader=call("export", reader, call("first_known", reader)))
        device.line_done()
        session = call("restore_session", disk["session"])
        letter = call("encrypt", session, bytes.fromhex(call("session_key", sender)))
        device.line_done()
        device.save(session=call("save_session", session), letter=letter, is_ready=True)
        device.line_done()
    if "is_letter_confirmed" not in disk:
        server["letters"].append(disk["letter"])
        device.line_done()
        device.save(is_letter_confirmed=True)
        device.line_done()
    sender = call("restore_sender", disk["sender"])
    for at in range(MESSAGES):
        if disk.get(f"confirmed {at}"):
            continue
        if f"message {at}" not in disk:
            # Whoever writes again after a crash writes something else.
            message = call("write", sender, f"{at} in process {device.process.pid}".encode())
            device.line_done()
            device.save(sender=call("save_sender", sender), **{f"message {at}": message})
            device.line_done()
        server["messages"].append((at, disk[f"message {at}"]))
        device.line_done()
        device.save(**{f"confirmed {at}": True})
        device.line_done()


def room_is_whole(device, server, what):
    own = device.call("import", device.disk["reader"])
    check(len(set(server["letters"])), 1, f"{what}: one letter with the key goes out, also in a second try")
    key = other("decrypt", server["theirs"], *server["letters"][0].split(" "))
    others = other("new_reader", bytes.fromhex(key))
    messages = sorted(set(server["messages"]))
    check([at for at, _ in messages], list(range(MESSAGES)), f"{what}: a second try has the same id and the same bytes")
    for at, message in messages:
        check(device.call("read", own, message).split(" ")[0], str(at), f"{what}: the writer reads its own messages, one at each index")
        check(other("read", others, message), device.call("read", own, message), f"{what}: the others read the same")


def room_in_the_wrong_order():
    device = Device({})
    sender, _ = device.call("new_room").split(" ")
    device.save(sender=device.call("save_sender", sender))
    first = device.call("write", sender, b"sent before it was saved")
    device.end()
    device = Device(device.disk)
    sender = device.call("restore_sender", device.disk["sender"])
    reader = device.call("new_reader", device.call("session_key", sender))
    second = device.call("write", sender, b"another text")
    check([device.call("read", reader, it).split(" ")[0] for it in (first, second)], ["0", "0"], "two messages have one index")

    # Without the reader from the beginning.
    late = device.call("new_reader", device.call("session_key", sender))
    refused("TooEarly", "a reader that was made after the first message", device.call, "read", late, first)
    device.end()


# ---- Read letters

def new_mail():
    """An account on the disk, and on the server three letters to it. The second has the key of a room, and it comes first."""
    account = other("new_account")
    other("new_one_time", account)
    sender = other("new_sender")
    texts = [b"hello", bytes.fromhex(other("session_key", sender)), b"bye"]
    identity, letters = letter_to(other("identity_key", account), other("one_time_keys", account), *texts)
    mail = [(f"event {at}", identity, letters[at], texts[at]) for at in (1, 0, 2)]
    return {"account": other("save_account", account)}, {"mail": mail, "message": other("write", sender, b"in the room")}


def opened(device, identity, kind, letter):
    """The text, and what has changed."""
    call, disk = device.call, device.disk
    if "session" in disk:
        session = call("restore_session", disk["session"])
        if call("is_begun_by", session, letter) == "true":
            return call("decrypt", session, kind, letter), {"session": call("save_session", session)}
    account = call("restore_account", disk["account"])
    session, plain = call("accept", account, identity, letter).split(" ")
    return plain, {"session": call("save_session", session), "account": call("save_account", account)}


def read_letters(device, server):
    disk = device.disk
    for at in range(disk.get("place", 0), len(server["mail"])):
        _, identity, (kind, letter), _ = server["mail"][at]
        plain, changed = opened(device, identity, kind, letter)
        device.line_done()
        device.save(**changed, texts=disk.get("texts", []) + [plain], place=at + 1)
        device.line_done()


def read_letters_into_another_store(device, server):
    """The texts first, under the ids of their events, and then the session."""
    disk = device.disk
    for at in range(disk.get("place", 0), len(server["mail"])):
        event, identity, (kind, letter), _ = server["mail"][at]
        plain, changed = opened(device, identity, kind, letter)
        device.line_done()
        disk.setdefault("texts by event", {})[event] = plain
        device.line_done()
        device.save(**changed, place=at + 1)
        device.line_done()


def all_is_read(device, server, what):
    disk = device.disk
    texts = disk["texts"] if "texts" in disk else list(disk["texts by event"].values())
    check(texts, [text.hex() for _, _, _, text in server["mail"]], f"{what}: each text is there once")
    account = device.call("restore_account", disk["account"])
    _, identity, (_, letter), _ = server["mail"][0]
    refused("UnknownKey", f"{what}: a letter that began a session begins no second one", device.call, "accept", account, identity, letter)
    reader = device.call("new_reader", texts[0])
    check(device.call("read", reader, server["message"]), f"0 {b'in the room'.hex()}", f"{what}: the room can be read")


def letters_in_the_wrong_order():
    disk, server = new_mail()
    device = Device(disk)
    _, identity, (kind, letter), _ = server["mail"][0]
    _, changed = opened(device, identity, kind, letter)
    device.save(**changed)
    device.end()
    device = Device(disk)
    refused("Gone", "a text that was not saved before its session", opened, device, identity, kind, letter)
    device.end()


# ---- Read in a room

def read_in_a_room():
    device = Device({})
    call = device.call
    sender, reader = call("new_room").split(" ")
    events = {}

    def met(event, message):
        index = call("read", reader, message).split(" ")[0]
        return "new" if events.setdefault(index, event) == event and index not in seen else "again" if events[index] == event else "copy"

    seen = set()
    first, second = call("write", sender, b"yes"), call("write", sender, b"no")
    check(met("a", second), "new", "a message")
    seen.add("1")
    check(met("b", first), "new", "a message that was overtaken")
    seen.add("0")
    check(met("a", second), "again", "the same event")
    check(met("c", second), "copy", "an old message under another id")
    device.end()


TEXTS = [b"first", b"second", b"after the key"]


def new_timeline():
    """Two messages are there before the key of their room, one comes again, and one is new after it."""
    sender = other("new_sender")
    key = other("session_key", sender)
    first, second, third = (other("write", sender, text) for text in TEXTS)
    return {"waiting": [], "place": 0}, {"sent": [("a", first), ("b", second), ("key", key), ("a", first), ("c", third)], "acts": []}


def read_waiting(device):
    call, disk = device.call, device.disk
    if "reader" not in disk or not disk["waiting"]:
        return
    reader = call("import", disk["reader"])
    events, texts = dict(disk.get("events", {})), dict(disk.get("texts", {}))
    for event, message in disk["waiting"]:
        index, plain = call("read", reader, message).split(" ")
        if events.setdefault(index, event) == event:
            texts[event] = plain
    device.line_done()
    device.save(events=events, texts=texts, waiting=[])
    device.line_done()


def read_messages(device, server):
    call, disk = device.call, device.disk
    read_waiting(device)
    for at in range(disk["place"], len(server["sent"])):
        event, message = server["sent"][at]
        if event == "key":
            device.save(reader=call("export", call("new_reader", bytes.fromhex(message)), 0), place=at + 1)
        else:
            # What has just come waits like what can't be read yet.
            device.save(waiting=disk["waiting"] + [(event, message)], place=at + 1)
        device.line_done()
        read_waiting(device)
    for event, plain in disk["texts"].items():
        if event not in disk.get("shown", []):
            server["acts"].append(plain)
            device.line_done()
            device.save(shown=disk.get("shown", []) + [event])
            device.line_done()


def each_is_shown(device, server, what):
    check(list(dict.fromkeys(server["acts"])), [text.hex() for text in TEXTS], f"{what}: each message is shown")
    check(len(server["acts"]) <= len(TEXTS) + 1, True, f"{what}: only the one at the crash is shown again")
    check(device.disk["events"], {"0": "a", "1": "b", "2": "c"}, f"{what}: each index has its event")


# ---- Move to a new recovery key

SECRETS = {name: b64encode(bytes([at]) * 32).rstrip(b"=") for at, name in enumerate((SELF_SIGNING, MASTER))}


def new_storage():
    old = bytes(range(32))
    entries = {("old", name): other("seal", old, name, secret).split(" ") for name, secret in SECRETS.items()}
    server = {"default": "old", "checks": {"old": other("check_key", old).split(" ")}, "entries": entries}
    server["published"] = {name: other("stored_key", secret) for name, secret in SECRETS.items()}
    # What the person has written down, by the id of the key.
    server["paper"] = {"old": other("key_text", old)}
    return {}, server


def words(parts):
    return [part.encode() for part in parts]


def opens_all(call, server, key):
    """Whether what the person wrote down opens every secret under this key, each the one that is published."""
    text = server["paper"][key].encode()
    call("read_key", text, *words(server["checks"][key]))
    raw = key_bytes(text)
    for name in SECRETS:
        secret = call("open", raw, name, *words(server["entries"][key, name]))
        if call("stored_key", secret) != server["published"][name]:
            return False
    return True


def key_bytes(text):
    """The driver takes a storage key as its bytes: they are behind the two that each recovery key begins with."""
    symbols = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    number = 0
    for symbol in text.replace(b" ", b""):
        number = 58 * number + symbols.index(symbol)
    return number.to_bytes(35)[2:34]


def copy_storage(device, server):
    call = device.call
    # A key of an earlier try is not used again, since nobody knows how far that came.
    key = f"new {len(server['paper'])}"
    server["paper"][key] = call("new_storage_key")
    device.line_done()
    raw = key_bytes(server["paper"][key].encode())
    server["checks"][key] = call("check_key", raw).split(" ")
    device.line_done()
    old = key_bytes(server["paper"]["old"].encode())
    for name in SECRETS:
        secret = call("open", old, name, *words(server["entries"]["old", name]))
        server["entries"][key, name] = call("seal", raw, name, secret).split(" ")
        device.line_done()
    return key


def move_storage(device, server):
    key = server["default"]
    if key == "old":
        key = copy_storage(device, server)
    # A crash can leave some old entries after the switch. Check the new ones again before deleting any.
    check(opens_all(device.call, server, key), True, "the new storage opens with the text on paper")
    device.line_done()
    if server["default"] == "old":
        server["default"] = key
        device.line_done()
    for name in SECRETS:
        if ("old", name) in server["entries"]:
            del server["entries"]["old", name]
            device.line_done()


def storage_opens(device, server, what):
    check(server["default"] != "old", True, f"{what}: the new key is the default")
    check(opens_all(device.call, server, server["default"]), True, f"{what}: the default key opens each secret")
    check(any(key == "old" for key, _ in server["entries"]), False, f"{what}: old entries remain")


def half_a_storage():
    """At every crash, the key that is the default then opens everything. A check alone does not say so."""
    lines = 0
    while True:
        _, server = new_storage()
        device = Device({}, lines)
        try:
            move_storage(device, server)
            break
        except Crash:
            check(opens_all(other, server, server["default"]), True, f"the default key after line {lines}")
        finally:
            device.end()
        lines += 1
    check(lines, 8, "lines of the move")

    _, server = new_storage()
    new = bytes(range(32, 64))
    text, iv_and_mac = other("key_text", new), other("check_key", new).split(" ")
    check(other("read_key", text.encode(), *words(iv_and_mac)), text, "the new key fits its check")
    entry = words(server["entries"]["old", SELF_SIGNING])
    refused("Code", "a secret that was not moved, though the check of the new key is right", other, "open", new, SELF_SIGNING, *entry)


# ---- When something goes wrong

def pair():
    """Two devices with a session, in which each has written to the other."""
    account = other("new_account")
    other("new_one_time", account)
    peer = other("new_account")
    ours = other("begin", peer, other("identity_key", account), other("one_time_keys", account))
    theirs, _ = other("accept", account, other("identity_key", peer), other("encrypt", ours, b"hello").split(" ")[1]).split(" ")
    other("decrypt", ours, *other("encrypt", theirs, b"hello").split(" "))
    return ours, theirs


def unusable_files():
    ours, _ = pair()
    room = other("new_sender")
    for kind, saved in (("account", other("save_account", other("new_account"))), ("session", other("save_session", ours)),
                        ("sender", other("save_sender", room))):
        for what, changed in (("newer", "ff" + saved[2:]), ("cut", saved[:-2]), ("empty", "-")):
            refused("None", f"{what} bytes of a {kind}", other, f"restore_{kind}", changed)


def old_copies():
    """The same happens if two programs go on from one state."""
    ours, theirs = pair()
    copy = other("save_session", ours)
    letter = other("encrypt", theirs, b"to the first one").split(" ")
    check(other("decrypt", ours, *letter), b"to the first one".hex(), "a letter")
    check(other("decrypt", other("restore_session", copy), *letter), b"to the first one".hex(), "the same letter in an old copy")

    # The first letter after an answer has a new key from the system, so the copy is made after that one.
    ours, theirs = pair()
    other("decrypt", theirs, *other("encrypt", ours, b"one").split(" "))
    copy = other("save_session", ours)
    check(other("decrypt", theirs, *other("encrypt", ours, b"two").split(" ")), b"two".hex(), "a letter")
    late = other("encrypt", other("restore_session", copy), b"from an old copy").split(" ")
    refused("Gone", "a letter from an old copy", other, "decrypt", theirs, *late)

    account = other("new_account")
    copy = other("save_account", account)
    other("new_one_time", account)
    sender, [(_, letter)] = letter_to(other("identity_key", account), other("one_time_keys", account), b"hello")
    refused("UnknownKey", "a key that was made after the copy", other, "accept", other("restore_account", copy), sender, letter)

    # The file of a device shows what had not gone out.
    file = other("new_device").split(" ")[0]
    letters, waiting, texts = other("old_device", bytes.fromhex(file)).split(" ")
    check((letters, waiting, texts), ("2", "1", f"{b'one'.hex()},{b'two'.hex()}"), "what an old file of a device has")

    # The reader in the copy reads what was written since.
    sender, reader = other("new_room").split(" ")
    copy = other("export", reader, 0)
    for at in range(3):
        message = other("write", sender, b"later")
    check(other("read", other("import", copy), message), f"2 {b'later'.hex()}", "a reader out of a backup")


def gone():
    for missing in (40, 41):
        ours, theirs = pair()
        letters = [other("encrypt", ours, bytes([at])).split(" ") for at in range(missing + 1)]
        other("decrypt", theirs, *letters[-1])
        refused("Gone", "a letter that was read", other, "decrypt", theirs, *letters[-1])
        if missing == 40:
            check(other("decrypt", theirs, *letters[0]), "00", "a letter that 39 newer ones were missing with")
        else:
            refused("Gone", "a letter that was never read, as 40 newer ones were missing too", other, "decrypt", theirs, *letters[0])
            check(other("decrypt", theirs, *letters[40]), "28", "the newest skipped letter")
            restored = other("restore_session", other("save_session", theirs))
            refused("Gone", "a free slot cannot recover a dropped letter", other, "decrypt", restored, *letters[0])
            for at in range(1, 40):
                check(other("decrypt", restored, *letters[at]), bytes([at]).hex(), f"still saved at {at}")


crash_anywhere("keys", lambda: ({}, {"uploads": []}), give_out_keys, keys_are_there)
keys_in_the_wrong_order()
crash_anywhere("a room", new_room, write_in_a_room, room_is_whole)
room_in_the_wrong_order()
crash_anywhere("letters", new_mail, read_letters, all_is_read)
crash_anywhere("letters in two stores", new_mail, read_letters_into_another_store, all_is_read)
letters_in_the_wrong_order()
read_in_a_room()
crash_anywhere("messages", new_timeline, read_messages, each_is_shown)
crash_anywhere("a new recovery key", new_storage, move_storage, storage_opens)
half_a_storage()
unusable_files()
old_copies()
gone()
print(f"the lists of docs/storing.md hold at each crash: {count} results are right")
