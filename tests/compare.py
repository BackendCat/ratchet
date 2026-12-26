"""Compares the unproved build of the calls with other implementations: pyca/cryptography for the ciphers, and vodozemac for
the two protocols, in both directions, in long random conversations where messages are late, lost, repeated and changed.
`requirements.txt` says which versions. The seed decides the course of the conversations. The keys are new in each run.

Usage: compare.py PROGRAM [SEED]
"""

import base64
import hashlib
import hmac
import random
import sys

import vodozemac
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from driver import Driver, Refused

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


def check_refused(names, what, *words, unchanged=()):
    global checks
    checks += 1
    name = driver.refusal(*words, unchanged=unchanged)
    if name not in names:
        raise SystemExit(f"seed {seed}: {what}: refused with {name}, wanted one of {names}")


def check_peer_refuses(error, what, call):
    global checks
    checks += 1
    try:
        call()
    except error:
        return
    raise SystemExit(f"seed {seed}: {what}: vodozemac does not refuse it")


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
            check_refused(["None"], "base64 with too much padding", "from_base64", padded + b"=")
            if padded.endswith(b"=="):
                check_refused(["None"], "base64 with too little padding", "from_base64", padded[:-1])
            check_refused(["None"], "base64 with a line break", "from_base64", text.encode() + b"\n")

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


# ---- Secret storage

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


# All that Unicode gives the property White_Space.
WHITE_SPACE = [chr(it) for it in (*range(0x09, 0x0e), 0x20, 0x85, 0xa0, 0x1680, *range(0x2000, 0x200b), 0x2028, 0x2029, 0x202f, 0x205f, 0x3000)]


def key_text(key):
    framed = b"\x8b\x01" + key
    parity = 0
    for byte in framed:
        parity ^= byte
    number, symbols = int.from_bytes(framed + bytes([parity]), "big"), ""
    while number:
        number, digit = divmod(number, 58)
        symbols = ALPHABET[digit] + symbols
    return " ".join(symbols[start:start + 4] for start in range(0, len(symbols), 4))


def sealed(key, name, secret, iv):
    keys = HKDF(hashes.SHA256(), 64, bytes(32), name).derive(key)
    text = Cipher(algorithms.AES(keys[:32]), modes.CTR(iv)).encryptor().update(secret)
    return iv, text, hmac.digest(keys[32:], text, "sha256")


def compare_storage():
    for length in range(150):
        key, name, secret = dice.randbytes(32), f"m.secret.{length}".encode(), dice.randbytes(length)
        text = key_text(key)
        check(driver.call("key_text", key), text, "text of a key")
        spaced = "".join(symbol + dice.choice(["", *WHITE_SPACE]) for symbol in text)
        iv, mac = driver.call("check_key", key).split(" ")
        check(to_text(sealed(key, b"", bytes(32), from_text(iv))[2]), mac, "check of a key")
        check(driver.call("read_key", spaced.encode(), iv.encode(), mac.encode()), text, "key from its text")
        check_refused(["Text"], "a sign that is no white space", "read_key",
                      text.replace(" ", dice.choice(["-", "\u200b", "\u180e", "\ufeff", "\x1f", "\0"]), 1).encode())
        check_refused(["OtherKey"], "another key", "read_key", key_text(flipped(key)).encode(), iv.encode(), mac.encode())

        # A counter that wraps, too.
        iv = dice.choice([dice.randbytes(16), b"\xff" * 16])
        theirs = [to_text(it) for it in sealed(key, name, secret, iv)]
        check(driver.call("seal_with_iv", key, name, secret, iv), " ".join(theirs), "sealed secret")
        check(driver.bytes("open", key, name, *(it.encode() for it in theirs)), secret, "opened secret")
        ours = driver.call("seal", key, name, secret).split(" ")
        iv = from_text(ours[0])
        check(iv[8] < 128, True, "bit 63 of the vector")
        check([to_text(it) for it in sealed(key, name, secret, iv)], ours, "sealed secret with a drawn vector")


