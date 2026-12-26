"""One reply over restarts, even when the command came before its key."""
import pathlib
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as base:
    folder = pathlib.Path(base) / "devices"
    run = subprocess.run([sys.argv[1], folder], text=True, capture_output=True, timeout=30)
    if (run.returncode, run.stdout) != (0, "to Alice: online\n"):
        sys.exit(f"bot: status {run.returncode}, and it said\n{run.stdout}{run.stderr}")
print("one reply to the early event over two restarts")
