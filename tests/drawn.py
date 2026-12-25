"""What the calls make of the kernel's random bytes: each secret is one of its own, and without such bytes there is an error,
no secret, and the account or session as before.

Usage: drawn.py PROGRAM
"""

import collections
import ctypes
import struct
import sys

from driver import Driver

COUNT = 10
BASEPOINT = bytes([9]) + bytes(31)


def cut(saved, *places):
    return [saved[start:start + 32] for start in places]


def secrets_of(driver):
    """Every secret of new accounts, sessions and rooms, each as its public key for X25519, since of a session's base key only
    the public half is kept. Then the keys of secret storages, and the initialization vectors of secrets."""
    public = lambda secret: driver.bytes("x25519", secret, BASEPOINT)
    secrets, others = [], []
    for _ in range(COUNT):
        account = driver.call("new_account")
        for _ in range(3):
            driver.call("new_one_time", account)
        one_time = driver.bytes("one_time_keys", account)[:32]
        for _ in range(2):
            driver.call("new_fallback", account)
        # Kind and two secrets. Then the lists, with 1, a flag and two keys for each item, and 0 at the end of each.
        secrets += cut(driver.bytes("save_account", account), 1, 33, 67, 133, 199, 266, 332)

        # Kind, three public keys, the root and 1. Then the secret ratchet key.
        peer = driver.call("new_account")
        begun = driver.call("begin", peer, driver.call("identity_key", account), one_time)
        saved = driver.bytes("save_session", begun)
        others += [key.hex() for key in cut(saved, 33)]
        secrets += cut(saved, 130)
        _, message = driver.call("encrypt", begun, b"hello").split(" ")
        session, _ = driver.call("accept", account, driver.call("identity_key", peer), message).split(" ")
        driver.call("encrypt", session, b"an answer has a ratchet key of its own")
        secrets += cut(driver.bytes("save_session", session), 130)

        # Kind and index. Then four parts of the ratchet and the signing seed.
        secrets += cut(driver.bytes("save_sender", driver.call("new_sender")), 5, 37, 69, 101, 133)

        key = bytes(32)
        others += [driver.call("new_storage_key"), driver.call("check_key", key).split(" ")[0]]
        others.append(driver.call("seal", key, b"a name", b"a secret").split(" ")[0])
    return [public(secret).hex() for secret in secrets] + others


def without_randomness(answer):
    """Has the kernel answer `getrandom` with -`answer` in this process and in what it starts."""
    def instruction(code, jump_true, jump_false, value):
        return struct.pack("HBBI", code, jump_true, jump_false, value)

    load_word, jump_if_equal, give = 0x20, 0x15, 0x06
    getrandom, allow, error = 318, 0x7FFF0000, 0x00050000
    program = ctypes.create_string_buffer(b"".join([
        instruction(load_word, 0, 0, 0),
        instruction(jump_if_equal, 0, 1, getrandom),
        instruction(give, 0, 0, error | answer),
        instruction(give, 0, 0, allow),
    ]))
    libc = ctypes.CDLL(None, use_errno=True)
    no_new_privileges, set_seccomp, by_filter = 38, 22, 2

    def install():
        # Made here, so that `program` lives as long as its address is needed.
        filter_program = ctypes.create_string_buffer(struct.pack("HxxxxxxP", 4, ctypes.addressof(program)))
        if (libc.prctl(no_new_privileges, 1, 0, 0, 0) != 0
                or libc.prctl(set_seccomp, by_filter, ctypes.byref(filter_program), 0, 0) != 0):
            raise OSError(ctypes.get_errno(), "no filter for system calls")

    return install


def check_refusals(answer):
    """The states come from another program that has random bytes."""
    full, empty = Driver(sys.argv[1]), Driver(sys.argv[1], without_randomness(answer))
    alice, bob = full.call("new_account"), full.call("new_account")
    full.call("new_one_time", bob)
    begun = full.call("begin", alice, full.call("identity_key", bob), full.call("one_time_keys", bob))
    _, message = full.call("encrypt", begun, b"hello").split(" ")
    answering, _ = full.call("accept", bob, full.call("identity_key", alice), message).split(" ")

    account = empty.call("restore_account", full.call("save_account", bob))
    session = empty.call("restore_session", full.call("save_session", answering))
    calls = [("new_account",), ("new_sender",), ("new_one_time", account), ("new_fallback", account),
             ("begin", account, full.call("identity_key", alice), full.call("signing_key", alice)), ("encrypt", session, b"an answer"),
             ("new_storage_key",), ("check_key", bytes(32)), ("seal", bytes(32), b"a name", b"a secret")]
    for call in calls:
        name = empty.refusal(*call, unchanged=[("account", account), ("session", session)])
        if name != "NoRandomness":
            raise SystemExit(f"{call[0]}: getrandom answered -{answer}, and the error was {name}")
    return len(calls)


secrets = secrets_of(Driver(sys.argv[1]))
twice = [key for key, times in collections.Counter(secrets).items() if times > 1]
if twice:
    sys.exit(f"{len(twice)} of {len(secrets)} secrets came more than once")
print(f"{len(secrets)} secrets differ, and {sum(map(check_refusals, (0, 1, 11)))} calls without random bytes are refused")
