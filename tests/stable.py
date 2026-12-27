"""Check historical writes with the current driver and the read-only archive example."""
import json
import resource
import signal
from pathlib import Path
import subprocess
import sys
import tempfile

from driver import Driver
from versions import saved_states

driver = Driver(str(Path(sys.argv[1]).resolve()))
archive = Path(sys.argv[2]).resolve()
tests = Path(__file__).parent
key = bytes(range(32))
other = driver.call("key_text", bytes(32)).encode()
for version in ("0.2.0", "0.3.0", "0.4.0", "0.4.1"):
    row = json.loads((tests / "history" / f"ratchet-v{version}.json").read_text())
    text = row["text"].encode()
    iv, mac = (value.encode() for value in row["check"])
    sealed = [value.encode() for value in row["sealed"]]
    assert driver.call("key_text", key) == row["text"]
    assert driver.call("read_key", text) == row["text"]
    assert driver.call("read_key", other) == other.decode()
    assert driver.refusal("read_key", b"bad!", b"", b"") == "Text"
    for method in ("read_key", "check_parsed"):
        assert driver.refusal(method, text, b"!", mac) == "Check"
        assert driver.refusal(method, other, iv, mac) == "OtherKey"
        assert driver.call(method, text, iv, mac) == row["text"]
    assert driver.call("seal_with_iv", key, b"demo", b"sample", bytes(range(16))).split() == row["sealed"]
    assert driver.bytes("open", key, b"demo", *sealed) == b"sample"
    assert driver.refusal("open", key, b"other", *sealed) == "Code"
    assert driver.refusal("open", key, b"demo", b"!", *sealed[1:]) == "Malformed"
    print(version, "recovery and storage")

for file in saved_states(tests / "states"):
    version = file.stem
    row = json.loads(file.read_text())
    for kind, saved in [("account", row["account"]["saved"]), ("sender", row["room"]["sender"]),
                        *(("session", it["saved"]) for it in row["sessions"])]:
        handle = driver.call("restore_" + kind, saved)
        assert driver.call("save_" + kind, handle) == saved, (version, kind)
    reader = row["room"]["reader"]
    handle = driver.call("import", reader)
    assert driver.call("export", handle, 300) == reader
    # A compatible copy can still undo a decision to forget message 300.
    for cutoff in (301, 65535, 65536):
        current = driver.call("import", reader)
        driver.call("advance", current, cutoff)
        candidate = driver.call("import", reader)
        assert driver.call("continues", current, candidate) == "true"
        assert driver.call("first_known", candidate) == "300"
        driver.call("advance", candidate, cutoff)
        assert driver.call("first_known", candidate) == str(cutoff)
        assert driver.refusal("read", candidate, row["room"]["message"]) == "TooEarly"
    if version.startswith(("0.4.", "1.")):
        saved = row["device"]["saved"]
        assert driver.call("resave", saved) == saved
        assert driver.refusal("resave", saved[:-8]) == "Damaged"
    print(version, "saved bytes")

# Acknowledgements leave holes. Check IDs without sorting the messages themselves.
example = json.loads((tests / "states/1.0.0.json").read_text())
header, account, *_ = bytes.fromhex(example["device"]["saved"]).splitlines()
prefix = b"\n".join([header, account, b"next 5", b""])
pending = prefix + b"room-3 YQ\nroom-0 Yg\nroom-2 Yw\n"
assert driver.bytes("resave", pending + b"end\n") == pending + b"end\n"
for repeated_or_unissued in (0, 3, 5):
    assert driver.refusal("resave", pending + b"room-%d ZA\nend\n" % repeated_or_unissued) == "Damaged"

# Files left by each tagged bot and room example after a complete run.
for version in ("0.4.0", "0.4.1"):
    for example, peer in (("bot", "bot"), ("room", "bob")):
        for who in ("alice", peer):
            path = tests / "history" / f"v{version}-{example}-{who}.device"
            data = path.read_bytes()
            assert driver.bytes("resave", data) == data, path
            expected = {
                ("bot", "alice"): "1 0 " + b"!status".hex(),
                ("bot", "bot"): "2 0",
                ("room", "alice"): "1 0",
                ("room", "bob"): "2 1",
            }
            assert driver.call("old_device", data).rstrip() == expected[example, who], path
            assert driver.refusal("resave", data[:-4]) == "Damaged", path
    print(version, "bot and room files")

for who in ("alice", "bob"):
    path = tests / "history" / f"ratchet-{who}.room"
    data = path.read_bytes()
    assert driver.refusal("resave", data) == "OtherVersion"
    lines = [line for line in data.splitlines(keepends=True)
             if line.startswith((b"reader ", b"heard-", b"letter ", b"unsent "))]
    result = subprocess.check_output([archive, "--history", path])
    assert result == b"ratchet-history 1\n" + b"".join(lines) + b"end\n"
    assert data == path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        cut = Path(folder) / who
        for bad, reason in [(data[:-4], b"incomplete"), (b"other 2\n", b"header"),
                            (data.replace(b"account ", b"account !", 1), b"invalid")]:
            cut.write_bytes(bad)
            run = subprocess.run([archive, "--history", cut], capture_output=True, timeout=10)
            assert run.returncode == 1 and not run.stdout and reason in run.stderr
            assert cut.read_bytes() == bad

        # The old reader permits repeated receipts. Preserve them for review.
        duplicate = next(line for line in lines if line.startswith(b"heard-"))
        copy = data.replace(duplicate, duplicate * 2, 1)
        cut.write_bytes(copy)
        assert subprocess.check_output([archive, "--history", cut]) == result.replace(duplicate, duplicate * 2, 1)
        assert cut.read_bytes() == copy

        def short_write():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (20, 20))

        with (Path(folder) / "short").open("xb") as target:
            run = subprocess.run([archive, "--history", path], stdout=target, stderr=subprocess.PIPE,
                                 preexec_fn=short_write, timeout=10)
            assert run.returncode == 1 and b"partial export" in run.stderr
        assert path.read_bytes() == data
    print(who, "history only", len(lines), "rows")
