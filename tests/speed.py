"""Times calls of this library, and the same ones of vodozemac where its Python package has them. Usage: tests/speed.py DRIVER

First what a client does all day, then the most that somebody else can make it compute with one message of 100 bytes. A longer
one also takes the time to hash and decrypt its bytes, which is in the last line."""

import base64
import statistics
import sys
import time

import vodozemac
from driver import Driver

driver = Driver(sys.argv[1])
TEXT = b"." * 100
LAST = 2**32 - 2


def to_text(message):
    return base64.b64encode(message).decode().rstrip("=")


def report(name, *calls, rounds=2000):
    # In turns, so that a busy moment meets all.
    times = [[] for _ in calls]
    for _ in range(rounds):
        for call, taken in zip(calls, times):
            start = time.perf_counter()
            call()
            taken.append((time.perf_counter() - start) * 1000)
    here, *there = map(statistics.median, times)
    print(f"{name}: {here:.2f} ms" + "".join(f", vodozemac {other:.2f} ms" for other in there), flush=True)


def with_wrong_code(message):
    return message[:-1] + bytes([message[-1] ^ 1])


report("the way to the test program and back, which is in each number here", lambda: driver.call("to_base64", b""))

# ---- Two devices

alice, bob = driver.call("new_account"), driver.call("new_account")
identity, bobs_identity = driver.bytes("identity_key", alice), driver.bytes("identity_key", bob)
driver.call("new_one_time", bob)
one_time = driver.bytes("one_time_keys", bob)
session = driver.call("begin", alice, bobs_identity, one_time)
first = bytes.fromhex(driver.call("encrypt", session, TEXT).split(" ")[1])
saved = driver.bytes("save_account", bob)

alices, their_account = vodozemac.Account(), vodozemac.Account()
their_account.generate_one_time_keys(1)
their_key = next(iter(their_account.one_time_keys.values()))
their_session = alices.create_outbound_session(their_account.curve25519_key, their_key)

report("begin a session", lambda: driver.call("begin", alice, bobs_identity, one_time),
       lambda: alices.create_outbound_session(their_account.curve25519_key, their_key))
report("write to a device", lambda: driver.call("encrypt", session, TEXT), lambda: their_session.encrypt(TEXT))
report("read the first message of a session, after restoring the account",
       lambda: driver.call("accept", driver.call("restore_account", saved), identity, first), rounds=300)

far = driver.call("begin", alice, bobs_identity, one_time)
for _ in range(2000):
    driver.call("encrypt", far, b"")
forged = with_wrong_code(bytes.fromhex(driver.call("encrypt", far, TEXT).split(" ")[1]))
report("worst: refuse a first message with 2000 missing in front of it and a wrong code",
       lambda: driver.refusal("accept", bob, identity, forged), rounds=300)

# ---- A room

sender = driver.call("new_sender")
key = driver.bytes("session_key", sender)
reader = driver.call("new_reader", key)
message = driver.bytes("write", sender, TEXT)
their_sender = vodozemac.GroupSession()
their_reader = vodozemac.InboundGroupSession(vodozemac.SessionKey(to_text(key)))

report("write to a room", lambda: driver.call("write", sender, TEXT), lambda: their_sender.encrypt(TEXT))
report("read a message of a room, at the first index", lambda: driver.call("read", reader, message),
       lambda: their_reader.decrypt(vodozemac.MegolmMessage.from_bytes(message)))

# The sender's session at the last index but one, where each of the four parts has changed 255 times.
seed = driver.bytes("save_sender", sender)[133:]
late = driver.call("restore_sender", bytes([3]) + driver.bytes("export", reader, LAST)[1:133] + seed)
last = driver.bytes("write", late, TEXT)
report("worst: read one that is 2^32 - 2 messages later", lambda: driver.call("read", reader, last))
report("refuse one with a wrong signature", lambda: driver.refusal("read", reader, with_wrong_code(last)))

# ---- The rest

storage_key = bytes(range(32))
iv, code = (it.encode() for it in driver.call("check_key", storage_key).split(" "))
recovery_key = driver.call("key_text", storage_key).encode()
report("read a recovery key and compare it with its check", lambda: driver.call("read_key", recovery_key, iv, code))
large_message = driver.bytes("write", sender, b"." * (48 * 1024))
report("read a room's message of 48 KiB", lambda: driver.call("read", reader, large_message), rounds=300)
