"""All cross-stage pydantic IRs."""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, model_validator

EdgeKind = Literal["call", "http", "publish", "consume", "db"]


# ---- ingest stage ----


class ChangeSet(BaseModel):
    """What a diff touched. Covers both a GitHub PR and a local git ref.

    files maps repo-relative path -> new-side line numbers of added/modified
    lines. An empty list means the file was touched but has no new lines
    (e.g. pure deletion): the node still counts as changed, call sites don't.
    """

    files: dict[str, list[int]] = {}
    title: str = ""


# ---- parse stage ----


class CallSite(BaseModel):
    file: str
    line: int
    caller: str  # enclosing qualname, e.g. "api.create"
    callee: str  # dotted target after import resolution, e.g. "orders.create_order"
    kind: EdgeKind = "call"
    detail: str = ""  # e.g. URL literal for http calls


class ModuleInfo(BaseModel):
    path: str
    module: str  # dotted module name relative to repo root
    imports: dict[str, str] = {}  # local name -> dotted target
    defs: list[str] = []
    calls: list[CallSite] = []
    routes: list[str] = []  # served endpoints, e.g. "POST /score"


# ---- graph stage ----


class GraphNode(BaseModel):
    id: str
    label: str
    external: bool = False  # synthetic node (http target, db, queue)
    changed: bool = False
    routes: list[str] = []  # endpoints this service serves


class GraphEdge(BaseModel):
    source: str
    target: str
    kind: EdgeKind = "call"
    label: str = ""
    changed: bool = False
    evidence: list[str] = []  # "file:line callee" strings backing this edge


class ServiceGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


# ---- layout stage ----


class LayoutGraph(BaseModel):
    graph: ServiceGraph
    positions: dict[str, tuple[float, float]]  # node id -> Manim frame coords


class Node(BaseModel):
    id: str
    label: str
    pos: tuple[float, float]  # Manim frame coords: x in ~[-7, 7], y in ~[-4, 4], y up
    changed: bool = False


class Edge(BaseModel):
    source: str
    target: str
    kind: EdgeKind = "call"
    label: str = ""
    changed: bool = False


class PacketTravel(BaseModel):
    type: Literal["packet_travel"]
    source: str
    target: str
    label: str = ""


class Highlight(BaseModel):
    type: Literal["highlight"]
    node: str


class PulseChanged(BaseModel):
    """Pulse every node and edge marked changed."""

    type: Literal["pulse_changed"]


Beat = Annotated[Union[PacketTravel, Highlight, PulseChanged], Field(discriminator="type")]


class SceneSpec(BaseModel):
    title: str = ""
    nodes: list[Node]
    edges: list[Edge]
    beats: list[Beat] = []

    @model_validator(mode="after")
    def _check_refs(self) -> "SceneSpec":
        ids = [n.id for n in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate node ids")
        known = set(ids)
        edge_pairs = set()
        for e in self.edges:
            if e.source not in known or e.target not in known:
                raise ValueError(f"edge {e.source}->{e.target} references unknown node")
            edge_pairs.add((e.source, e.target))
        for b in self.beats:
            if isinstance(b, PacketTravel) and (b.source, b.target) not in edge_pairs:
                raise ValueError(f"packet_travel {b.source}->{b.target} has no matching edge")
            if isinstance(b, Highlight) and b.node not in known:
                raise ValueError(f"highlight references unknown node {b.node!r}")
        return self
