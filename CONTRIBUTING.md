# Contributing

## Before a change

- Open an issue first for a change of a promise: a clause in a `src/` folder, or a definition in a `specs/` folder. A weaker clause, or a
  precondition, breaks callers' proofs. A stronger clause breaks none.
- What Matrix clients send is read. Anything else is refused, and the session is as before.
- Each promise has a row in [docs/guarantees.md](docs/guarantees.md), with what holds it. Hold a new feature against the rows that are there. Do not add a
  sentence that no clause, theorem or test backs, and none that suggests that secrecy is proved. A row that gets weaker needs a line in the changelog.

## Setting up

You need x86-64 Linux, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, a C compiler, and Python 3.14. Rattle has to be in
`.cache/upstream`, at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` and with its compiler in `rattle/build/rattle`.
[rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt#on-your-computer) says how to unpack one that is already built.

## Checks

```sh
bazel build //...                 # with all proofs. The first time: minutes, up to 14 GiB of memory
bazel test //tests/save:test //tests/restart:test
tests/refused/code.sh             # plants bugs, which the proved build has to refuse
python3 tests/readme.py           # the README shows its example as the file has it
```

The comparisons below use a build without proofs. They need Rattle's library, compiled once, and the sources of passhash:

```sh
(cd .cache/upstream/rattle && bazel build --output_groups=code //library/{core,os,access,heap,global,alloc,std})
git clone --branch v1.0.0 https://github.com/BackendCat/passhash.git .cache/passhash
python3 -m venv .scratch/python
. .scratch/python/bin/activate
python3 -m pip install --require-hashes -r tests/requirements.txt
tests/run.sh
```

- `tests/vectors.py` has published results of RFC 7748, RFC 8032, libolm, matrix-rust-sdk and mautrix, and damages a few messages, keys and saves at every bit.
- `tests/states.py` reads what released versions saved. `tests/states.py DRIVER VERSION` writes the file of a new one, once before each release.
  The older files are never changed.
- `tests/drawn.py` looks for a secret that comes twice, and refuses random bytes to the calls that need them.
- `tests/storing.py` plays each list of [docs/storing.md](docs/storing.md) with a crash after every line, and then the orders that the page
  warns of. A new line there needs one here. `tests/room.py` runs the example, and looks at its files.
- `tests/lives.py DRIVER [SEED [LIVES]]` lets three people follow that page for whole lives by chance, with crashes, lost answers, late letters and old backups.
  A life that fails is cut down to the steps that it needs. `tests/refused/lives.py` plants bugs that it has to find.
- `tests/bot.py` checks that a late room key and two restarts lead to one reply.
- `tests/compare.py` writes to and reads from vodozemac 0.10.0, the newest version that its Python package has: long random conversations,
  crossed starts, fallback keys, and each limit on both of its sides. `tests/run.sh SEED` repeats the course of a run, but not its keys.
- `tests/speed.py .scratch/unproved/driver` prints how long the calls take. Nothing compares the numbers.

Never put a key or a message of a real account into a test or an issue.

## Rules

- A new function gets its `requires` and `ensures`. Everything that draws no random bytes is `#[total]`: no `partial`, no `unproved`.
- A proof has no hole (`?`) and no `axiom`.
- A new planted bug is a patch in `tests/refused/code/PACKAGE/`, with a text that the refusal has to say.
- A definition follows its description, and names the section. Code that is ported names its source, which has to be under MIT or
  Apache-2.0. Never port from Element, Synapse or Signal's libraries, which are under AGPL or GPL.
- Comments say why, not what. Text in code and documents is plain ASCII, except for AnTT's own symbols and real output.
- One change in one commit, with a one-line message that says what it does.
