import json
from pathlib import Path

import pytest

from forge.nodes.scene import validate_scene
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
    assert {p.id for p in scene.parts if not p.is_context} <= ids  # context props are not in the design/BOM
    wires = {(w.from_part, w.from_pin, w.to_part, w.to_pin) for w in scene.wires}
    conns = {(c.from_component, c.from_pin, c.to_component, c.to_pin) for c in design.connections}
    assert wires == conns
    bom = {i.component_id for i in load("source_parts").items}
    assert not ({p.id for p in scene.parts if p.is_context} & (ids | bom))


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


def test_fixture_scene_valid():
    scene = load("scene")
    assert validate_scene(scene) == scene  # already consistent: clamping changes nothing
    enc = scene.enclosure
    assert enc and enc.outer_mm == [140, 70, 95] and enc.standoffs
    assert {c.face for c in enc.cutouts} >= {"-x", "-z"} and len(enc.cutouts) >= 3
    ids = {p.id for p in scene.parts}
    for p in scene.parts:
        assert p.assembled_position_mm and p.assembled_rotation_deg is not None, p.id
        assert p.model != "generic_box", p.id
    contexts = {p.model for p in scene.parts if p.is_context}
    assert contexts == {"plant_pot", "water_tank"}
    assert any(p.model == "soil_sensor_capacitive" and p.mount == "external" for p in scene.parts)
    assert next(p for p in scene.parts if p.id == "pump").model == "pump_submersible"
    # every guide assembly_parts id exists in the scene, and each part is installed once
    installed = [i for s in load("guide").steps for i in s.assembly_parts]
    assert installed and set(installed) <= ids and len(installed) == len(set(installed))
    assert not any(next(p for p in scene.parts if p.id == i).is_context for i in installed)


def test_fixture_external_parts_sit_in_their_props():
    scene = load("scene")
    by_id = {p.id: p for p in scene.parts}

    def inside(a, b):
        return all(abs(a.assembled_position_mm[i] - b.assembled_position_mm[i]) <= b.size_mm[i] / 2 for i in (0, 2))

    assert inside(by_id["soil_sensor_1"], by_id["plant_pot_1"])
    assert inside(by_id["soil_sensor_2"], by_id["plant_pot_2"])
    assert inside(by_id["pump"], by_id["water_tank"]) and inside(by_id["float_switch"], by_id["water_tank"])


def test_part_model_keys_all_described():
    from forge.models import PART_MODEL_KEYS
    from forge.prompts import PART_MODEL_DOCS, SYSTEM_SCENE

    assert set(PART_MODEL_DOCS) == set(PART_MODEL_KEYS) and len(PART_MODEL_KEYS) == 38
    assert all(f"- {k}:" in SYSTEM_SCENE for k in PART_MODEL_KEYS)
