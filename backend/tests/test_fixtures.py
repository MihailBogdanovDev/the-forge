import json
from pathlib import Path

import pytest

from forge.models import (
    Assessment, Bom, Brief, CadDraft, Design, Guide, Learning, PriorArt, Scene,
)

FIX = Path(__file__).resolve().parent.parent / "forge" / "fixtures" / "plant_waterer"
SCHEMAS = {
    "intake": Brief, "research": PriorArt, "design": Design, "source_parts": Bom,
    "learn": Learning, "scene": Scene, "cad": CadDraft, "assess": Assessment, "guide": Guide,
}


def load(stage):
    return SCHEMAS[stage].model_validate(json.loads((FIX / f"{stage}.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("stage", list(SCHEMAS))
def test_each_fixture_validates(stage):
    load(stage)


def test_scene_wires_reference_existing_parts_and_pins():
    scene = load("scene")
    pins = {p.id: {pin.name for pin in p.pins} for p in scene.parts}
    assert scene.wires
    for w in scene.wires:
        assert w.from_part in pins and w.to_part in pins
        assert w.from_pin in pins[w.from_part], (w.from_part, w.from_pin)
        assert w.to_pin in pins[w.to_part], (w.to_part, w.to_pin)


def test_scene_matches_design_connections():
    scene, design = load("scene"), load("design")
    ids = {c.id for c in design.components}
    assert {p.id for p in scene.parts} <= ids
    wires = {(w.from_part, w.from_pin, w.to_part, w.to_pin) for w in scene.wires}
    conns = {(c.from_component, c.from_pin, c.to_component, c.to_pin) for c in design.connections}
    assert wires == conns
    for p in scene.parts:
        assert -100 <= p.position_mm[0] <= 100 and -75 <= p.position_mm[2] <= 75


def test_design_connections_reference_components():
    design = load("design")
    ids = {c.id for c in design.components}
    for c in design.connections:
        assert c.from_component in ids and c.to_component in ids


def test_bom_matches_design():
    design, bom = load("design"), load("source_parts")
    assert {c.id for c in design.components} == {i.component_id for i in bom.items}
    expected = round(sum((i.unit_price or 0) * i.qty for i in bom.items), 2)
    assert bom.total_estimate == expected
    assert "Sample prices" in bom.disclaimer


def test_guide_parts_used_exist_in_design():
    design, guide = load("design"), load("guide")
    ids = {c.id for c in design.components}
    assert 8 <= len(guide.steps) <= 10
    for s in guide.steps:
        assert s.checkpoint
        assert set(s.parts_used) <= ids, s.parts_used


def test_content_minimums():
    assert len(load("research").items) >= 5
    topics = load("learn").topics
    assert len(topics) >= 4 and all(len(t.resources) >= 2 for t in topics)
