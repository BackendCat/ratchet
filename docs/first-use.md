# Check recovery text before use

This caller uses the public ratchet tag `v1.0.0`. Match on `Result<StorageKey, KeyError>`. Bad text, a failed check and a different key are separate errors. Passing `None` checks the encoding but cannot establish which account the key belongs to. Supply the stored key check when available. Key creation can fail if randomness is unavailable.

Start in an empty directory on x86-64 Linux with AVX2. Use Bash, Git, GCC, Python 3, curl,
GNU tar, zstd, sha256sum and Bazelisk installed as `bazel`. The compiler
archive is the unofficial Rattle build used in CI. The root module supplies
all overrides, including those needed by dependencies.

```bash
set -euo pipefail
mkdir -p .cache/upstream src proofs
curl -fsSL https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/rattle-3237c1496-linux-x86_64.tar.zst -o .cache/compiler.tar.zst
echo 'b731d6d0c3fdf9127c165cf757b36b632e22212b0be28afb4628922cb0bb698f  .cache/compiler.tar.zst' | sha256sum -c -
tar --zstd -xf .cache/compiler.tar.zst -C .cache/upstream
echo .cache > .bazelignore
cat > .bazelversion <<'END'
9.3.1
END
cat > .bazelrc <<'END'
build --incompatible_strict_action_env
build --sandbox_default_allow_network=false
build --keep_going
# This takes your options for Rattle's folder.
try-import %workspace%/.cache/upstream/rattle/user.bazelrc
END
cat > MODULE.bazel <<'END'
module(name = "useratchet")
bazel_dep(name = "ratchet")
git_override(
    module_name = "ratchet",
    remote = "https://github.com/BackendCat/ratchet.git",
    tag = "v1.0.0",
)

bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    tag = "v0.3.0",
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = ".cache/upstream/rattle",
)
END
cat > BUILD.bazel <<'END'
load("@rattle//bazel:rules.bzl", "rattle_binary")

rattle_binary(
    name = "check",
    deps = ["@ratchet//:ratchet", "@rattle//library/std"],
)
END
cat > src/main.rt <<'END'
#![targets("x86_64-linux")]

use ratchet::secret_storage::StorageKey;

#[unconfined]
fn main() -> u8 {
    // Reject a typing error before asking the server for stored secrets.
    let Ok(key) = StorageKey::new() else { return 2; };
    if StorageKey::from_text(&key.to_text(), None).is_err() { return 3; }
    if StorageKey::from_text("bad input", None).is_ok() { return 1; }
    println!("retype recovery text");
    0
}
END
cat > proofs/Lib.antt <<'END'
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where
pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic
END
bazel build //:check
"$PWD/bazel-bin/check"
```

Expect `retype recovery text` and exit status 0. The program takes no input. It accepted the generated text and rejected the bad input. A nonzero exit means a check or
setup step failed.
