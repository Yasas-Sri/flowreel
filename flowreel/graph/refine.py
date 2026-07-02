"""LLM refinement of the deterministic ServiceGraph (M2).

The LLM only proposes a GraphRefinement (schema-validated); this module
applies it defensively — proposals referencing unknown nodes/edges are
dropped, so a confused model can degrade the polish but never the structure.
"""

from importlib.resources import files

from flowreel.ir import ServiceGraph
from flowreel.llm import complete_json
from flowreel.llm.schemas import GraphRefinement


def _prompt(graph: ServiceGraph) -> str:
    template = files("flowreel.llm").joinpath("prompts/refine_graph_v1.md").read_text()
    schema_json = GraphRefinement(
        edge_rewrites=[], node_relabels=[]
    ).model_json_schema()
    return template.format(graph=graph.model_dump_json(indent=2), schema=schema_json)


def apply_refinement(graph: ServiceGraph, ref: GraphRefinement) -> ServiceGraph:
    graph = graph.model_copy(deep=True)
    node_ids = {n.id for n in graph.nodes}

    for rw in ref.edge_rewrites:
        edge = next(
            (e for e in graph.edges if (e.source, e.target, e.kind) == (rw.source, rw.target, rw.kind)),
            None,
        )
        if edge is None:
            continue
        if rw.new_target and rw.new_target in node_ids and rw.new_target != edge.source:
            edge.target = rw.new_target
        if rw.label:
            edge.label = rw.label

    for rl in ref.node_relabels:
        for n in graph.nodes:
            if n.id == rl.id:
                n.label = rl.label

    # external nodes that lost all their edges are gone for good
    used = {e.source for e in graph.edges} | {e.target for e in graph.edges}
    graph.nodes = [n for n in graph.nodes if not n.external or n.id in used]
    return graph


def refine_graph(graph: ServiceGraph) -> ServiceGraph:
    return apply_refinement(graph, complete_json(_prompt(graph), GraphRefinement))
