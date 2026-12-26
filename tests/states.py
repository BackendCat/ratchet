"""Accounts and sessions that released versions saved, in `states/VERSION.json`, with messages that each still has to read.
A person who updates has only such bytes, so these files are never changed, and each release adds one.

Usage: states.py PROGRAM           reads every file
       states.py PROGRAM VERSION   writes the file of a version that is about to be released
"""

import json
import pathlib
import sys

from driver import Driver

driver = Driver(sys.argv[1])
folder = pathlib.Path(__file__).parent / "states"


def session_from(account, peer, key):
    return driver.call("begin", account, driver.call("identity_key", peer), key)


def keys_in(text):
    return [text[at:at + 64] for at in range(0, len(text), 64)]


def written(session, plain):
    kind, message = driver.call("encrypt", session, plain.encode()).split(" ")
    return {"kind": kind, "message": message, "plain": plain}


def read(session, it):
    return bytes.fromhex(driver.call("decrypt", session, it["kind"], it["message"])).decode() == it["plain"]


def made():
    alice, bob = driver.call("new_account"), driver.call("new_account")
    identity = driver.call("identity_key", alice)
    for _ in range(3):
        driver.call("new_one_time", bob)
    keys = keys_in(driver.call("one_time_keys", bob))
    driver.call("new_fallback", bob)
    keys.append(driver.call("fallback_key", bob))
    driver.call("published", bob, "".join(keys[1:]))
    driver.call("new_fallback", bob)
    keys.append(driver.call("fallback_key", bob))
    begun = [session_from(alice, bob, key) for key in keys]
    firsts = [written(it, f"to key {at}") for at, it in enumerate(begun)]
    account = {"saved": driver.call("save_account", bob), "from": identity, "firsts": firsts}

    # Alice has read nothing. Bob has two chains, with one late message in each, and Alice's side has a late one too.
    ours = begun[0]
    unanswered = driver.call("save_session", ours)
    theirs = driver.call("accept", bob, identity, firsts[0]["message"]).split(" ")[0]
    late = [written(ours, "late in the first chain")]
    assert read(theirs, written(ours, "in time"))
    answers = [written(theirs, "late answer"), written(theirs, "answer")]
    assert read(ours, answers[1])
    late.append(written(ours, "late in the second chain"))
    assert read(theirs, written(ours, "in time again"))
    sessions = [
        {"saved": unanswered, "reads": answers},
        {"saved": driver.call("save_session", theirs), "reads": late},
        {"saved": driver.call("save_session", ours), "reads": answers[:1]},
    ]

    sender = driver.call("new_sender")
    for _ in range(300):
        driver.call("write", sender, b"")
    reader = driver.call("new_reader", driver.call("session_key", sender))
    room = {"sender": driver.call("save_sender", sender), "reader": driver.call("export", reader, 300)}
    room["message"] = driver.call("write", sender, b"in the room")
    device = dict(zip(("saved", "from", "letter"), driver.call("new_device").split(" ")))
    return {"account": account, "sessions": sessions, "room": room, "device": device}


def check(it):
    """Each state reads its messages, and the restored sides go on together."""
    account = it["account"]
    for first in account["firsts"]:
        restored = driver.call("restore_account", account["saved"])
        plain = driver.call("accept", restored, account["from"], first["message"]).split(" ")[1]
        assert bytes.fromhex(plain).decode() == first["plain"], first["plain"]

    restored = []
    for session in it["sessions"]:
        restored.append(driver.call("restore_session", session["saved"]))
        for message in session["reads"]:
            assert read(restored[-1], message), message["plain"]
    _, bob, alice = restored
    for writer, reader in ((alice, bob), (bob, alice), (alice, bob)):
        assert read(reader, written(writer, "after the update"))

    room = it["room"]
    sender, reader = driver.call("restore_sender", room["sender"]), driver.call("import", room["reader"])
    assert driver.call("write", sender, b"in the room") == room["message"], "a room's message"
    assert driver.call("read", reader, room["message"]) == f"300 {b'in the room'.hex()}", "a room's message, read"

    # Since 0.4.0: letters, waiting messages, the queue and what is to do. The letter brings the key for message 102.
    if device := it.get("device"):
        told = driver.call("read_device", device["saved"], device["from"], device["letter"])
        assert told == "2/1/0,1,2,3/101 new;3/0/0,1,2,3/102 waits;3/0/0,1,2,3,4/102 waits", told


if len(sys.argv) > 2:
    with open(folder / f"{sys.argv[2]}.json", "x") as file:
        json.dump(made(), file, indent=1)
        file.write("\n")
files = sorted(folder.glob("*.json"))
for version in ("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.4.1", "1.0.0"):
    if folder / f"{version}.json" not in files:
        sys.exit(f"missing states of {version}")
for file in files:
    state = json.loads(file.read_text())
    if file.stem.startswith(("0.4.", "1.")) and not state.get("device"):
        sys.exit(f"missing device of {file.stem}")
    check(state)
    print(f"the states of {file.stem} are read")
