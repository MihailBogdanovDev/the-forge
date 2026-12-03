import json
import struct
from pathlib import Path

import pytest

from forge.cad.runner import cad_available, run_cad
from forge.cad.template import derive_spec, template_script
from forge.cad.validate import validate_script
from forge.llm import MockLLM
from forge.models import Cutout, EnclosureSpec, Scene, ScenePart, Standoff, new_project
from forge.runner import run_project
from forge.store import Store

FIX = Path(__file__).resolve().parent.parent / "forge" / "fixtures" / "plant_waterer"
needs_cad = pytest.mark.skipif(not cad_available(), reason="build123d not installed")


def stl_bounds(path: Path):
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    pts = []
    for i in range(n):
        vals = struct.unpack("<12fH", data[84 + 50 * i: 84 + 50 * (i + 1)])
        pts += [vals[3:6], vals[6:9], vals[9:12]]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    return lo, hi


def spec():
    return EnclosureSpec(
        center_mm=[0, 0, 0], outer_mm=[100, 60, 80], standoffs=[Standoff(position_mm=[20, 10])],
        cutouts=[Cutout(name="USB-C", face="-x", center_mm=[0, -10], size_mm=[10, 5]),
                 Cutout(name="tube", face="+z", center_mm=[10, 0], size_mm=[8, 8], shape="circle"),
                 Cutout(name="vent", face="+y", center_mm=[0, 0], size_mm=[20, 10])],
    )


@needs_cad
async def test_template_script_valid_and_builds(tmp_path):
    script = template_script(spec())
    assert validate_script(script) == []
    res = await run_cad(script, tmp_path)
    assert res.ok, res.error
    for n in ("enclosure.stl", "enclosure.glb", "lid.stl", "lid.glb"):
        assert (tmp_path / n).stat().st_size > 500, n
    assert res.lid_stl_path and res.lid_glb_path
    lo, hi = stl_bounds(tmp_path / "enclosure.stl")
    assert [round(v) for v in lo] == [-50, -40, 0] and [round(v) for v in hi] == [50, 40, 52]


@needs_cad
async def test_single_part_script_still_works(tmp_path):
    res = await run_cad("from build123d import *\ndef build():\n    return Box(10, 10, 10)\n", tmp_path)
    assert res.ok and res.lid_stl_path is None and not (tmp_path / "lid.stl").exists()


def test_derive_spec_from_v1_parts():
    scene = Scene(parts=[ScenePart(id="a", label="a", size_mm=[50, 10, 30], position_mm=[0, 5, 0])])
    s = derive_spec(scene)
    assert s.outer_mm[0] > 50 and s.outer_mm[2] > 30
    assert validate_script(template_script(s)) == []


class BadCadLLM(MockLLM):
    calls = 0

    async def structured(self, *, stage, schema, **kw):
        if stage == "cad":
            BadCadLLM.calls += 1
            return schema(part_name="bad", description="bad", script="import os\ndef build():\n    return None\n")
        return await super().structured(stage=stage, schema=schema, **kw)


@needs_cad
async def test_cad_falls_back_to_template(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")
    BadCadLLM.calls = 0
    store = Store(tmp_path)
    project = new_project("plant waterer", mock=True)
    store.save(project)

    async def emit(_):
        pass

    p = await run_project(project, llm=BadCadLLM(), store=store, emit_event=emit)
    assert BadCadLLM.calls == 2
    assert p.cad.fallback is True
    assert p.cad.stl_url.endswith("enclosure.stl") and p.cad.glb_url.endswith("enclosure.glb")
    assert p.cad.lid_stl_url.endswith("lid.stl") and p.cad.lid_glb_url.endswith("lid.glb")
    assert p.stages["cad"].state == "done" and "template" in p.stages["cad"].message
    assert p.cad.error is None
    for n in ("enclosure.stl", "enclosure.glb", "lid.stl", "lid.glb"):
        assert (store.cad_dir(p.id) / n).is_file()
    from forge.logbus import read_log
    assert any(e.level == "warn" and "template" in e.msg for e in read_log(store, p.id))


@needs_cad
async def test_fixture_cad_script_matches_scene_spec(tmp_path):
    cad = json.loads((FIX / "cad.json").read_text(encoding="utf-8"))
    scene = Scene.model_validate(json.loads((FIX / "scene.json").read_text(encoding="utf-8")))
    assert validate_script(cad["script"]) == []
    res = await run_cad(cad["script"], tmp_path)
    assert res.ok, res.error
    W, H, D = scene.enclosure.outer_mm
    lo, hi = stl_bounds(tmp_path / "enclosure.stl")
    base_h = H - scene.enclosure.lid_height_mm
    assert [round(v, 1) for v in lo] == [-W / 2, -D / 2, 0]
    assert [round(v, 1) for v in hi] == [W / 2, D / 2, base_h]
    llo, lhi = stl_bounds(tmp_path / "lid.stl")
    assert round(lhi[2], 1) == H and round(llo[0], 1) == -W / 2 and round(lhi[1], 1) == D / 2
