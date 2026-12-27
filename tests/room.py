"""Runs examples/room as a person would, and looks at the files that it leaves. Usage: tests/room.py PROGRAM"""

import pathlib
import resource
import signal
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
    # A disk that is full: no file can grow over the limit. Nothing may go on from what was not saved.
    for limit in range(100, 1500, 100):
        folder = pathlib.Path(above) / f"limit-{limit}"
        run = subprocess.run([sys.argv[1], folder], capture_output=True, text=True, preexec_fn=lambda: (
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN), resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))))
        if run.returncode != 1 or not SAID.startswith(run.stdout) or "can't save" not in run.stderr:
            sys.exit(f"room: with {limit} bytes, status {run.returncode}, and it said\n{run.stdout}{run.stderr}")
        if run.stdout == SAID or (run.stdout and not all((folder / name).is_file() for name in ("alice", "bob"))):
            sys.exit(f"room: with {limit} bytes the conversation went on without a save")
        for path in folder.iterdir():
            if path.suffix == "" and not path.read_bytes().endswith(b"\nend\n"):
                sys.exit(f"room: with {limit} bytes, {path.name} is not whole")
print("the example goes on after a restart, and only its owner can read its files")
