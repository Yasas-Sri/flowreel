"""Unified-diff parsing and local git diff acquisition."""

import re
import subprocess
from pathlib import Path

from flowreel.ir import ChangeSet


def parse_unified_diff(text: str) -> dict[str, list[int]]:
    """path -> new-side line numbers of added/modified lines."""
    files: dict[str, list[int]] = {}
    current: str | None = None
    new_ln = 0
    for line in text.splitlines():
        if line.startswith("+++ "):
            path = line[4:].split("\t")[0].strip()
            current = None if path == "/dev/null" else path.removeprefix("b/")
            if current:
                files.setdefault(current, [])
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            new_ln = int(m.group(1)) if m else 0
        elif current is None or line.startswith(("diff ", "index ", "--- ", "\\")):
            continue
        elif line.startswith("+"):
            files[current].append(new_ln)
            new_ln += 1
        elif not line.startswith("-"):  # context line
            new_ln += 1
    return files


def local_changes(repo: Path, ref: str) -> ChangeSet:
    out = subprocess.run(
        ["git", "diff", ref],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return ChangeSet(files=parse_unified_diff(out), title=f"diff vs {ref}")
