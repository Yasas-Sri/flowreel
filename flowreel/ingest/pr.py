"""GitHub PR acquisition via the gh CLI: clone at PR head + parsed diff."""

import json
import re
import subprocess
import tempfile
from pathlib import Path

from flowreel.ingest.diff import parse_unified_diff
from flowreel.ir import ChangeSet


def _gh(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(["gh", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def fetch_pr(spec: str) -> tuple[Path, ChangeSet]:
    """"owner/repo#123" -> (checkout dir at PR head, ChangeSet). Requires gh auth."""
    m = re.fullmatch(r"([\w.-]+/[\w.-]+)#(\d+)", spec)
    if not m:
        raise ValueError(f"expected owner/repo#123, got {spec!r}")
    repo, num = m.group(1), m.group(2)

    workdir = Path(tempfile.mkdtemp(prefix="flowreel-pr-"))
    _gh(["repo", "clone", repo, str(workdir)])
    _gh(["pr", "checkout", num], cwd=workdir)

    title = json.loads(_gh(["pr", "view", num, "--json", "title"], cwd=workdir))["title"]
    diff = _gh(["pr", "diff", num], cwd=workdir)
    return workdir, ChangeSet(files=parse_unified_diff(diff), title=title)