# ---- Megolm

def read(reader, message):
    index, plain = driver.call("read", reader, message).split(" ")
    return int(index), b"" if plain == "-" else bytes.fromhex(plain)


def their_read(reader, message):
    it = reader.decrypt(vodozemac.MegolmMessage.from_bytes(message))
    return it.message_index, it.plaintext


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
        check_refused(["SessionKeyError"], "changed session key", "new_reader", flipped(key))
        check_refused(["SessionKeyError"], "cut session key", "new_reader", key[:dice.randrange(229)])
        theirs = vodozemac.InboundGroupSession(sender.session_key)
        sent = [(plain, sender.encrypt(plain).to_bytes()) for plain in (some_bytes() for _ in range(40))]
        compare_readers(ours, theirs, sent, start)


def compare_readers(ours, theirs, sent, start):
    order = [(start + at, *it) for at, it in enumerate(sent)]
    dice.shuffle(order)
    for index, plain, message in order + order[:5]:
        check(read(ours, message), (index, plain), "read")
        check(their_read(theirs, message), (index, plain), "read by vodozemac")
        for damaged in (flipped(message), message[:dice.randrange(len(message))]):
            check_refused(["Malformed", "Signature"], "damaged message", "read", ours, damaged)

    at = start + dice.randrange(len(sent))
    exported = driver.bytes("export", ours, at)
    check(to_text(exported), theirs.export_at(at).to_base64(), "export")
    if start > 0:
        check_refused(["None"], "export of what is not known", "export", ours, start - 1)
    late = driver.call("import", exported)
    check(int(driver.call("first_known", late)), at, "first index after import")

    # One bit in the ratchet, which `import` can't notice. Some of these are gone later, when that part is made anew.
    changed = bytearray(exported)
    changed[dice.randrange(5, 133)] ^= 1 << dice.randrange(8)
    far = at + dice.randrange(600)
    later, false = driver.call("import", driver.bytes("export", late, far)), driver.call("import", bytes(changed))
    their_false = vodozemac.InboundGroupSession.import_session(vodozemac.ExportedSessionKey(to_text(changed)))
    for one in (ours, late, later):
        for other in (ours, late, later):
            check(driver.call("continues", one, other), "true", "sessions of one room")
        index = far if one == later else at
        same = theirs.export_at(index).to_base64() == their_false.export_at(index).to_base64()
        for pair in ((one, false), (false, one)):
            check(driver.call("continues", *pair), str(same).lower(), "true session and false one")
    renamed = driver.call("import", exported[:133] + flipped(exported[133:]))
    check(driver.call("continues", late, renamed), "false", "session with another name")
    driver.call("advance", ours, at)
    for index, plain, message in order:
        for reader in (late, ours):
            if index >= at:
                check(read(reader, message), (index, plain), "read after import or advance")
            else:
                check_refused(["TooEarly"], "read of what was forgotten", "read", reader, message)


