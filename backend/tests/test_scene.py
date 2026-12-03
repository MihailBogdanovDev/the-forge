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
