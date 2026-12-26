#!/bin/bash
# Builds the calls without proofs and compares them with other implementations.
# Usage: tests/run.sh [SEED]. It needs `.cache/upstream`, a checkout of Rattle whose library is built, and a Python with
# the packages of `tests/requirements.txt`, named by $PYTHON.
set -euo pipefail

cd "$(dirname "$0")/.."
tools/unproved.sh tests/driver
tools/unproved.sh examples/room
tools/unproved.sh examples/archive
tools/unproved.sh examples/bot
"${PYTHON:-python3}" tests/vectors.py .scratch/unproved/driver
"${PYTHON:-python3}" tests/states.py .scratch/unproved/driver
"${PYTHON:-python3}" tests/stable.py .scratch/unproved/driver .scratch/unproved/archive
"${PYTHON:-python3}" tests/drawn.py .scratch/unproved/driver
"${PYTHON:-python3}" tests/storing.py .scratch/unproved/driver
"${PYTHON:-python3}" tests/lives.py .scratch/unproved/driver
"${PYTHON:-python3}" tests/compare.py .scratch/unproved/driver "$@"
"${PYTHON:-python3}" tests/room.py .scratch/unproved/room
"${PYTHON:-python3}" tests/bot.py .scratch/unproved/bot
