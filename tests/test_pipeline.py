from pathlib import Path

from flowreel.graph import build_graph
from flowreel.parse import parse_repo
from flowreel.scene import build_scene

MINIAPP = Path(__file__).parent / "fixtures" / "miniapp"


def _graph():
    return build_graph(parse_repo(MINIAPP))


def test_graph_edges():
    g = _graph()
    edges = {(e.source, e.target, e.kind) for e in g.edges}
    assert ("api", "orders", "call") in edges
    assert ("api", "ext:http", "http") in edges
    assert ("orders", "db", "call") in edges
    assert ("db", "ext:db", "db") in edges


def test_http_edge_carries_url_and_evidence():
    g = _graph()
    http = next(e for e in g.edges if e.kind == "http")
    assert http.label == "https://fraud.internal/score"
    assert any("api.py" in ev for ev in http.evidence)


def test_scene_builds_within_frame():
    spec = build_scene(_graph(), title="miniapp")
    assert spec.beats  # SceneSpec validation already ran in the constructor
    for n in spec.nodes:
        assert -7 < n.pos[0] < 7 and -4 < n.pos[1] < 4
