"""Published results, and damage at every place of a few messages.

Usage: vectors.py PROGRAM
"""

import base64
import string
import sys

from driver import Driver

driver = Driver(sys.argv[1])
checks = 0


def check(got, wanted, what):
    global checks
    checks += 1
    if got != wanted:
        raise SystemExit(f"{what}: got {got}, wanted {wanted}")


def check_refused(names, what, *words, unchanged=()):
    global checks
    checks += 1
    name = driver.refusal(*words, unchanged=unchanged)
    if name not in names:
        raise SystemExit(f"{what}: refused with {name}, wanted one of {names}")


def from_text(text):
    return base64.b64decode(text + "=" * (-len(text) % 4))


# RFC 7748, sections 5.2 and 6.1.
X25519 = [
    ("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4",
     "e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c",
     "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"),
    ("4b66e9d4d1b4673c5ad22691957d6af5c11b6421e0ea01d42ca4169e7918ba0d",
     "e5210f12786811d3f4b7959d0538ae2c31dbe7106fc03c3efc4cd549c715a493",
     "95cbde9476e8907d7aade45cb4b873f88b595a68799fa152e6f8f7647aac7957"),
    ("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a",
     "de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f",
     "4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742"),
]

# RFC 8032, section 7.1, tests 1 to 3: seed, public key, message, signature.
ED25519 = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "-",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
     "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
]

# libolm, https://gitlab.matrix.org/matrix-org/olm, Apache-2.0. `tests/test_megolm.cpp`: the ratchet of these 128 bytes at
# three indices.
RATCHET = b"0123456789ABCDEF" * 8
LATER = [
    (0x1,
     "3031323334353637383941424344454630313233343536373839414243444546303132333435363738394142434445463031"
     "32333435363738394142434445463031323334353637383941424344454630313233343536373839414243444546ba9cd955"
     "741d1c162323ec825e7c5ce889bbb423a18f23828fb2090d6e2af86a"),
    (0x1000000,
     "54022d7dc0298e1637e21c97153092f933c056ff74fe1b922d971f2482c2859c7004c01ee49bd6efe0073525af9b1632c5be"
     "726d12349cc5bd472bdc2df6540f3112591194fda617e568c683101eaecd7eddd6de1fbc0767ae34da1a09a54eabba9cd955"
     "741d1c162323ec825e7c5ce889bbb423a18f23828fb2090d6e2af86a"),
    (0x1041506,
     "54022d7dc0298e1637e21c97153092f933c056ff74fe1b922d971f2482c2859c55588df5b7a48878428927868164589f3663"
     "447b51edc3595b036ca604c46dcd5c54850bfa98a1fd79a9df1cbe8fc5681937d30c85c8c31f7bb828816cf9ff3b956cbf80"
     "7e65126a49558d45c84a2e4cd56f03e24416b98e1cfd97c206aa907a"),
]

# `tests/test_group_session.cpp`: session keys, and the first message of each, which says "Message".
ROOMS = [
    (
        "AgAAAAAwMTIzNDU2Nzg5QUJERUYwMTIzNDU2Nzg5QUJDREVGMDEyMzQ1Njc4OUFCREVGMDEyMzQ1Njc4OUFCQ0RFRjAxMjM0NTY3"
        "ODlBQkRFRjAxMjM0NTY3ODlBQkNERUYwMTIzNDU2Nzg5QUJERUYwMTIzNDU2Nzg5QUJDREVGMDEyMw0bdg1BDq4Px/slBow06q8n"
        "/B9WBfwWYyNOB8DlUmXGGwrFmaSb9bR/eY8xgERrxmP07hFmD9uqA2p8PMHdnV5ysmgufE6oLZ5+8/mWQOW3VVTnDIlnwd8oHUYR"
        "uk8TCQ",
        "AwgAEhAcbh6UpbByoyZxufQ+h2B+8XHMjhR69G8F4+qjMaFlnIXusJZX3r8LnRORG9T3DXFdbVuvIWrLyRfm4i8QRbe8VPwGRFG5"
        "7B1CtmxanuP8bHtnnYqlwPsD",
    ),
    (
        "AgAAAAAwMTIzNDU2Nzg5QUJERUYwMTIzNDU2Nzg5QUJDREVGMDEyMzQ1Njc4OUFCREVGMDEyMzQ1Njc4OUFCQ0RFRjAxMjM0NTY3"
        "ODlBQkRFRjAxMjM0NTY3ODlBQkNERUYwMTIzNDU2Nzg5QUJERUYwMTIzNDU2Nzg5QUJDREVGMDEyMztqJ7zOtqQtYqOo0CpvDXNl"
        "MhV3HeJDpjrASKGLWdop4lx1cSN3Xv1TgfLPW8rhGiW+hHiMxd36nRuxscNv9k4oJA/KP+o0mi1wv44StrEJ1wwx9WZHBUIWkQba"
        "BSuBDw",
        "AwgAEhAcbh6UpbByoyZxufQ+h2B+8XHMjhR69G8nP4pNZGl/3QMgrzCZPmP+F2aPLyKPzxRPBMUkeXRJ6Iqm5NeOdx2eERgTW7P2"
        "0CM+lL3Xpk+ZUOOPvsSQNaAL",
    ),
]

