"""Check a second excerpt even if the first one is correct."""
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

block = "<!-- example: bot.rt 1-1 -->\n```rust\nok\n```\n"


def check(text):
    with patch.object(Path, "read_text", lambda path: text if path.name == "README.md" else "ok\n"):
        run_path(str(Path(__file__).with_name("readme.py")), run_name="__main__")


check(block + "\nMore examples\n" + block)
for bad in ("", block.replace("1-1", "1-2"), block + block.replace("1-1", "1-"),
            block + block.replace("ok", "wrong")):
    try:
        check(bad)
    except SystemExit as error:
        assert error.code
    else:
        raise AssertionError(bad)
