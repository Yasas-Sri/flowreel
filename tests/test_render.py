import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from flowreel.ir import SceneSpec
from flowreel.render.renderer import build_edge, build_node

DEMO = Path(__file__).parent.parent / "examples" / "demo_scene.json"


def test_demo_spec_validates_and_builds():
    spec = SceneSpec.model_validate_json(DEMO.read_text())
    node_mobs = {n.id: build_node(n) for n in spec.nodes}
    for e in spec.edges:
        build_edge(e, node_mobs)


def test_bad_refs_rejected():
    spec = json.loads(DEMO.read_text())
    spec["edges"][0]["target"] = "nope"
    with pytest.raises(ValidationError):
        SceneSpec.model_validate(spec)
