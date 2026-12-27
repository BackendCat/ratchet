"""An empty or unreadable test suite must fail before the first build."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as root:
    folder = Path(root) / "tests/refused"
    folder.mkdir(parents=True)
    script = shutil.copy(Path(__file__).with_name("code.sh"), folder)
    for case in ("missing", "empty"):
        if case == "empty":
            (folder / "code").mkdir()
        run = subprocess.run([script], capture_output=True, timeout=10,
                             env=dict(os.environ, RATTLE_BUILD="/usr/bin/true"))
        if run.returncode == 0 or b"code" not in run.stderr:
            raise SystemExit(f"{case} patch directory went undetected")
print("missing and empty patch directories are reported")