def compare_imported():
    """An imported session takes the place of another one only if it continues that one and starts earlier."""
    sender = driver.call("new_sender")
    early = driver.call("new_reader", driver.bytes("session_key", sender))
    messages = [driver.bytes("write", sender, str(index).encode()) for index in range(5)]
    late = driver.call("new_reader", driver.bytes("session_key", sender))
    messages += [driver.bytes("write", sender, str(index).encode()) for index in range(5, 8)]

    def is_better(imported, ours):
        return (driver.call("continues", imported, ours) == "true"
                and int(driver.call("first_known", imported)) < int(driver.call("first_known", ours)))

    def readable(reader):
        def reads(index):
            try:
                return read(reader, messages[index]) == (index, str(index).encode())
            except Refused as error:
                check(str(error), "TooEarly", "why a message is not read")
                return False
        return [index for index in range(8) if reads(index)]

    for ours, start, better, kept in ((early, 5, False, 8), (late, 5, False, 3), (late, 0, True, 8)):
        imported = driver.call("import", driver.bytes("export", late if start == 5 else early, start))
        check(driver.call("continues", imported, ours), "true", "sessions of one room")
        check(is_better(imported, ours), better, "whether the imported session is better")
        check(len(readable(imported if better else ours)), kept, "messages that can be read after the choice")
        check(len(readable(imported)), 8 - start, "messages that the imported session reads")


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
        here = [("account", self.account)]
        check_refused(["OtherIdentity"], "other identity", "accept", self.account, flipped(identity), message, unchanged=here)
        check_refused(["Message(Malformed)", "OtherIdentity", "UnknownKey", "Message(Code)", "Message(Gap)"],
                      "changed first message", "accept", self.account, identity, flipped(message), unchanged=here)
        self.session, plain = driver.call("accept", self.account, identity, message).split(" ")
        check(driver.call("is_begun_by", self.session, message), "true", "whose the first message is")
        check_refused(["UnknownKey"], "used one-time key", "accept", self.account, identity, message, unchanged=here)
        return b"" if plain == "-" else bytes.fromhex(plain)

    def encrypt(self, plain):
        self.session = again("session", self.session)
        kind, message = driver.call("encrypt", self.session, plain).split(" ")
        return int(kind), bytes.fromhex(message)

    def decrypt(self, kind, message):
        self.session = again("session", self.session)
        return driver.bytes("decrypt", self.session, kind, message)

    def refuses(self, names, what, kind, message):
        check_refused(names, what, "decrypt", self.session, kind, message, unchanged=[("session", self.session)])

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
        return self.session.decrypt(vodozemac.AnyOlmMessage.from_parts(kind, message))

    def refuses(self, names, what, kind, message):
        check_peer_refuses(vodozemac.OlmDecryptionException, what, lambda: self.decrypt(kind, message))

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
                    # A changed ratchet key or index leads to the other answers.
                    names = ["Malformed", "OtherSession", "UnknownChain", "WeakKey", "Gone", "Gap", "Code"]
                    reader.refuses(names, "changed message", kind, flipped(message))
                    reader.refuses(["Malformed"], "cut message", kind, message[:dice.randrange(len(message))])
                known, ratchet_key = chains[reader], ratchet_key_of(kind, message)
                if ratchet_key in known[:-5]:
                    reader.refuses(["UnknownChain", "Code", "Gap"], "message of a dropped chain", kind, message)
                    continue
                if ratchet_key not in known:
                    known.append(ratchet_key)
                check(reader.decrypt(kind, message), plain, "decrypt")
                if chance < 0.5:
                    reader.refuses(["Gone"], "repeated message", kind, message)


def compare_limits():
    """How far a chain is wound, and how much of it is kept."""
    for ours_reads in (True, False):
        # The first message of all may have 2000 missing in front of it too.
        for read_before in (True, False):
            for gap in (2000, 2001):
                alice, bob = (Theirs(), Ours()) if ours_reads else (Ours(), Theirs())
                alice.begin(bob.identity, bob.one_time_key())
                if read_before:
                    bob.accept(alice.identity, *alice.encrypt(b"-1"))
                sent = [alice.encrypt(str(at).encode()) for at in range(gap + 1)]
                if gap == 2001:
                    if read_before:
                        bob.refuses(["Gap"], "2001 missing", *sent[gap])
                    elif ours_reads:
                        check_refused(["Message(Gap)"], "2001 missing in front of the first", "accept", bob.account,
                                      alice.identity, sent[gap][1], unchanged=[("account", bob.account)])
                    continue
                if read_before:
                    check(bob.decrypt(*sent[gap]), b"2000", "2000 missing")
                else:
                    check(bob.accept(alice.identity, *sent[gap]), b"2000", "2000 missing in front of the first")
                for back in range(1, 60):
                    if back <= 40:
                        check(bob.decrypt(*sent[gap - back]), str(gap - back).encode(), f"{back} messages back")
                    else:
                        bob.refuses(["Gone"], f"{back} messages back", *sent[gap - back])


