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

    def rows(who):
        path = folder / who
        if not path.is_file():
            sys.exit(f"bot: no file for {who}")
        lines = path.read_text().splitlines()
        if not lines or lines[0] != "ratchet-device 1" or lines[-1] != "end":
            sys.exit(f"bot: incomplete file for {who}")
        return lines

    bot = rows("bot")
    receipts = [line for line in bot if line.startswith("done-")]
    if len(receipts) != 1 or not receipts[0].startswith("done-7-0-") or not receipts[0].endswith(" "):
        sys.exit("bot: expected one handled command without its text")
    if "next 2" not in bot or any(line.startswith(("new-", "waiting-", "first-", "later-", "room-")) for line in bot):
        sys.exit("bot: expected two sends and an empty queue")
    replies = [line for line in rows("alice") if line.startswith("new-")]
    if len(replies) != 1 or not replies[0].startswith("new-1-0-") or not replies[0].endswith(" b25saW5l"):
        sys.exit("bot: Alice did not save exactly one online reply")
print("one reply to the early event over three restarts")
