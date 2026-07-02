"""Deterministic Manim rendering of a validated SceneSpec.

Must not import llm/, ingest/, or graph/. Reads a SceneSpec and nothing else.
"""

import shutil
from pathlib import Path

from manim import (
    DOWN,
    UP,
    YELLOW,
    Arrow,
    Create,
    Dot,
    FadeIn,
    FadeOut,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    RoundedRectangle,
    Scene,
    Text,
    VGroup,
    Write,
    rotate_vector,
    normalize,
    tempconfig,
)

from flowreel.ir import Edge, Highlight, Node, PacketTravel, PulseChanged, SceneSpec

NODE_WIDTH = 2.4
NODE_HEIGHT = 1.1
EDGE_COLORS = {
    "call": "#9ca3af",
    "http": "#60a5fa",
    "publish": "#fb923c",
    "consume": "#fbbf24",
    "db": "#34d399",
}


def build_node(node: Node) -> VGroup:
    box = RoundedRectangle(
        corner_radius=0.15,
        width=NODE_WIDTH,
        height=NODE_HEIGHT,
        stroke_color=YELLOW if node.changed else "#d1d5db",
        stroke_width=3 if node.changed else 2,
        fill_color="#1e3a5f",
        fill_opacity=0.35,
    )
    label = Text(node.label, font_size=26)
    if label.width > NODE_WIDTH - 0.3:
        label.scale_to_fit_width(NODE_WIDTH - 0.3)
    return VGroup(box, label).move_to((node.pos[0], node.pos[1], 0))


def build_edge(edge: Edge, node_mobs: dict[str, VGroup]) -> VGroup:
    color = YELLOW if edge.changed else EDGE_COLORS[edge.kind]
    arrow = Arrow(
        node_mobs[edge.source][0],
        node_mobs[edge.target][0],
        buff=0.15,
        stroke_width=3,
        max_tip_length_to_length_ratio=0.06,
        color=color,
    )
    group = VGroup(arrow)
    if edge.label:
        text = Text(edge.label, font_size=18, color=color)
        # sit the label just off the arrow midpoint, perpendicular to it
        offset = rotate_vector(normalize(arrow.get_unit_vector()), 3.14159 / 2) * 0.3
        text.move_to(arrow.get_center() + offset)
        group.add(text)
    return group


class FlowScene(Scene):
    def __init__(self, spec: SceneSpec, **kwargs):
        self.spec = spec
        super().__init__(**kwargs)

    def construct(self):
        spec = self.spec
        node_mobs = {n.id: build_node(n) for n in spec.nodes}
        edge_mobs = {(e.source, e.target): build_edge(e, node_mobs) for e in spec.edges}

        if spec.title:
            title = Text(spec.title, font_size=34).to_edge(UP, buff=0.4)
            self.play(Write(title), run_time=1)

        self.play(LaggedStart(*[FadeIn(m, scale=0.8) for m in node_mobs.values()], lag_ratio=0.15))
        if edge_mobs:
            self.play(LaggedStart(*[Create(m) for m in edge_mobs.values()], lag_ratio=0.1), run_time=1.5)
        self.wait(0.3)

        for beat in spec.beats:
            if isinstance(beat, PacketTravel):
                self._packet_travel(beat, edge_mobs)
            elif isinstance(beat, Highlight):
                self.play(Indicate(node_mobs[beat.node], color=YELLOW))
            elif isinstance(beat, PulseChanged):
                self._pulse_changed(spec, node_mobs, edge_mobs)

        self.wait(1)

    def _packet_travel(self, beat: PacketTravel, edge_mobs: dict) -> None:
        arrow = edge_mobs[(beat.source, beat.target)][0]
        # travel a plain line, not the arrow itself — the tip's points distort the path
        path = Line(arrow.get_start(), arrow.get_end())
        packet = Dot(radius=0.1, color=YELLOW).move_to(path.get_start())
        mobs = [packet]
        if beat.label:
            tag = Text(beat.label, font_size=18, color=YELLOW)
            tag.add_updater(lambda m: m.next_to(packet, UP, buff=0.12))
            mobs.append(tag)
        self.add(*mobs)
        self.play(MoveAlongPath(packet, path), run_time=1.4)
        self.play(FadeOut(*mobs), run_time=0.3)

    def _pulse_changed(self, spec: SceneSpec, node_mobs: dict, edge_mobs: dict) -> None:
        changed = [node_mobs[n.id] for n in spec.nodes if n.changed]
        changed += [edge_mobs[(e.source, e.target)] for e in spec.edges if e.changed]
        if changed:
            self.play(*[Indicate(m, color=YELLOW, scale_factor=1.08) for m in changed])


def render_spec(spec: SceneSpec, out: Path | None = None, quality: str = "low_quality") -> Path:
    """Render a SceneSpec to MP4. Returns the output path."""
    with tempconfig({"quality": quality, "disable_caching": True}):
        scene = FlowScene(spec)
        scene.render()
        rendered = Path(scene.renderer.file_writer.movie_file_path)
    if out is None:
        return rendered
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(rendered, out)
    return out
