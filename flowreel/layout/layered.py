"""ServiceGraph -> Manim frame coordinates.

Layered left-to-right layout: layer = longest path from a root, x by layer,
y spread within a layer. Manim frame is ~14.2 x 8, origin center, y UP.

# ponytail: hand-rolled layering, no graphviz system dep. Swap in
# graphviz `dot` via pydot when crossing-heavy graphs get unreadable.
"""

from flowreel.ir import LayoutGraph, ServiceGraph

X_MIN, X_MAX = -5.6, 5.6
Y_MIN, Y_MAX = -3.1, 2.4  # leave headroom for the title


def layout(graph: ServiceGraph) -> LayoutGraph:
    ids = [n.id for n in graph.nodes]
    layer = {i: 0 for i in ids}
    # longest-path layering; bounded relaxation so cycles can't spin forever
    for _ in range(len(ids)):
        moved = False
        for e in graph.edges:
            if e.source in layer and e.target in layer and layer[e.target] < layer[e.source] + 1:
                layer[e.target] = layer[e.source] + 1
                moved = True
        if not moved:
            break

    columns: dict[int, list[str]] = {}
    for i in sorted(ids):
        columns.setdefault(layer[i], []).append(i)

    n_layers = len(columns)
    positions: dict[str, tuple[float, float]] = {}
    for col_idx, lv in enumerate(sorted(columns)):
        x = 0.0 if n_layers == 1 else X_MIN + (X_MAX - X_MIN) * col_idx / (n_layers - 1)
        col = columns[lv]
        for row, node_id in enumerate(col):
            y = 0.0 if len(col) == 1 else Y_MAX - (Y_MAX - Y_MIN) * row / (len(col) - 1)
            positions[node_id] = (round(x, 2), round(y, 2))
    return LayoutGraph(graph=graph, positions=positions)
