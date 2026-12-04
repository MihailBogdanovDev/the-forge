import json
from pathlib import Path

from forge.cad.brief import enclosure_brief
from forge.models import Cutout, EnclosureSpec, Scene, ScenePart, Standoff
from forge.nodes.scene import half_extents, validate_scene

FIX = Path(__file__).resolve().parent.parent / "forge" / "fixtures" / "plant_waterer"


def enc(**kw):
    base = dict(center_mm=[0, 0, 0], outer_mm=[100, 60, 80], wall_mm=2, lid_height_mm=8)
    base.update(kw)
    return EnclosureSpec(**base)


def part(id, size, pos, apos=None, **kw):
    return ScenePart(id=id, label=id, size_mm=size, position_mm=pos, assembled_position_mm=apos or pos, **kw)


def inside(p, e):
    x, y, z = p.assembled_position_mm
    sx, sy, sz = p.size_mm
    W, H, D = e.outer_mm
    return (abs(x) + sx / 2 <= W / 2 - e.wall_mm + 1e-6 and abs(z) + sz / 2 <= D / 2 - e.wall_mm + 1e-6
            and y - sy / 2 >= e.wall_mm - 1e-6 and y + sy / 2 <= H - e.lid_height_mm + 1e-6)


def overlaps(a, b):
    for i in range(3):
        if min(a.assembled_position_mm[i] + a.size_mm[i] / 2, b.assembled_position_mm[i] + b.size_mm[i] / 2) \
                - max(a.assembled_position_mm[i] - a.size_mm[i] / 2, b.assembled_position_mm[i] - b.size_mm[i] / 2) <= 0.01:
            return False
    return True


def test_validate_scene_clamps_into_enclosure():
    e = enc()
    scene = Scene(parts=[
        part("far", [20, 10, 20], [300, 5, 0], [200, 90, -150]),             # way outside, above the lid
        part("a", [30, 10, 30], [160, 5, 0], [0, 7, 0]),
        part("b", [30, 10, 30], [220, 5, 0], [5, 7, 3]),                      # overlaps a
        part("probe", [10, 40, 10], [260, 20, 0], [-20, 20, -120], mount="external"),  # outside
    ], enclosure=e)
    out = validate_scene(scene)
    ins = [p for p in out.parts if p.mount == "enclosure"]
    for p in ins:
        assert inside(p, e), (p.id, p.assembled_position_mm)
    for i, p in enumerate(ins):
        for q in ins[i + 1:]:
            assert not overlaps(p, q), (p.id, q.id)
    # bench layout: x >= enclosure max x + 60 for every moving part
    for p in out.parts:
        assert p.position_mm[0] - p.size_mm[0] / 2 >= 50 + 60 - 1e-6, p.id
    assert out.parts[0].assembled_position_mm != [200, 90, -150]
    assert scene.parts[0].assembled_position_mm == [200, 90, -150]  # pure: input untouched


def test_validate_scene_is_idempotent():
    e = enc()
    scene = Scene(parts=[part("a", [30, 10, 30], [10, 5, 0], [400, 7, 0]),
                         part("b", [30, 10, 30], [10, 5, 0], [0, 7, 0])], enclosure=e)
    once = validate_scene(scene)
    assert validate_scene(once) == once


def test_validate_scene_v1_passthrough():
    scene = Scene(parts=[ScenePart(id="a", label="a", size_mm=[10, 10, 10], position_mm=[500, 5, 500]),
                         ScenePart(id="b", label="b", size_mm=[10, 10, 10], position_mm=[500, 5, 500])])
    assert validate_scene(scene) == scene
    assert scene.parts[0].assembled_position_mm is None


def test_validate_scene_rotation_aware():
    assert half_extents([40, 10, 20], [0, 90, 0]) == [10.0, 5.0, 20.0]
    assert half_extents([40, 10, 20], [0, 0, 0]) == [20.0, 5.0, 10.0]