def compare_chains():
    """Five chains are kept with forty secrets each, and the one that began first goes, even if it was used last."""
    peer, ours = Theirs(), Ours()
    peer.begin(ours.identity, ours.one_time_key())
    ours.accept(peer.identity, *peer.encrypt(b"start"))
    pending = []
    for chain in range(6):
        if chain:
            check(peer.decrypt(*ours.encrypt(b"next")), b"next", "answer")
        texts = [bytes([chain, at]) for at in range(41)]
        sent = [(text, *peer.encrypt(text)) for text in texts]
        check(ours.decrypt(*sent[-1][1:]), texts[-1], "newest of a chain")
        pending.append(sent[:-1])
        if chain == 4:
            text, kind, message = pending[0].pop()
            check(ours.decrypt(kind, message), text, "oldest chain")
    for _, kind, message in pending[0]:
        ours.refuses(["UnknownChain"], "message of the sixth-last chain", kind, message)
    for sent in pending[1:]:
        for text, kind, message in reversed(sent):
            check(ours.decrypt(kind, message), text, "late message of a chain")
            ours.refuses(["Gone"], "repeated late message", kind, message)


# ---- The start of sessions

def compare_crossed():
    """Both begin a session at once. Each reads the other's in a session of its own, and a second first message in the same."""
    peer, ours = Theirs(), Ours()
    theirs_offer, ours_offer = peer.one_time_key(), ours.one_time_key()
    ours.begin(peer.identity, theirs_offer)
    begun = ours.session
    peer.begin(ours.identity, ours_offer)
    outgoing = peer.session
    early, late = peer.encrypt(b"early"), peer.encrypt(b"late")

    check(peer.accept(ours.identity, *ours.encrypt(b"left")), b"left", "crossed first message")
    check(driver.call("is_begun_by", begun, late[1]), "false", "a first message is not of the session that we began")
    again_begun = Theirs()
    again_begun.account, again_begun.identity = peer.account, peer.identity
    again_begun.begin(ours.identity, ours.one_time_key())
    other = again_begun.encrypt(b"other")
    ours.session = begun
    ours.refuses(["OtherSession"], "message of the other session", *late)
    check(ours.accept(peer.identity, *late), b"late", "first message that overtook another")
    check(driver.call("is_begun_by", ours.session, early[1]), "true", "whose the overtaken first message is")
    check(driver.call("is_begun_by", ours.session, other[1]), "false", "a first message of another session with the same device")
    check(ours.decrypt(*early), b"early", "overtaken first message")
    ours.refuses(["Gone"], "repeated first message", *early)

    answer = vodozemac.AnyOlmMessage.from_parts(*ours.encrypt(b"right"))
    check(outgoing.decrypt(answer), b"right", "answer in the session of the other side")
    check(to_text(driver.bytes("session_id", begun)), peer.session_id(), "session id")
    check(driver.bytes("decrypt", begun, *peer.encrypt(b"reply")), b"reply", "answer in our session")


def one_time_of(message):
    """The one-time or fallback key that a first message names."""
    assert message[:3] == b"\x03\x0a\x20"
    return message[3:35]


