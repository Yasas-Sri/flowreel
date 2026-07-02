from pathlib import Path

from flowreel.graph import build_graph
from flowreel.graph.refine import _prompt, apply_refinement
from flowreel.llm.schemas import EdgeRewrite, GraphRefinement, NodeRelabel
from flowreel.parse import parse_repo

MINIAPP = Path(__file__).parent / "fixtures" / "miniapp"


def _graph():
    return build_graph(parse_repo(MINIAPP))


def test_routes_extracted_onto_node():
    g = _graph()
    fraud = next(n for n in g.nodes if n.id == "fraud")
    assert fraud.routes == ["POST /score"]


def test_apply_refinement_redirects_and_relabels():
    g = _graph()
    ref = GraphRefinement(
        edge_rewrites=[
            EdgeRewrite(
                source="api", target="ext:http", kind="http",
                new_target="fraud", label="score order",
            )
        ],
        node_relabels=[NodeRelabel(id="orders", label="Orders Service")],
    )
    out = apply_refinement(g, ref)
    edges = {(e.source, e.target, e.kind) for e in out.edges}
    assert ("api", "fraud", "http") in edges
    assert next(n for n in out.nodes if n.id == "orders").label == "Orders Service"
    # ext:http lost its only edge and must be gone
    assert "ext:http" not in {n.id for n in out.nodes}
    # original graph untouched
    assert ("api", "ext:http", "http") in {(e.source, e.target, e.kind) for e in g.edges}


def test_apply_refinement_ignores_bogus_proposals():
    g = _graph()
    before = g.model_dump()
    ref = GraphRefinement(
        edge_rewrites=[
            EdgeRewrite(source="nope", target="ext:http", kind="http", new_target="fraud"),
            EdgeRewrite(source="api", target="ext:http", kind="http", new_target="ghost-node"),
        ],
        node_relabels=[NodeRelabel(id="ghost-node", label="Ghost")],
    )
    out = apply_refinement(g, ref)
    assert out.model_dump() == before


def test_prompt_renders_with_graph_and_schema():
    p = _prompt(_graph())
    assert "ext:http" in p and "edge_rewrites" in p
