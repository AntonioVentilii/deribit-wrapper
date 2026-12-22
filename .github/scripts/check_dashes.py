"""Rule 14 of the code standard: no em dash, and no en dash used as a break between spaces.

Run by CI and by `make dashes`. CHANGELOG.md is left out: release-please writes it
from the merged pull request titles.
"""

import re
import subprocess
import sys

PATTERN = re.compile("\u2014|\\s\u2013\\s")
SKIPPED = {"CHANGELOG.md"}

# A file with dashes today has its own cap, its count of dashes today; it only goes
# down, and the entry goes once the file has none.
CAPS = {"README.md": 10, "CONTRIBUTING.md": 1}


def offending_lines(path: str) -> list[tuple[int, str]]:
    """Return the numbered lines of a text file that break the rule; binary files have none."""
    try:
        with open(path, encoding="utf-8") as f:
            return [
                (n, line.rstrip("\n"))
                for n, line in enumerate(f, 1)
                if PATTERN.search(line)
            ]
    except UnicodeDecodeError:
        return []


def main() -> int:
    """Check every tracked file against its cap and report the ones over it."""
    files = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=True
    ).stdout.split()
    status = 0
    for path in files:
        if path in SKIPPED:
            continue
        lines = offending_lines(path)
        # dashes, not lines, so a second one on a line already over is caught too
        count = sum(len(PATTERN.findall(line)) for _, line in lines)
        cap = CAPS.get(path, 0)
        if count > cap:
            print(
                f"{path} has {count} em dashes or spaced en dashes, over its limit of {cap}:"
            )
            for n, line in lines:
                print(f"  {n}: {line}")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
