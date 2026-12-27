#!/bin/bash
# Builds the calls without proofs and compares them with other implementations.
# Usage: tests/run.sh [SEED]. It needs `.cache/upstream`, a checkout of Rattle whose library is built, and a Python with
# the packages of `tests/requirements.txt`, named by $PYTHON.
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/.."
tools/unproved.sh tests/driver
tools/unproved.sh examples/room
tools/unproved.sh examples/archive
tools/unproved.sh examples/bot
out="$PWD/.scratch/unproved"
"${PYTHON:-python3}" tests/vectors.py "$out/driver"
"${PYTHON:-python3}" tests/states.py "$out/driver"
"${PYTHON:-python3}" tests/stable.py "$out/driver" "$out/archive"
"${PYTHON:-python3}" tests/drawn.py "$out/driver"
"${PYTHON:-python3}" tests/storing.py "$out/driver"
"${PYTHON:-python3}" tests/lives.py "$out/driver"
"${PYTHON:-python3}" tests/compare.py "$out/driver" "$@"
"${PYTHON:-python3}" tests/room.py "$out/room"
"${PYTHON:-python3}" tests/bot.py "$out/bot"