def test_enclosure_brief_cad_frame():
    e = enc(center_mm=[100, 0, 50], standoffs=[Standoff(position_mm=[110, 70])],
            cutouts=[Cutout(name="USB-C", face="+z", center_mm=[5, -10], size_mm=[12, 6])])
    brief = enclosure_brief(Scene(parts=[], enclosure=e))
    assert "face -Y" in brief and "+z" not in brief.split("Cutouts")[1]
    # +z face at scene u=5, v=-10: CAD x=5, y=-40 (face at scene z = +40), z = 30 - 10 = 20
    assert "centre (x=5.0, y=-40.0, z=20.0)" in brief
    # standoff at scene [110, 70] with the centre at [100, 50] -> CAD (10, -20)
    assert "centre (x=10.0, y=-20.0)" in brief
    assert enclosure_brief(Scene(parts=[])) == ""


async def test_guide_drops_unknown_assembly_parts(tmp_path):
    from forge.llm import MockLLM
    from forge.models import Guide, Inventory
    from forge.nodes import NodeCtx, guide
    from forge.store import Store

    class G(MockLLM):
        async def structured(self, *, stage, schema, **kw):
            return Guide.model_validate({"steps": [{"n": 1, "title": "t", "summary": "s",
                                                     "assembly_parts": ["a", "ghost"]}]})

    async def emit(*_):
        pass

    ctx = NodeCtx(llm=G(), store=Store(tmp_path), project_id="x", inventory=Inventory(), emit=emit)
    scene = Scene(parts=[part("a", [10, 10, 10], [0, 5, 0])])
    out = await guide.run({"scene": scene, "prompt": "p"}, ctx)
    assert out["guide"].steps[0].assembly_parts == ["a"]


# ---- sanitising and truncation retry -------------------------------------------
import pytest  # noqa: E402

from forge.llm import StageError  # noqa: E402
from forge.models import Design  # noqa: E402
from forge.nodes import scene as scene_node  # noqa: E402
from forge.nodes.scene import sanitize_cad_hints  # noqa: E402


def test_sanitize_cad_hints():
    leaked = "catalog:xiao_esp32c3','assembled_position_mm':null,"
    s = Scene(parts=[
        part("a", [10, 5, 10], [0, 5, 0], cad=leaked),
        part("b", [10, 5, 10], [20, 5, 0], cad="KiCad:Module/ESP32-WROOM-32"),
        part("c", [10, 5, 10], [40, 5, 0], cad="{garbage"),
        part("d", [10, 5, 10], [60, 5, 0], cad="no prefix here"),
        part("e", [10, 5, 10], [80, 5, 0]),
    ])
    out = sanitize_cad_hints(s)
    assert [p.cad for p in out.parts] == ["catalog:xiao_esp32c3", "KiCad:Module/ESP32-WROOM-32", None, None, None]


class _Seq:
    def __init__(self, *scenes):
        self.scenes, self.calls = list(scenes), 0

    async def structured(self, **kw):
        self.calls += 1
        return self.scenes.pop(0)


class _Ctx:
    def __init__(self, llm):
        from forge.models import Inventory
        self.llm, self.inventory = llm, Inventory()


def _fx():
    design = Design.model_validate(json.loads((FIX / "design.json").read_text(encoding="utf-8")))
    scene = Scene.model_validate(json.loads((FIX / "scene.json").read_text(encoding="utf-8")))
    return design, scene


async def test_scene_node_retries_truncated_scene():
    design, good = _fx()
    bad = Scene(parts=good.parts[:1])
    llm = _Seq(bad, good)
    out = await scene_node.run({"design": design, "prompt": "x"}, _Ctx(llm))
    assert llm.calls == 2 and len(out["scene"].parts) == len(good.parts)


async def test_scene_node_fails_after_second_bad_scene():
    design, good = _fx()
    bad = Scene(parts=good.parts[:1])
    llm = _Seq(bad, bad)
    with pytest.raises(StageError, match="truncated"):
        await scene_node.run({"design": design, "prompt": "x"}, _Ctx(llm))
    assert llm.calls == 2


def test_scene_problem_wires_and_enclosure():
    design, good = _fx()
    assert scene_node.scene_problem(good, design) is None
    assert "no wires" in scene_node.scene_problem(good.model_copy(update={"wires": []}), design)
    if scene_node._wants_enclosure(design):
        assert "enclosure" in scene_node.scene_problem(good.model_copy(update={"enclosure": None}), design)