# The tests of matrix-rust-sdk, https://github.com/matrix-org/matrix-rust-sdk, commit cfcc7542404abd13df2f0eb578aa659cae521871,
# `crates/matrix-sdk-crypto/src/secret_storage.rs`, Apache-2.0: a recovery key and what the storage says about it, and the
# bytes of another one.
RECOVERY_KEY = "EsTj 3yST y93F SLpB jJsz eAXc 2XzA ygD3 w69H fGaN TKBj jXEd"
KEY_CHECK = ("xv5b6/p3ExEw++wTyfSHEg==", "ujBBbXahnTAMkmPUX2/0+VTfUh63pGyVRuBcDMgmJC8=")
SPACED_KEY = "EsT           pRvZTnjck8    YrhRAtw XLS84Nr2r9S9LGAWDaExVAPBvLRK   "
SPACED_KEY_BYTES = bytes([
    159, 189, 70, 187, 52, 81, 113, 198, 246, 2, 44, 154, 37, 213, 104, 27, 165, 78, 236, 106, 108, 73, 83, 243, 173, 192, 185,
    110, 157, 145, 173, 163,
])
NO_KEYS = [
    "EsTpRvZTnjck8YrhRAtwXLS84Nr2r9S9LGAWDaExVAPBvLRk",  # the parity is wrong
    "AATpRvZTnjck8YrhRAtwXLS84Nr2r9S9LGAWDaExVAPBvLRk",  # the two bytes in front are
    "AATpRvZTnjck8YrhRAtwXLS84Nr2r9S9",  # too short
    "AATpRvZTnjck8YrhRAtwXLS84Nr0OIl",  # these symbols are left out of Base58
]

# Sealed under that recovery key by mautrix 0.21.2, https://github.com/mautrix/python: name, secret, vector, text and code.
SEALED = [
    ("m.cross_signing.self_signing", b"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8", "Ysq7rvJB0XRZySZnYOsZeA",
     "RF0KCTfKXCBOj1ihW8MoxgqGS570Jbe/9/yQPLGCVOO26YO73V1J2cnlQw", "m4ISpqTX7Ki2RJTCcsANC9DGMhYOw1iZwtN49Kx6DVc"),
    ("m.megolm_backup.v1", b"ZGVmZ2hpamtsbW5vcHFyc3R1dnd4eXp7fH1+f4CBgoM", "/LGcGUjQb/Q21xAdGywBbQ",
     "gGOGN+nY26wqwdgmW4E3ql2qD5QhZ4XxheGsrauWrK9uZBjyCxvemzoH4A", "F5Qwexhdb3uFl25bsy0T5Z8MktmhS8a2E0jwYIe1eQ4"),
    ("org.example.empty", b"", "LGkN/6I7gGo1k49W7P3fQA", "", "ofsNFhSfRh3/IHIiM3mBru74e+F8W4m8r1SK/+Y6/6Q"),
]

for secret, public, shared in X25519:
    check(driver.call("x25519", secret, public), shared, "x25519")
for seed, public, message, signature in ED25519:
    check(driver.call("public_key", seed), public, "public key")
    check(driver.call("sign", seed, message), signature, "signature")
    check(driver.call("verify", public, message, signature), "true", "verify")

