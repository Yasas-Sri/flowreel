"""Pydantic schemas for LLM responses. The LLM only ever emits these."""

from pydantic import BaseModel

from flowreel.ir import EdgeKind


class EdgeRewrite(BaseModel):
    """Identify an existing edge by (source, target, kind); optionally redirect
    its target to an internal service and/or relabel it."""

    source: str
    target: str
    kind: EdgeKind
    new_target: str | None = None
    label: str | None = None


class NodeRelabel(BaseModel):
    id: str
    label: str


class GraphRefinement(BaseModel):
    edge_rewrites: list[EdgeRewrite] = []
    node_relabels: list[NodeRelabel] = []
