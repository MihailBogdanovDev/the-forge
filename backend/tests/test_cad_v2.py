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


def glb_world_bounds(path: Path):
    """World-space (min, max) of all POSITION vertices in a GLB, applying node transforms."""
    import numpy as np

    data = path.read_bytes()
    jlen, _ = struct.unpack("<II", data[12:20])
    gltf = json.loads(data[20:20 + jlen])
    boff = 20 + jlen
    blen, _ = struct.unpack("<II", data[boff:boff + 8])
    blob = data[boff + 8: boff + 8 + blen]
    ctype = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}

    def positions(acc_idx):
        acc = gltf["accessors"][acc_idx]
        view = gltf["bufferViews"][acc["bufferView"]]
        off = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride") or 12
        out = np.empty((acc["count"], 3), dtype=np.float64)
        for i in range(acc["count"]):
            out[i] = np.frombuffer(blob, dtype=ctype[acc["componentType"]], count=3, offset=off + i * stride)
        return out

    def local(node):
        if "matrix" in node:
            return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
        t = np.array(node.get("translation", [0, 0, 0]), dtype=np.float64)
        x, y, z, w = node.get("rotation", [0, 0, 0, 1])
        r = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ])
        s = np.array(node.get("scale", [1, 1, 1]), dtype=np.float64)
        m = np.eye(4)
        m[:3, :3] = r * s
        m[:3, 3] = t
        return m

    chunks = []

    def walk(idx, parent):
        node = gltf["nodes"][idx]
        m = parent @ local(node)
        if "mesh" in node:
            for prim in gltf["meshes"][node["mesh"]]["primitives"]:
                p = positions(prim["attributes"]["POSITION"])
                chunks.append(p @ m[:3, :3].T + m[:3, 3])
        for c in node.get("children", []):
            walk(c, m)

    scene = gltf["scenes"][gltf.get("scene", 0)]
    for root in scene["nodes"]:
        walk(root, np.eye(4))
    pts = np.vstack(chunks)
    return pts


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
async def test_glb_is_y_up_floor_at_zero(tmp_path):
    # export_gltf already converts Z-up -> Y-up; the harness must not rotate again.
    script = (
        "from build123d import *\n"
        "def build():\n"
        "    with BuildPart() as p:\n"
        "        Box(60, 130, 12, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
        "        with Locations((0, 50, 12)):\n"
        "            Box(10, 10, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))\n"
        "    return p.part\n"
    )
    res = await run_cad(script, tmp_path)
    assert res.ok, res.error
    pts = glb_world_bounds(tmp_path / "enclosure.glb")
    size = pts.max(axis=0) - pts.min(axis=0)
    assert abs(size[0] - 0.06) < 1e-3
    assert abs(size[1] - 0.042) < 1e-3
    assert abs(size[2] - 0.13) < 1e-3
    assert abs(pts[:, 1].min()) < 1e-3
    assert pts[pts[:, 1] > 0.02][:, 2].mean() < 0  # CAD +y -> scene -z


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
