# Porting notes: HACL*'s Curve25519_51, as libcrux ships it, to Rattle

The port follows libcrux's `curve25519_51.rs` and `bignum25519_51.rs` (commit `ba253df469d8`,
in [third_party/libcrux/](https://github.com/mikekelly/rattle-x25519/tree/ea26aec2742b2e7912277d69ffac4de0197cc6a7/third_party/libcrux/)), which KaRaMeL generated from HACL*'s
verified F*. It keeps their functions, names, field operations and the order in which the
field operations run, so that the two can be read side by side. Here is what changed, and why.

## Changed for Rattle

| libcrux | Rattle port | Why |
|---|---|---|
| Field elements as `&[u64]` / `&mut [u64]` slices of 5 limbs, and pairs of them as slices of 10 (`fmul2`, `fsqr2`, `cswap2`) | `felem = [u64; 5]`, and `felem2 = (felem, felem)` for the pairs; `f1[5]` to `f1[9]` become `f1.1[0]` to `f1.1[4]` | Fixed lengths need no length preconditions, and two halves that are fields of a tuple can be borrowed apart without `split_at_mut`. The limbs, and what is computed from them, are the same. |
| The ladder's state in one `[u64; 41]` (nq, nq_p1, the temporaries a, b, d, c, and swap), cut up by chains of `split_at_mut`; `finv`'s `[u64; 20]` the same way | Separate arrays: `nq`, `nq_p1` and `swap` in `montgomery_ladder`; `ab` and `dc` as locals of `point_add_and_double` and `point_double`; `a`, `b`, `c` and `t0` in `finv` | Each `split_at_mut` would need a proof of how the parts make up the whole. The calls, their arguments and their order are the same. In the source, the temporaries (twenty limbs) are now initialized to zero at the start of each `point_add_and_double` and `point_double`, which changes no value; what the compiler makes of that was not checked. |
| The scratch buffers of `uint128` passed to `fmul`, `fmul2`, `fsqr`, `fsqr2`, `fsquare_times`, `finv`, `point_add_and_double` and `point_double`, which the field functions ignore (`lowstar::ignore::ignore`) | Dropped, and so are the callers' `tmp2` and `tmp_w` buffers | They were never read. |
| Limb arithmetic with `wrapping_add`, `wrapping_sub` and `wrapping_mul`, as KaRaMeL emits HACL*'s `+!`, `-!` and `*!` | The checked operators `+`, `-` and `*` | HACL*'s F* proves that these never overflow, given its limb bounds. With checked operators Rattle proves it again: each is a goal, and the bounds are `requires` of each field function, proved at every call. In the source, the arithmetic is the same; Rattle adds no check at run time, since the proofs rule overflow out. The machine code was not compared with libcrux's. |
| `wrapping_shr(51)`, `wrapping_shl(13)` and the like, by constants below 64 | `>> 51`, `<< 13` | For amounts below 64 the two are the same. `<<` drops the bits that leave the word, as `wrapping_shl` does; `store_felem` relies on that. |
| Wrapping arithmetic that is meant to wrap: `eq_mask`, `gte_mask`, and `0u64.wrapping_sub(bit)` in `cswap2` | Kept | These compute all-ones masks. |
| `fstar::uint128::add`, which is `x.wrapping_add(y)` | `add(x, y) requires { x + y < 2 ^ 128 }` | A checked addition, for the reason above. |
| `fstar::uint128::shift_right(x, y)`, which is `x.wrapping_shr(y)` and so shifts by y mod 128 | `x >> y`, with `requires { y < 128 }` and `ensures { result ≡ x / 2 ^ y }` | A checked shift: the helper's domain is now shifts below 128, where the two agree. Every caller shifts by 51, and the precondition is proved at each call. |
| `fstar::uint128::uint128_to_uint64(x)`, which is `x as u64` | `(x & 0xffff_ffff_ffff_ffff) as u64`, with the contract `result ≡ x % 2 ^ 64` | In Rattle `as` must not lose bits. The mask makes the truncation explicit, and gives the same value. The machine code was not compared. In the field code it truncates a wide sum before masking it to 51 bits, as in libcrux, and it takes the carries, which fit in 64 bits (proved). |
| `fstar::uint128::add_mod`, `shift_left` and the other `lowstar::endianness` functions | Not ported | The X25519 code does not call them. |
| `fstar::uint8::eq_mask`, which `ecdh` calls | Ported from libcrux's `fstar/uint8.rs` at the same commit ([third_party/libcrux/fstar-uint8.rs](https://github.com/mikekelly/rattle-x25519/blob/ea26aec2742b2e7912277d69ffac4de0197cc6a7/third_party/libcrux/fstar-uint8.rs)) | It was missing from the files first fetched. |
| Identifiers such as `l·`, `l·0`, `tmp0·` and `f0·` | `l_`, `l_0`, `tmp0_`, `f0_` | `·` is not part of a Rattle identifier. |
| Parameters `r#priv` and `r#pub` | `scalar` and `point` in `scalarmult`, `secret` and `public` in `secret_to_public` and `ecdh` | Rattle has no raw identifiers. These are the API's names. |
| `lowstar::endianness::load64_le(bytes)`: `u64::from_le_bytes(bytes[0..8].try_into().unwrap())` | `u64::from_le_bytes([bytes[0], …, bytes[7]])`, with `requires { 8 ≤ length bytes.now }` | `try_into().unwrap()` would need a proof that it never fails; the array literal is the same bytes. |
| `store64_le(bytes, x)`: `bytes[0..8].copy_from_slice(&x.to_le_bytes())` | Eight stores of `x.to_le_bytes()`'s bytes | The same writes, without a copy between slices. |
| `krml::unroll_for!` in `cswap2` (10 limbs), `scalarmult` (4 loads), `encode_point` (4 stores) | Written out | The macro expands to exactly these statements. |
| `krml::unroll_for!(32, …)` in `ecdh`'s all-zero test | `for i in 0u32..32u32 { … }` | A loop with a public, fixed count, so no branch depends on a secret. Its invariant states what the masks have found. |
| `krml::unroll_for!(32, …)` copying `g25519` byte by byte in `secret_to_public` | `let basepoint: [u8; 32] = g25519;` | The same 32 bytes, as one copy. |
| `copy_from_slice` of whole field elements or pairs: `nq_p1` from `init` at the start of `montgomery_ladder`, `out` from `nq` at its end, and the `f1_copy` and `i_copy` buffers that avoid aliasing an output with an input | Assignments of arrays and tuples: `let mut nq_p1: felem2 = *init;`, `*out = nq;`, `let f1_copy: felem = tmp;` | The same copies. The copies that avoid aliasing are kept, since Rattle's borrows forbid the same aliasing as Rust's. |
| `point_add_and_double` and `point_double` copy bb into a's slot limb by limb (`b1.0[i] = c0.1[i]` for i below 5) | `ab.0 = dc.1;` | The same five limbs, as one copy, which the proofs see as one value. |
| `253u32.wrapping_sub(i).wrapping_div(8u32) as usize` and `.wrapping_rem(8u32)` in `montgomery_ladder` | `(253u32 - i) / 8u32` and `(253u32 - i) % 8u32` | i is below 251, so nothing wraps (proved). These are public values; the key's byte is the only secret, and it is only shifted and masked. |
| `n.wrapping_sub(1u32)` in `fsquare_times` | `n - 1u32`, with `requires { 0 < n }` | Every call passes n ≥ 1 (proved). |
| `fsub`'s `f10.wrapping_add(c).wrapping_sub(f20)` | `f10 + c - f20` | Proved not to go below 0, since `f20` fits the bound. |
| `store_felem`'s `f01.wrapping_sub(mask & c)` | `f01 - (mask & c)` | Proved not to go below 0: the mask is all ones only when `f01` is at least `c`. |
| The field functions, `fsquare_times`, `finv`, the API and the helpers are `pub` in their files | The four modules are private to `x25519`, whose root exports only `scalarmult`, `secret_to_public` and `ecdh` | Those three, which have no precondition, are the supported interface. The field and ladder functions have preconditions on their limbs, and are not for callers outside the crate. |
| No contracts | `requires` and `ensures` on every function: HACL*'s limb bounds (`felem_fits5`) and what each result is, by the twin | The proofs need them; the README says what they claim. |
| | `prove!` statements in the field functions and in `finv` | Claims for the proofs: bounds of products, the carry chains, the exponent after each step of `finv`'s chain. They are not code; nothing runs. |

Unchanged: every arithmetic expression of the field code and its order, the carry chains and
their constants, the masks and the branch-free selects (`cswap2`'s
`core::hint::black_box`, and `#[inline(never)]` on the masks, which libcrux added; their
comments about LLVM are libcrux's, about its Rust build, and are marked as quotations), the
sequence of calls in the ladder step, the ladder, the inversion chain, and the encoding and
decoding of points.

## HACL*'s limb bounds

The contracts use HACL*'s bounds, as `felem_fits5 f (m0, m1, m2, m3, m4)`: limb i is at most
m_i · (2^51 − 1).

| Function | Inputs fit | Output fits |
|---|---|---|
| `fadd` | (1, 2, 1, 1, 1) | (2, 4, 2, 2, 2) |
| `fsub` | (1, 2, 1, 1, 1) | (9, 10, 9, 9, 9) |
| `fmul`, `fmul2`, `fsqr`, `fsqr2` | (9, 10, 9, 9, 9) | (1, 2, 1, 1, 1) |
| `fmul1` | (9, 10, 9, 9, 9), and the small factor fits one limb (`felem_fits1 f2 1`) | (1, 2, 1, 1, 1) |
| `store_felem` | (1, 2, 1, 1, 1) | four words, the canonical value |

These are HACL*'s, from `Hacl.Impl.Curve25519.Fields.Core.fsti` at commit `f557259007db`
(`fadd_fsub_pre`, `fadd_post`, `fsub_post`, `fmul_pre`, `fmul2_pre`, `fmul1_pre`, `fsqr_pre`,
`fsqr2_pre`). HACL*'s multiplications ensure `mul_inv_t`, which is (1, 2, 1, 1, 1) and a little
more about limb 1, and its `store_felem` requires it. The port's multiplications ensure
(1, 2, 1, 1, 1) alone, and its `store_felem` requires only that: its proof shows that one carry
pass then leaves every limb below 2^51. So the port's `store_felem` has a weaker precondition
than HACL*'s, and its multiplications a weaker postcondition, and each caller still proves the
precondition of what it calls.

## Rust habits that cost time

- **The generated slices.** KaRaMeL's chains of `split_at_mut(0)` and `split_at(5)` mirror
  C pointers into one buffer. Separate arrays made the proofs short.
- **`as` from `u128`.** Rattle's `as` must not lose bits, so the truncating cast became a mask
  and a cast.
