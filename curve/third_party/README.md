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

Code that is ported or changed and not copied names its source at the top of its own file.
