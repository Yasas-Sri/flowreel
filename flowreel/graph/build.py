"""Deterministic ServiceGraph assembly from parsed modules.

M1: import-resolved internal call edges + synthetic external nodes for
http/db/queue traffic. The LLM refinement of cross-service edges is M2.
"""

from collections import defaultdict

from flowreel.ir import ChangeSet, GraphEdge, GraphNode, ModuleInfo, ServiceGraph

EXTERNAL = {
    "http": ("ext:http", "External HTTP"),
    "db": ("ext:db", "Database"),
    "publish": ("ext:queue", "Queue"),
    "consume": ("ext:queue", "Queue"),
}


def _node_of(module: str, common_root: str) -> str:
    parts = module.split(".")
    if common_root and parts[0] == common_root and len(parts) > 1:
        parts = parts[1:]
    return parts[0]


def build_graph(mods: list[ModuleInfo], changes: ChangeSet | None = None) -> ServiceGraph:
    known_modules = {m.module for m in mods}
    roots = {m.module.split(".")[0] for m in mods}
    common_root = roots.pop() if len(roots) == 1 else ""
    changed_lines = {f: set(lines) for f, lines in changes.files.items()} if changes else {}

    node_ids: set[str] = {_node_of(m.module, common_root) for m in mods}
    changed_nodes: set[str] = set()
    external_used: set[str] = set()
    # (source, target, kind) -> {"labels": [..], "evidence": [..], "changed": bool}
    agg: dict[tuple[str, str, str], dict] = defaultdict(
        lambda: {"labels": [], "evidence": [], "changed": False}
    )

    for mod in mods:
        src = _node_of(mod.module, common_root)
        if mod.path in changed_lines:
            changed_nodes.add(src)
        for call in mod.calls:
            if call.kind == "call":
                target_mod = _resolve_internal(call.callee, known_modules)
                if not target_mod:
                    continue
                tgt = _node_of(target_mod, common_root)
                if tgt == src:
                    continue
                label = call.callee.split(".")[-1]
                key = (src, tgt, "call")
            else:
                ext_id, _ = EXTERNAL[call.kind]
                external_used.add(call.kind)
                label = call.detail or call.callee.split(".")[-1]
                # consumers receive data: flow points queue -> service
                key = (ext_id, src, call.kind) if call.kind == "consume" else (src, ext_id, call.kind)
            agg[key]["labels"].append(label)
            agg[key]["evidence"].append(f"{call.file}:{call.line} {call.callee}")
            if call.line in changed_lines.get(call.file, ()):
                agg[key]["changed"] = True

    routes_by_node: dict[str, list[str]] = defaultdict(list)
    for mod in mods:
        routes_by_node[_node_of(mod.module, common_root)].extend(mod.routes)

    nodes = [
        GraphNode(id=i, label=i, routes=sorted(routes_by_node[i]), changed=i in changed_nodes)
        for i in sorted(node_ids)
    ]
    nodes += [
        GraphNode(id=EXTERNAL[k][0], label=EXTERNAL[k][1], external=True)
        for k in sorted(external_used)
        if EXTERNAL[k][0] not in {n.id for n in nodes}
    ]
    seen_ext = set()
    nodes = [n for n in nodes if not (n.id in seen_ext or (n.external and seen_ext.add(n.id)))]

    edges = [
        GraphEdge(
            source=s,
            target=t,
            kind=k,
            label=info["labels"][0],
            evidence=info["evidence"],
            changed=info["changed"],
        )
        for (s, t, k), info in sorted(agg.items())
    ]
    # drop nodes with no edges at all — bare utility modules just add noise.
    # Route-serving nodes stay: the LLM stage may wire http edges into them.
    connected = {e.source for e in edges} | {e.target for e in edges}
    nodes = [n for n in nodes if n.id in connected or n.routes] or nodes
    return ServiceGraph(nodes=nodes, edges=edges)


def _resolve_internal(callee: str, known_modules: set[str]) -> str | None:
    """Longest dotted prefix of the callee that is a repo module."""
    parts = callee.split(".")
    for i in range(len(parts), 0, -1):
        prefix = ".".join(parts[:i])
        if prefix in known_modules:
            return prefix
    return None
