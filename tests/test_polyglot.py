from pathlib import Path

from flowreel.graph import build_graph
from flowreel.parse import parse_repo
from flowreel.scene import build_scene

POLYAPP = Path(__file__).parent / "fixtures" / "polyapp"


def _graph():
    return build_graph(parse_repo(POLYAPP))


def test_js_edges_and_python_side_by_side():
    g = _graph()
    edges = {(e.source, e.target, e.kind) for e in g.edges}
    assert ("gateway", "orders", "call") in edges  # require + member call
    assert ("gateway", "ext:http", "http") in edges  # global fetch
    assert ("orders", "db", "call") in edges
    assert ("db", "ext:db", "db") in edges  # pool.query
    # the Python service coexists in the same graph
    assert "fraud" in {n.id for n in g.nodes}


def test_express_route_extracted_not_treated_as_call():
    g = _graph()
    gateway = next(n for n in g.nodes if n.id == "gateway")
    assert gateway.routes == ["POST /orders"]
    fraud = next(n for n in g.nodes if n.id == "fraud")
    assert fraud.routes == ["POST /score"]


def test_http_edge_has_url_evidence():
    g = _graph()
    http = next(e for e in g.edges if e.kind == "http")
    assert http.label == "https://fraud.internal/score"
    assert any("gateway.js" in ev for ev in http.evidence)


def test_scene_builds():
    spec = build_scene(_graph(), title="polyapp")
    assert spec.nodes and spec.beats
