"""Compare each marked README example with its range in the source."""

import pathlib
import re
import sys

root = pathlib.Path(__file__).parent.parent
page = (root / "README.md").read_text()
markers = list(re.finditer(r"(?m)^[ \t]*<!-- example:", page))
if not markers:
    sys.exit("README.md has no marked examples")
block = re.compile(r" (\S+) (\d+)-(\d+) -->[ \t]*\n```\w*\n(.*?)^```[ \t]*$", re.DOTALL | re.MULTILINE)
for marker in markers:
    match = block.match(page, marker.end())
    if not match:
        sys.exit("README.md has a malformed example")
    name, first, last, shown = match.groups()
    start, end = int(first) - 1, int(last)
    lines = (root / name).read_text().splitlines(keepends=True)
    if not 0 <= start < end <= len(lines) or "".join(lines[start:end]) != shown:
        sys.exit(f"README.md does not show {name} as it is")
print("README.md shows its example as it is")
