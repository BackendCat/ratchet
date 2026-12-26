# X25519 agreement

Give each side the other's public key. They compute the same bytes.
This says nothing about who else can find those bytes. Both results
can be all zero. Keep the check for that case.

Depend on `@ratchet//curve/laws` for the proof. It has no runtime code.

    from Rattle.laws.specs.Lemmas.Agreement use x25519_agreement, x25519_agreement_any

For any lists of natural numbers a, b and start, the two conclusions are

    x25519 a (x25519 b basepoint) = x25519 b (x25519 a basepoint)
    x25519 a (x25519 b start)     = x25519 b (x25519 a start)

The public key uses basepoint, the encoding of 9. The second law
allows any common input, including a point on the twist.
Both use [the RFC function](../third_party/rattle-x25519/rfc7748/specs/Rfc7748.antt)
in the contracts. Outside the 32-byte domain the lists have the meaning
that function gives them. The wire format and key sizes stay the same.

## Reading the proof

* Prime255 checks the prime and the field facts. Ring checks polynomial
  identities. Edwards, Identities, Assoc and Group prove the addition
  law and its consequences for repeated addition.
* Lift represents each reduced input on one of two Edwards curves.
  The second has coefficient 1/d and uses (1+y)/(y-1) for the projection.
* Multiples follows the RFC loop bit by bit. Walk relates each pair
  to adjacent multiples. Zero and Kernel cover the exceptional cases,
  including a vanishing denominator.
* [Agreement](lemmas/Agreement.antt) turns two calls into multiplication
  of the two scanned integers in either order. Coordinate justifies
  decoding the output of the inner call.

## Repeating the certificates

From this folder, with Python 3.8 or later, run

    python3 -I tools/twist.py
    git diff --exit-code -- lemmas/Identities.antt lemmas/Twist

This recomputes the cofactor lists for both curves and writes the files
marked as generated. To print the lists separately, run

    python3 -I tools/identities.py --print
    python3 -I tools/identities.py --twist --print

The build needs no Python generator. AnTT checks the committed terms,
including the Pocklington certificates in Prime255. From the repository
root, run `bazel build //curve/laws`. See [sources and licences](../third_party/README.md).
