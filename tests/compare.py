"""Compares the unproved build of the calls with other implementations: pyca/cryptography for the ciphers, and vodozemac for
the two protocols, in both directions, in long random conversations where messages are late, lost, repeated and changed.

Usage: compare.py PROGRAM [SEED]
"""

import base64
import hashlib
import random
import sys

import vodozemac
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from driver import Driver

driver = Driver(sys.argv[1])
seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(2**32)
dice = random.Random(seed)
checks = 0


def check(got, wanted, what):
    global checks
    checks += 1
    if got != wanted:
        raise SystemExit(f"seed {seed}: {what}: got {str(got)[:200]}, wanted {str(wanted)[:200]}")


def to_text(data):
    return base64.b64encode(data).decode().rstrip("=")


def from_text(text):
    return base64.b64decode(text + "=" * (-len(text) % 4))


def some_bytes(longest=100):
    return dice.randbytes(dice.randrange(longest + 1))


def flipped(data):
    changed = bytearray(data)
    changed[dice.randrange(len(changed))] ^= 1 << dice.randrange(8)
    return bytes(changed)


def again(kind, it):
    """Now and then, what comes back from its saved bytes in place of the thing itself."""
    if dice.random() < 0.8:
        return it
    return driver.call(f"restore_{kind}", driver.bytes(f"save_{kind}", it))


def is_error(answer):
    return answer in ("Malformed", "OtherSession", "UnknownChain", "WeakKey", "Used", "Gap", "Code", "Text",
                      "Signature", "TooEarly", "SessionKeyError")


# ---- The parts

def compare_parts():
    for length in range(200):
        message = dice.randbytes(length)
        key, iv = dice.randbytes(32), dice.randbytes(16)
        check(driver.bytes("sha512", message), hashlib.sha512(message).digest(), "sha512")

        padder = padding.PKCS7(128).padder()
        padded = padder.update(message) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        check(driver.bytes("encrypt_cbc", key, iv, message), encryptor.update(padded) + encryptor.finalize(), "cbc")

        salt, info, count = some_bytes(80), some_bytes(), dice.randrange(1, 300)
        wanted = HKDF(hashes.SHA256(), count, salt, info).derive(message)
        check(driver.bytes("hkdf", salt, message, info, count), wanted, "hkdf")

        text = to_text(message)
        check(driver.call("to_base64", message), text or "", "to_base64")
        if text:
            check(driver.bytes("from_base64", text.encode()), message, "from_base64")
            padded = base64.b64encode(message)
            check(driver.bytes("from_base64", padded), message, "padded base64")
            check(driver.call("from_base64", padded + b"="), "none", "base64 with too much padding")
            if padded.endswith(b"=="):
                check(driver.call("from_base64", padded[:-1]), "none", "base64 with too little padding")
            check(driver.call("from_base64", text.encode() + b"\n"), "none", "base64 with a line break")

        signer = ed25519.Ed25519PrivateKey.from_private_bytes(key)
        public, signature = signer.public_key().public_bytes_raw(), signer.sign(message)
        check(driver.bytes("public_key", key), public, "public key")
        check(driver.bytes("sign", key, message), signature, "sign")
        check(driver.call("verify", public, message, signature), "true", "verify")
        check(driver.call("verify", public, message, flipped(signature)), "false", "verify a changed signature")
        check(driver.call("verify", flipped(public), message, signature), "false", "verify with a changed key")

        point = x25519.X25519PrivateKey.from_private_bytes(iv + iv).public_key()
        shared = x25519.X25519PrivateKey.from_private_bytes(key).exchange(point)
        check(driver.bytes("x25519", key, point.public_bytes_raw()), shared, "x25519")


# ---- Megolm

def read(reader, message):
    answer = driver.call("read", reader, message)
    if is_error(answer):
        return answer
    index, plain = answer.split(" ")
    return int(index), b"" if plain == "-" else bytes.fromhex(plain)


def their_read(reader, message):
    try:
        it = reader.decrypt(vodozemac.MegolmMessage.from_bytes(message))
        return it.message_index, it.plaintext
    except Exception as error:
        return type(error).__name__