def compare_fallback():
    """Two devices begin with the same fallback key. It works until it is forgotten."""
    ours = Ours()
    call = lambda name: driver.call(name, ours.account)
    begin = lambda: (peer := Theirs(), peer.begin(ours.identity, key), peer.encrypt(b"hello"))
    check_refused(["None"], "no fallback key yet", "fallback_key", ours.account)
    call("new_fallback")
    key = driver.bytes("fallback_key", ours.account)
    check(driver.bytes("one_time_keys", ours.account), b"", "a fallback key is no one-time key")
    late = [begin() for _ in range(5)]
    driver.call("published", ours.account, key)
    check_refused(["None"], "published fallback key", "fallback_key", ours.account)

    def accept(peer, message):
        ours.account = again("account", ours.account)
        check(one_time_of(message[1]), key, "key that the first message names")
        ours.session, plain = driver.call("accept", ours.account, peer.identity, message[1]).split(" ")
        check(bytes.fromhex(plain), b"hello", "first message to a fallback key")
        check(driver.call("is_begun_by", ours.session, message[1]), "true", "whose the first message is")
        check(peer.decrypt(*ours.encrypt(b"answer")), b"answer", "answer after a fallback key")

    for peer, _, message in late[:2]:
        accept(peer, message)
    # Whoever has thrown the session away reads its first message once more. A session that is kept refuses it.
    _, plain = driver.call("accept", ours.account, late[1][0].identity, late[1][2][1]).split(" ")
    check(bytes.fromhex(plain), b"hello", "first message to a fallback key, a second time")
    ours.refuses(["Gone"], "first message to a session that is there", *late[1][2])
    call("new_fallback")
    check(driver.bytes("fallback_key", ours.account) != key, True, "new fallback key")
    accept(late[2][0], late[2][2])
    call("forget_fallback")
    check(driver.bytes("fallback_key", ours.account) != key, True, "current fallback key after forgetting")
    check_refused(["UnknownKey"], "forgotten fallback key", "accept", ours.account, late[3][0].identity, late[3][2][1],
                  unchanged=[("account", ours.account)])
    key = driver.bytes("fallback_key", ours.account)
    late = [begin() for _ in range(2)]
    call("new_fallback")
    accept(late[0][0], late[0][2])
    call("new_fallback")
    check_refused(["UnknownKey"], "fallback key before the last two", "accept", ours.account, late[1][0].identity, late[1][2][1])

    # And the other way round.
    peer = vodozemac.Account()
    peer.generate_fallback_key()
    key = next(iter(peer.fallback_key.values())).to_bytes()
    for _ in range(2):
        ours = Ours()
        ours.begin(peer.curve25519_key.to_bytes(), key)
        first = vodozemac.AnyOlmMessage.from_parts(*ours.encrypt(b"hello")).to_pre_key()
        session, plain = peer.create_inbound_session(vodozemac.Curve25519PublicKey.from_bytes(ours.identity), first)
        check(plain, b"hello", "first message to the fallback key of vodozemac")
        check(ours.decrypt(*session.encrypt(b"answer").to_parts()), b"answer", "its answer")


def compare_turnover():
    """A first message that comes after many newer one-time keys, and keys that were made while others were uploaded."""
    peer, ours = Theirs(), Ours()
    peer.begin(ours.identity, ours.one_time_key())
    for _ in range(999):
        driver.call("new_one_time", ours.account)
    uploaded = driver.bytes("one_time_keys", ours.account)
    check(len(uploaded), 32 * 999, "keys that are not published")
    first = peer.encrypt(b"hello")[1]
    copy = driver.call("restore_account", driver.bytes("save_account", ours.account))
    check(driver.call("accept", copy, peer.identity, first).split(" ")[1], b"hello".hex(), "the oldest of 1000 keys")
    driver.call("new_one_time", ours.account)
    driver.call("published", ours.account, uploaded)
    left = driver.bytes("one_time_keys", ours.account)
    check((len(left), left in uploaded), (32, False), "the key that was not uploaded")
    saved = driver.bytes("save_account", ours.account)
    check(driver.bytes("save_account", driver.call("restore_account", saved)), saved, "account with 1000 keys")
    check_refused(["UnknownKey"], "key that 1000 newer ones pushed out", "accept", ours.account, peer.identity,
                  first, unchanged=[("account", ours.account)])


# ---- States that no conversation reaches, out of changed saves

LAST = 2**32 - 2


