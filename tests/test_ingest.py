import shutil
import subprocess
from pathlib import Path

from flowreel.graph import build_graph
from flowreel.ingest import local_changes, parse_unified_diff
from flowreel.parse import parse_repo

MINIAPP = Path(__file__).parent / "fixtures" / "miniapp"

SAMPLE_DIFF = """\
diff --git a/api.py b/api.py
index 111..222 100644
--- a/api.py
+++ b/api.py
@@ -5,3 +5,4 @@ def create(payload):
 def create(payload):
     orders.create_order(payload)
+    audit.log(payload)
     requests.post("https://fraud.internal/score", json=payload)
diff --git a/gone.py b/gone.py
deleted file mode 100644
--- a/gone.py
+++ /dev/null
@@ -1,2 +0,0 @@
-x = 1
-y = 2
"""


def test_parse_unified_diff():
    files = parse_unified_diff(SAMPLE_DIFF)
    assert files == {"api.py": [7]}  # deletion target /dev/null is ignored


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo, check=True, capture_output=True,
    )


def test_local_diff_marks_changed(tmp_path):
    repo = tmp_path / "app"
    shutil.copytree(MINIAPP, repo)
    _git(repo, "init")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base")

    # touch the fraud-scoring call line in api.py
    api = repo / "api.py"
    api.write_text(
        api.read_text().replace(
            'requests.post("https://fraud.internal/score", json=payload)',
            'requests.post("https://fraud.internal/score", json=payload, timeout=5)',
        )
    )

    changes = local_changes(repo, "HEAD")
    graph = build_graph(parse_repo(repo), changes)

    changed_nodes = {n.id for n in graph.nodes if n.changed}
    changed_edges = {(e.source, e.target) for e in graph.edges if e.changed}
    assert changed_nodes == {"api"}
    assert changed_edges == {("api", "ext:http")}
    # untouched edge stays unchanged
    assert not next(
        e for e in graph.edges if (e.source, e.target) == ("orders", "db")
    ).changed
