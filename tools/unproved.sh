#!/bin/bash
# Compiles a program and the packages that it uses without proofs, optimized, into `.scratch/unproved/`.
# That is for tests only: in a build without proofs, even safe code can corrupt memory. Nobody's keys should meet it.
# Usage: tools/unproved.sh FOLDER
# The compiler's checkout is `.cache/upstream`. Its built library is there too, or in the folder $RATTLE_LIBRARY.
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/.."
upstream=.cache/upstream/rattle
library=(core os access heap global alloc std)
copied=curve/third_party/rattle-x25519
# In the order in which they use each other.
crates=(
  .cache/passhash/hashing/sha256 .cache/passhash/hashing/kdf .cache/passhash/hashing/sha2_512 sealing/third_party/rattle-tls:fips197_aes sealing/aes_cbc
  $copied/rfc7748 $copied/x25519 curve/ed25519 randomness matrix_encoding keys megolm olm
  secret_storage pending device .:ratchet examples/local
)
out=.scratch/unproved
mkdir -p $out

interfaces=()
for crate in "${library[@]}"; do
  interfaces+=("$crate=${RATTLE_LIBRARY:-$upstream/bazel-bin/library}/$crate/$crate.rti")
done

folder=$1
program=$(basename "$folder")
below=core,std
roots=()
for crate in "${crates[@]}"; do
  path=${crate%:*}
  [ -f "$path/src/lib.rt" ] || continue
  name=$(basename "${crate#*:}")
  roots+=("$name=$path/src/lib.rt,$below")
  below+=,$name
done

"${RATTLE_COMPILER:-$upstream/build/rattle}" build --unproved -O3 --whole-program --crate-name "$program" \
  --output "$out/$program" --library-crates "$(IFS=,; echo "${library[*]}")" "${interfaces[@]}" \
  "${roots[@]}" "$program=$folder/src/main.rt,$below"