exported = driver.call("import", bytes([1]) + bytes(4) + RATCHET + bytes(32))
for index, ratchet in LATER:
    check(driver.bytes("export", exported, index)[5:133].hex(), ratchet, f"ratchet at {index}")
for key, message in ROOMS:
    reader = driver.call("new_reader", from_text(key))
    check(driver.call("read", reader, from_text(message)), f"0 {b'Message'.hex()}", "message of a room")

# The key of a secret storage, and secrets under it.
storage_key = driver.call("read_key", RECOVERY_KEY.encode(), *(it.encode() for it in KEY_CHECK))
check(storage_key, RECOVERY_KEY, "recovery key")
check(driver.call("read_key", RECOVERY_KEY.encode(), *(it.rstrip("=").encode() for it in KEY_CHECK)), RECOVERY_KEY, "unpadded")
check(driver.call("read_key", SPACED_KEY.encode()), driver.call("key_text", SPACED_KEY_BYTES), "key with other spaces")
for text in NO_KEYS:
    check_refused(["Text"], "no recovery key", "read_key", text.encode())
check_refused(["OtherKey"], "another key", "read_key", SPACED_KEY.encode(), *(it.encode() for it in KEY_CHECK))
for changed in [(KEY_CHECK[0][:18], KEY_CHECK[1]), (KEY_CHECK[0], KEY_CHECK[1][:13]), ("", ""), ("?" * 22, KEY_CHECK[1])]:
    check_refused(["Check"], "no check", "read_key", RECOVERY_KEY.encode(), *(it.encode() for it in changed))

storage_key = bytes.fromhex("8da2453dc22b51355ad77ab75b3e9863af7f4a7bc4af0ce8865b57e2d02196d1")
check(driver.call("key_text", storage_key), RECOVERY_KEY, "text of the key")
for name, secret, *sealed in SEALED:
    check(driver.call("seal_with_iv", storage_key, name.encode(), secret, from_text(sealed[0])), " ".join(sealed), "sealed")
    check(driver.bytes("open", storage_key, name.encode(), *(it.encode() for it in sealed)), secret, "opened")
    padded = [it + "=" * (-len(it) % 4) for it in sealed]
    check(driver.bytes("open", storage_key, name.encode(), *(it.encode() for it in padded)), secret, "opened with padding")
    check_refused(["Code"], "another name", "open", storage_key, b"m.cross_signing.master", *(it.encode() for it in sealed))
    check_refused(["Code"], "another key", "open", SPACED_KEY_BYTES, name.encode(), *(it.encode() for it in sealed))
check(driver.call("stored_key", SEALED[0][1]), driver.call("public_key", bytes(range(32))), "stored signing key")
check(driver.call("stored_sign", SEALED[0][1], b"{}"), driver.call("sign", bytes(range(32)), b"{}"), "stored key signs")
for text in [b"", SEALED[0][1][:-1], SEALED[0][1] + b"A", SEALED[0][1] + b"\n", bytes([0xff]) * 43]:
    check_refused(["None"], "no signing key", "stored_key", text)


# ---- Every cut and every flipped bit

