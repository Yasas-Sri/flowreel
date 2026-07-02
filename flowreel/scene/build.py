"""ServiceGraph -> SceneSpec. Enforces the node budget, then lays out and beats."""

from flowreel.ir import Edge, Node, PacketTravel, PulseChanged, SceneSpec, ServiceGraph
from flowreel.layout import layout

NODE_BUDGET = 10
BEAT_BUDGET = 8
LABEL_MAX = 24


def _trim(graph: ServiceGraph) -> ServiceGraph:
    if len(graph.nodes) <= NODE_BUDGET:
        return graph
    degree = {n.id: 0 for n in graph.nodes}
    for e in graph.edges:
        degree[e.source] += 1
        degree[e.target] += 1
    keep = {
        i for i, _ in sorted(degree.items(), key=lambda kv: (-kv[1], kv[0]))[:NODE_BUDGET]
    }
    return ServiceGraph(
        nodes=[n for n in graph.nodes if n.id in keep],
        edges=[e for e in graph.edges if e.source in keep and e.target in keep],
    )


def _short_label(kind: str, label: str) -> str:
    if kind == "db":
        label = label.split(" ")[0]  # "INSERT INTO orders ..." -> "INSERT"
    elif kind == "http":
        label = label.removeprefix("https://").removeprefix("http://")
    return label[:LABEL_MAX]


def build_scene(graph: ServiceGraph, title: str = "") -> SceneSpec:
    graph = _trim(graph)
    lg = layout(graph)
    nodes = [
        Node(id=n.id, label=n.label, pos=lg.positions[n.id], changed=n.changed)
        for n in graph.nodes
    ]
    edges = [
        Edge(
            source=e.source,
            target=e.target,
            kind=e.kind,
            label=_short_label(e.kind, e.label),
            changed=e.changed,
        )
        for e in graph.edges
    ]
    # animate packets left-to-right along the layered flow, changed edges first
    ordered = sorted(
        graph.edges, key=lambda e: (not e.changed, lg.positions[e.source][0], e.source, e.target)
    )
    beats = [
        PacketTravel(type="packet_travel", source=e.source, target=e.target)
        for e in ordered[:BEAT_BUDGET]
    ]
    if any(n.changed for n in graph.nodes) or any(e.changed for e in graph.edges):
        beats.append(PulseChanged(type="pulse_changed"))
    return SceneSpec(title=title, nodes=nodes, edges=edges, beats=beats)
