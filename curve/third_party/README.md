# What is copied, and from where

## rattle-x25519

- Source: https://github.com/mikekelly/rattle-x25519, commit ea26aec2742b2e7912277d69ffac4de0197cc6a7.
- MIT, with parts under Apache-2.0: it ports HACL* as libcrux ships it, and its specification transliterates HACL*'s.
  `LICENSE`, `NOTICE`, `hacl-star/LICENSE` and `libcrux/LICENSE` are its own.
- What it is for: X25519, and the statement of RFC 7748 that its contracts cite. A reader has to trust
  `rfc7748/specs/Rfc7748.antt` like our own specifications.
- Read whole before it was copied: no axiom, no hole, no unsafe code and no unproved target.
- Changed in two places: the path of `rfc7748` in `x25519/BUILD.bazel`, and `x25519/specs/Allows.antt`, which is ours, with
  its line in `x25519/specs/Lib.antt`. It promises that the calls have no effects, which total callers need.
- Its comments name files that are not copied, such as `docs/PORTING.md`, which stands here as `PORTING.md`.
  The paths `third_party/hacl-star` and `third_party/libcrux` in its NOTICE are `hacl-star` and `libcrux` beside that file.

Code that is ported or changed and not copied names its source at the top of its own file.

## Agreement in curve/laws

* [Mike Kelly's rattle-ed448](https://github.com/mikekelly/rattle-ed448/tree/b54961643988ccb9aed80e916afd2c6ebfd58cb1)
  supplied ed448spec/specs/Ed448.antt, ed448spec/lemmas/{Primes,Pocklington,Ring,Edwards,Assoc,Prime448,Group}.antt
  and tools/edwards_identities.py. We adapted the field, Edwards parameters, certificates, RFC imports
  and module boundaries. This includes the second instance in lemmas/Twist. [MIT](LICENSE-Mike-Kelly-MIT).
* Coordinate, Multiples and Zero were first written for [vintage](https://github.com/BackendCat/vintage), which never
  released them and uses them from here now. We share the byte conversion with Ed25519 and keep only the loop and
  conversion results we use. [MIT](LICENSE-Vintage-MIT).