def compare_rooms(rounds):
    for _ in range(rounds):
        # We write, and both read.
        sender = driver.call("new_sender")
        for _ in range(dice.choice([0, 1, 3, 255, 257, 700])):
            driver.call("write", sender, b"")
        start = int(driver.call("sender_index", sender))
        key = driver.bytes("session_key", sender)
        ours = driver.call("new_reader", key)
        theirs = vodozemac.InboundGroupSession(vodozemac.SessionKey(to_text(key)))
        check(to_text(driver.bytes("sender_id", sender)), theirs.session_id, "session id")
        check(theirs.first_known_index, start, "first index")
        sent = []
        for _ in range(40):
            sender = again("sender", sender)
            plain = some_bytes()
            sent.append((plain, driver.bytes("write", sender, plain)))
        compare_readers(ours, theirs, sent, start)

        # They write, and both read.
        sender = vodozemac.GroupSession()
        for _ in range(dice.choice([0, 1, 255, 257, 700])):
            sender.encrypt(b"")
        start = sender.message_index
        key = from_text(sender.session_key.to_base64())
        ours = driver.call("new_reader", key)
        check(driver.call("new_reader", flipped(key)), "SessionKeyError", "changed session key")
        check(driver.call("new_reader", key[:dice.randrange(229)]), "SessionKeyError", "cut session key")
        theirs = vodozemac.InboundGroupSession(sender.session_key)
        sent = [(plain, sender.encrypt(plain).to_bytes()) for plain in (some_bytes() for _ in range(40))]
        compare_readers(ours, theirs, sent, start)


def compare_readers(ours, theirs, sent, start):
    order = [(start + at, *it) for at, it in enumerate(sent)]
    dice.shuffle(order)
    for index, plain, message in order + order[:5]:
        check(read(ours, message), (index, plain), "read")
        check(their_read(theirs, message), (index, plain), "read by vodozemac")
        check(is_error(read(ours, flipped(message))), True, "changed message")
        check(is_error(read(ours, message[:dice.randrange(len(message))])), True, "cut message")

    at = start + dice.randrange(len(sent))
    exported = driver.bytes("export", ours, at)
    check(to_text(exported), theirs.export_at(at).to_base64(), "export")
    if start > 0:
        check(driver.call("export", ours, start - 1), "none", "export of what is not known")
    late = driver.call("import", exported)
    check(int(driver.call("first_known", late)), at, "first index after import")
    driver.call("advance", ours, at)
    for index, plain, message in order:
        wanted = (index, plain) if index >= at else "TooEarly"
        check(read(late, message), wanted, "read after import")
        check(read(ours, message), wanted, "read after advance")


def compare_far_indices():
    """The ratchet at indices that no conversation reaches, by exports."""
    for _ in range(300):
        first = dice.randrange(2**dice.randrange(1, 33))
        exported = bytes([1]) + first.to_bytes(4, "big") + dice.randbytes(128) + bytes(32)
        ours = driver.call("import", exported)
        theirs = vodozemac.InboundGroupSession.import_session(vodozemac.ExportedSessionKey(to_text(exported)))
        for _ in range(3):
            at = min(first + dice.randrange(2**dice.randrange(1, 33)), 2**32 - 1)
            check(to_text(driver.bytes("export", ours, at)), theirs.export_at(at).to_base64(), f"export {first} {at}")


# ---- Olm. Each side is one of ours or one of vodozemac's.

class Ours:
    def __init__(self):
        self.account = driver.call("new_account")
        self.identity = driver.bytes("identity_key", self.account)

    def one_time_key(self):
        driver.call("new_one_time", self.account)
        key = driver.bytes("one_time_keys", self.account)
        driver.call("published", self.account, key)
        check(driver.bytes("one_time_keys", self.account), b"", "published keys")
        return key

    def begin(self, identity, one_time):
        self.account = again("account", self.account)
        self.session = driver.call("begin", self.account, identity, one_time)

    def accept(self, identity, kind, message):
        self.account = again("account", self.account)
        check(kind, 0, "kind of the first message")
        check(driver.call("accept", self.account, flipped(identity), message), "OtherIdentity", "other identity")
        check(" " in driver.call("accept", self.account, identity, flipped(message)), False, "changed first message")
        self.session, plain = driver.call("accept", self.account, identity, message).split(" ")
        check(driver.call("accept", self.account, identity, message), "UnknownKey", "used one-time key")
        return b"" if plain == "-" else bytes.fromhex(plain)

    def encrypt(self, plain):
        self.session = again("session", self.session)
        kind, message = driver.call("encrypt", self.session, plain).split(" ")
        return int(kind), bytes.fromhex(message)

    def decrypt(self, kind, message):
        self.session = again("session", self.session)
        answer = driver.call("decrypt", self.session, kind, message)
        return None if is_error(answer) else b"" if answer == "-" else bytes.fromhex(answer)

    def session_id(self):
        return to_text(driver.bytes("session_id", self.session))


