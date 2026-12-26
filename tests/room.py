"""Runs examples/room as a person would, and looks at the files that it leaves. Usage: tests/room.py PROGRAM"""

import pathlib
import subprocess
import sys
import tempfile

SAID = """\
to Bob: hello
to Alice: hi there
Bob reads 0: first
Bob reads 2: third
Bob reads 1: late
Bob reads 4: twice
a second program for Alice: refused, since the first still runs
both programs end, and start again
again to Alice: refused
Bob has seen 4 already
6 messages of Alice wait for the server's answer, and go out again
Alice reads 0: first
Bob can't read a message
"""

with tempfile.TemporaryDirectory() as above:
    folder = pathlib.Path(above) / "devices"
    run = subprocess.run([sys.argv[1], folder], capture_output=True, text=True)
    if (run.returncode, run.stdout) != (0, SAID):
        sys.exit(f"room: status {run.returncode}, and it said\n{run.stdout}{run.stderr}")
    files = {path.name: path.read_bytes() for path in folder.iterdir()}
    if sorted(files) != ["alice", "alice.lock", "bob", "bob.lock"]:
        sys.exit(f"room: the files are {sorted(files)}")
    if open_ones := [path.name for path in folder.iterdir() if path.stat().st_mode & 0o077]:
        sys.exit(f"room: others can read {open_ones}")
    # A second run finds devices there, and leaves them alone.
    run = subprocess.run([sys.argv[1], folder], capture_output=True, text=True)
    if run.returncode != 1 or files != {path.name: path.read_bytes() for path in folder.iterdir()}:
        sys.exit(f"room: a second run ended with {run.returncode}, or changed the files")
print("the example goes on after a restart, and only its owner can read its files")
