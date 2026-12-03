import json
from pathlib import Path

from forge.models import (
    STAGES, Asset, Project, Scene, ScenePart, SceneAssets, new_project,
)
from forge.nodes.models import fitted_scene


def _part(pid: str, size: list[float]) -> ScenePart:
    return ScenePart(id=pid, label=pid, size_mm=size, position_mm=[0, 0, 0])


def test_stage_order_has_models_between_scene_and_cad():
    i = STAGES.index("models")
    assert STAGES[i - 1] == "scene" and STAGES[i + 1] == "cad"
    assert "models" in new_project("x", mock=True).stages


def test_fitted_scene_replaces_size_with_bbox_only_for_resolved_parts():
    scene = Scene(parts=[_part("a", [10, 10, 10]), _part("b", [20, 20, 20]), _part("c", [5, 5, 5])])
    assets = SceneAssets(parts={
        "a": Asset(tier="kicad", key="k", glb_url="/partlib/glb/kicad/k.glb", bbox_mm=[1.0, 2.0, 3.0]),
        "b": Asset(tier="procedural", key="b", glb_url=None, bbox_mm=[9.0, 9.0, 9.0]),
    })
    out = fitted_scene(scene, assets)
    sizes = {p.id: p.size_mm for p in out.parts}
    assert sizes == {"a": [1.0, 2.0, 3.0], "b": [20, 20, 20], "c": [5, 5, 5]}
    assert scene.parts[0].size_mm == [10, 10, 10]  # input untouched
    assert fitted_scene(scene, None) == scene


def test_old_project_without_models_output_loads():
    p = new_project("x", mock=True)
    data = p.model_dump(mode="json")
    data.pop("models", None)
    data["stages"].pop("models", None)
    loaded = Project.model_validate(data)
    assert loaded.models is None


def test_scene_part_accepts_cad_hint():
    base = {"id": "led", "label": "LED", "size_mm": [5, 8, 5], "position_mm": [0, 0, 0]}
    assert ScenePart.model_validate({**base, "cad": "kicad:LED_THT/LED_D5.0mm"}).cad == "kicad:LED_THT/LED_D5.0mm"
    assert _part("x", [1, 1, 1]).cad is None
    fx = Path(__file__).parent.parent / "forge" / "fixtures" / "plant_waterer" / "scene.json"
    scene = Scene.model_validate(json.loads(fx.read_text(encoding="utf-8")))
    hints = {q.id: q.cad for q in scene.parts if q.cad}
    assert hints["esp32"] == "catalog:esp32_devkitc_v4"
    assert hints["pump"] == "catalog:pump_mini_dc"


def test_scene_part_legacy_dict_cad_hint():
    base = {"id": "led", "label": "LED", "size_mm": [5, 8, 5], "position_mm": [0, 0, 0]}
    def cad(v):
        return ScenePart.model_validate({**base, "cad": v}).cad
    assert cad({"kicad": "LED_THT/LED_D5.0mm"}) == "kicad:LED_THT/LED_D5.0mm"
    assert cad({"mpn": "BH1750", "kicad": "A/B", "catalog_key": "k"}) == "catalog:k"
    assert cad({"mpn": "BH1750", "kicad": "A/B"}) == "kicad:A/B"
    assert cad({"mpn": "BH1750"}) == "mpn:BH1750"
    assert cad({}) is None and cad(None) is None
    assert cad("BH1750") == "BH1750"


def test_scene_schema_has_flat_cad_field():
    schema = Scene.model_json_schema()
    assert "CadHint" not in json.dumps(schema)
    cad = schema["$defs"]["ScenePart"]["properties"]["cad"]
    assert {t["type"] for t in cad["anyOf"]} == {"string", "null"} and len(cad["anyOf"]) == 2
