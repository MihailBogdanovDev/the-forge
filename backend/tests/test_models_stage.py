import json
from pathlib import Path

from forge.models import (
    STAGES, Asset, CadHint, Project, Scene, ScenePart, SceneAssets, new_project,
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
    p = ScenePart.model_validate({
        "id": "led", "label": "LED", "size_mm": [5, 8, 5], "position_mm": [0, 0, 0],
        "cad": {"kicad": "LED_THT/LED_D5.0mm"},
    })
    assert p.cad == CadHint(kicad="LED_THT/LED_D5.0mm")
    assert p.cad.mpn is None and _part("x", [1, 1, 1]).cad is None
    fx = Path(__file__).parent.parent / "forge" / "fixtures" / "plant_waterer" / "scene.json"
    scene = Scene.model_validate(json.loads(fx.read_text(encoding="utf-8")))
    hints = {q.id: q.cad for q in scene.parts if q.cad}
    assert hints["esp32"].catalog_key == "esp32_devkitc_v4"
    assert hints["pump"].catalog_key == "pump_mini_dc"