def damaged(data):
    for length in range(len(data)):
        yield data[:length]
    yield data + b"\0"
    for place in range(8 * len(data)):
        changed = bytearray(data)
        changed[place // 8] ^= 1 << place % 8
        yield bytes(changed)


sender = driver.call("new_sender")
key = driver.bytes("session_key", sender)
reader = driver.call("new_reader", key)
message = driver.bytes("write", sender, b"a message of a room")
for changed in damaged(message):
    check_refused(["Malformed", "Signature"], "damaged message of a room", "read", reader, changed)
for changed in damaged(key):
    check_refused(["SessionKeyError"], "damaged session key", "new_reader", changed)

alice, bob = driver.call("new_account"), driver.call("new_account")
identities = [driver.bytes("identity_key", it) for it in (alice, bob)]
driver.call("new_one_time", bob)
outbound = driver.call("begin", alice, identities[1], driver.bytes("one_time_keys", bob))
_, first = driver.call("encrypt", outbound, b"hello").split(" ")
for changed in damaged(bytes.fromhex(first)):
    check_refused(["Message(Malformed)", "OtherIdentity", "UnknownKey", "Message(Code)", "Message(Gap)"],
                  "damaged first message", "accept", bob, identities[0], changed, unchanged=[("account", bob)])
inbound, plain = driver.call("accept", bob, identities[0], first).split(" ")
check(plain, b"hello".hex(), "first message")
_, answer = driver.call("encrypt", inbound, b"hello yourself").split(" ")
for changed in damaged(bytes.fromhex(answer)):
    check_refused(["Malformed", "Code", "Gap"], "damaged answer", "decrypt", outbound, 1, changed,
                  unchanged=[("session", outbound)])
check(driver.call("decrypt", outbound, 1, answer), b"hello yourself".hex(), "answer")

name, secret, iv, text, code = SEALED[0]
for changed in damaged(from_text(text)):
    check_refused(["Code"], "damaged secret", "open", storage_key, name.encode(), iv.encode(), base64.b64encode(changed), code.encode())
for changed in damaged(from_text(code)):
    check_refused(["Code", "Malformed"], "damaged code", "open", storage_key, name.encode(), iv.encode(), text.encode(),
                  base64.b64encode(changed))
# The code covers no vector, so another one opens to another text.
for place in range(128):
    changed = (int.from_bytes(from_text(iv), "big") ^ 1 << place).to_bytes(16, "big")
    checks += 1
    if driver.bytes("open", storage_key, name.encode(), base64.b64encode(changed), text.encode(), code.encode()) == secret:
        raise SystemExit("the initialization vector does nothing")

# One wrong symbol, or two in the wrong order. The check of the storage notices each.
symbols = RECOVERY_KEY.replace(" ", "")
mistyped = {symbols[:at] + other + symbols[at + 1:] for at in range(48) for other in string.ascii_letters + string.digits}
mistyped |= {symbols[:at] + symbols[at + 1] + symbols[at] + symbols[at + 2:] for at in range(47)}
for text in mistyped - {symbols}:
    check_refused(["Text", "OtherKey"], "mistyped key", "read_key", text.encode(), *(it.encode() for it in KEY_CHECK))

# ---- What damage alone does not reach

# The sender itself can sign a wrong authentication code. The seed is at the end of the saved session.
seed = driver.bytes("save_sender", sender)[-32:]
signed = bytearray(message[:-64])
check(driver.call("read", reader, bytes(signed) + driver.bytes("sign", seed, bytes(signed))).split(" ")[0], "0", "signed again")
signed[-1] ^= 1
check_refused(["Code"], "signed wrong code", "read", reader, bytes(signed) + driver.bytes("sign", seed, bytes(signed)))

# What the sender saves for itself is no key for a reader, and the other way round.
check_refused(["SessionKeyError"], "saved sender as an export", "import", driver.bytes("save_sender", sender))
check_refused(["None"], "export as a saved sender", "restore_sender", driver.bytes("export", reader, 0))

# A session keeps five chains. A late message of the sixth-last is lost, and one of the fifth-last is read.
_, late = driver.call("encrypt", inbound, b"late").split(" ")
for newer in range(1, 6):
    kind, question = driver.call("encrypt", outbound, b"?").split(" ")
    check(driver.call("decrypt", inbound, kind, question), b"?".hex(), "question")
    _, reply = driver.call("encrypt", inbound, b"!").split(" ")
    check(driver.call("decrypt", outbound, 1, reply), b"!".hex(), "reply")
    copy = driver.call("restore_session", driver.bytes("save_session", outbound))
    if newer < 5:
        check(driver.bytes("decrypt", copy, 1, late), b"late", f"message {newer} chains back")
    else:
        check_refused(["UnknownChain"], "message of a dropped chain", "decrypt", copy, 1, late, unchanged=[("session", copy)])

for save, restore, it in (("save_session", "restore_session", outbound), ("save_account", "restore_account", bob),
                          ("save_sender", "restore_sender", sender)):
    saved = driver.bytes(save, it)
    check(driver.bytes(save, driver.call(restore, saved)), saved, "saved again")
    for length in range(len(saved)):
        check_refused(["None"], "cut save", restore, saved[:length])
    check_refused(["None"], "save with one byte more", restore, saved + b"\0")

print(f"{checks} results are right")