class Theirs:
    def __init__(self):
        self.account = vodozemac.Account()
        self.identity = self.account.curve25519_key.to_bytes()

    def one_time_key(self):
        self.account.generate_one_time_keys(1)
        key = next(iter(self.account.one_time_keys.values())).to_bytes()
        self.account.mark_keys_as_published()
        return key

    def begin(self, identity, one_time):
        key = vodozemac.Curve25519PublicKey.from_bytes
        self.session = self.account.create_outbound_session(key(identity), key(one_time))

    def accept(self, identity, kind, message):
        first = vodozemac.AnyOlmMessage.from_parts(kind, message).to_pre_key()
        self.session, plain = self.account.create_inbound_session(vodozemac.Curve25519PublicKey.from_bytes(identity), first)
        return plain

    def encrypt(self, plain):
        return self.session.encrypt(plain).to_parts()

    def decrypt(self, kind, message):
        try:
            return self.session.decrypt(vodozemac.AnyOlmMessage.from_parts(kind, message))
        except Exception:
            return None

    def session_id(self):
        return self.session.session_id


def ratchet_key_of(kind, message):
    # Version, then three keys and the length of the later message, which begins with its version.
    later = message[1 + 3 * 34:] if kind == 0 else message
    start = later.index(b"\x03\x0a\x20") + 3
    return later[start:start + 32]


def compare_conversations(rounds, length):
    for number in range(rounds):
        alice, bob = [(Ours, Theirs), (Theirs, Ours), (Ours, Ours)][number % 3]
        alice, bob = alice(), bob()
        alice.begin(bob.identity, bob.one_time_key())
        plain = some_bytes()
        kind, message = alice.encrypt(plain)
        check(bob.accept(alice.identity, kind, message), plain, "first message")
        check(alice.session_id(), bob.session_id(), "session id")

        # What is on its way to each side. A message has to be read once, unless five newer ratchet keys were read since.
        ways = {alice: [], bob: []}
        chains = {alice: [], bob: [ratchet_key_of(kind, message)]}
        other = {alice: bob, bob: alice}
        for _ in range(length):
            writer = dice.choice([alice, bob])
            for _ in range(dice.choice([1, 1, 1, 2, 5])):
                plain = some_bytes()
                ways[other[writer]].append((plain, *writer.encrypt(plain)))
            reader = dice.choice([alice, bob])
            way = ways[reader]
            while len(way) > dice.randrange(8):
                plain, kind, message = way.pop(dice.randrange(len(way)))
                chance = dice.random()
                if chance < 0.1:
                    continue
                # vodozemac authenticates what it understood of a message, so it reads some that were changed.
                if chance < 0.3 and isinstance(reader, Ours):
                    check(reader.decrypt(kind, flipped(message)), None, "changed message")
                    check(reader.decrypt(kind, message[:dice.randrange(len(message))]), None, "cut message")
                known, ratchet_key = chains[reader], ratchet_key_of(kind, message)
                if ratchet_key in known[:-5]:
                    check(reader.decrypt(kind, message), None, "message of a dropped chain")
                    continue
                if ratchet_key not in known:
                    known.append(ratchet_key)
                check(reader.decrypt(kind, message), plain, "decrypt")
                if chance < 0.5:
                    check(reader.decrypt(kind, message), None, "repeated message")


def compare_limits():
    """How far a chain is wound, and how much of it is kept."""
    for ours_reads in (True, False):
        for gap, is_read in ((2000, True), (2001, False)):
            alice, bob = (Theirs(), Ours()) if ours_reads else (Ours(), Theirs())
            alice.begin(bob.identity, bob.one_time_key())
            bob.accept(alice.identity, *alice.encrypt(b"0"))
            sent = [alice.encrypt(str(at).encode()) for at in range(1, gap + 2)]
            check(bob.decrypt(*sent[gap]) is not None, is_read, f"gap of {gap}")
            if is_read:
                for back in range(1, 60):
                    wanted = str(gap + 1 - back).encode() if back <= 40 else None
                    check(bob.decrypt(*sent[gap - back]), wanted, f"{back} messages back")


compare_parts()
compare_rooms(6)
compare_far_indices()
compare_conversations(30, 60)
compare_limits()
print(f"{checks} results agree, seed {seed}")