def with_number(saved, place, number):
    return saved[:place] + number.to_bytes(4, "big") + saved[place + 4:]


def compare_last_index():
    alice, bob = Ours(), Ours()
    alice.begin(bob.identity, bob.one_time_key())
    bob.accept(alice.identity, *alice.encrypt(b"first"))
    # Kind, three keys and the root. Then how it writes: with a secret key and a chain, or after a key of the other side.
    writes, reads = 1 + 96 + 32 + 1 + 32 + 32, 1 + 96 + 32 + 33 + 1 + 32 + 32
    saves = [driver.bytes("save_session", it.session) for it in (alice, bob)]
    alice.session = driver.call("restore_session", with_number(saves[0], writes, LAST))
    bob.session = driver.call("restore_session", with_number(saves[1], reads, LAST))
    check(bob.decrypt(*alice.encrypt(b"last")), b"last", "last message of a chain")
    check_refused(["Exhausted"], "message after the last", "encrypt", alice.session, b"no", unchanged=[("session", alice.session)])

    sender = driver.bytes("save_sender", driver.call("new_sender"))
    sender = driver.call("restore_sender", with_number(sender, 1, LAST))
    key = driver.bytes("session_key", sender)
    message = driver.bytes("write", sender, b"last")
    check(read(driver.call("new_reader", key), message), (LAST, b"last"), "last message of a room")
    theirs = vodozemac.InboundGroupSession(vodozemac.SessionKey(to_text(key)))
    check(their_read(theirs, message), (LAST, b"last"), "last message of a room, read by vodozemac")
    check_refused(["None"], "message of a room after the last", "write", sender, b"no", unchanged=[("sender", sender)])


def compare_unsound_saves():
    """Bytes in the right format of what the library cannot have made."""
    alice, bob = Ours(), Ours()
    alice.begin(bob.identity, bob.one_time_key())
    bob.accept(alice.identity, *alice.encrypt(b"0"))
    sent = [alice.encrypt(str(at).encode()) for at in range(1, 4)]
    bob.decrypt(*sent[2])
    saved = driver.bytes("save_session", bob.session)
    # The one chain stands at `start`, and its two secrets of 1 + 36 bytes each before the ends of both lists.
    start, end = 1 + 96 + 32 + 33, len(saved) - 1
    first, second = saved[end - 1 - 74:end - 1 - 37], saved[end - 1 - 37:end - 1]
    for changed, what in (
        (saved[:end] + saved[start:end] + b"\0", "one ratchet key twice"),
        (saved[:end - 1 - 74] + second + first + saved[end - 1:], "secrets out of order"),
        (saved[:end - 1 - 74] + first + first + saved[end - 1:], "one secret twice"),
        (with_number(saved, start + 1 + 64, 2), "secret behind its chain"),
        (saved[:start] + b"".join(b"\1" + bytes([at]) + saved[start + 2:end] for at in range(6)) + b"\0", "six chains"),
    ):
        check_refused(["None"], what, "restore_session", changed)

    driver.call("new_one_time", bob.account)
    driver.call("new_fallback", bob.account)
    saved = driver.bytes("save_account", bob.account)
    # Kind and two secret keys. Then the lists, with 1, a flag, and two keys for each item.
    one_time, fallback = 1 + 64 + 2 + 32, 1 + 64 + 66 + 1 + 2 + 32
    for place, what in ((one_time, "wrong public one-time key"), (fallback, "wrong public fallback key")):
        changed = saved[:place] + flipped(saved[place:place + 32]) + saved[place + 32:]
        check(len(changed), len(saved), what)
        check_refused(["None"], what, "restore_account", changed)


compare_parts()
compare_storage()
compare_rooms(6)
compare_imported()
compare_far_indices()
compare_conversations(30, 60)
compare_limits()
compare_chains()
compare_crossed()
compare_fallback()
compare_turnover()
compare_last_index()
compare_unsound_saves()
print(f"{checks} results agree, seed {seed}")
