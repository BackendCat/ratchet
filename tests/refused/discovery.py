"""Require a nonempty suite and exact patch context. Run only a fake build."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as root:
    folder = Path(root) / "tests/refused"
    folder.mkdir(parents=True)
    script = shutil.copy(Path(__file__).with_name("code.sh"), folder)
    build = Path(root) / "build"
    build.write_text("""#!/bin/sh
echo built >> calls
if grep -qx changed tests/refused/work/sample/text; then
    echo example
    exit 1
fi
exit 0
""")
    build.chmod(0o700)
    calls = Path(root) / "calls"

    def run():
        return subprocess.run([script], capture_output=True, timeout=10,
                              env=dict(os.environ, RATTLE_BUILD=str(build)))

    for case in ("missing", "empty"):
        if case == "empty":
            (folder / "code").mkdir()
        result = run()
        if result.returncode == 0 or b"tests/refused/code" not in result.stderr or calls.exists():
            raise SystemExit(f"{case} patch directory went undetected")

    sample = Path(root) / "sample"
    sample.mkdir()
    patches = folder / "code/sample"
    patches.mkdir()
    (patches / "change.patch").write_text("""Refused: example
--- a/text
+++ b/text
@@ -1,3 +1,3 @@
 one
-two
+changed
 three
""")
    (sample / "text").write_text("one\ntwo\nthree\n")
    if run().returncode or calls.read_text().splitlines() != ["built", "built"]:
        raise SystemExit("a matching patch must run both builds")
    calls.unlink()
    patch = patches / "change.patch"
    valid = patch.read_text()
    for marker in ("Refused:   ", "Refused: example\nRefused: ", "Refused: example\nRefused:"):
        patch.write_text(valid.replace("Refused: example", marker))
        if run().returncode == 0:
            raise SystemExit(f"a blank diagnostic cannot identify a refusal: {marker!r}")
    patch.write_text(valid)
    calls.unlink(missing_ok=True)
    (sample / "text").write_text("stale\ntwo\nthree\n")
    if run().returncode == 0 or calls.read_text().splitlines() != ["built"]:
        raise SystemExit("a patch with stale context reached the second build")
print("missing, empty and stale patch suites fail, and a matching patch runs")
