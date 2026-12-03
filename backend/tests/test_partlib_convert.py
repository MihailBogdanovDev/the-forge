import asyncio
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

from forge.partlib import convert as convert_mod
from forge.partlib.cache import PartlibCache
from forge.partlib.convert import ConvertError, convert_shape_to_glb, convert_step

build123d = pytest.importorskip("build123d")
from build123d import Box, Color, Compound, Cylinder, Pos, export_step  # noqa: E402


def read_glb(path: Path) -> dict:
    data = Path(path).read_bytes()
    magic, version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2
    clen, ctype = struct.unpack_from("<II", data, 12)
    assert ctype == 0x4E4F534A
    return json.loads(data[20 : 20 + clen])


def _node_matrix(n: dict) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], dtype=float).reshape(4, 4).T
    m = np.eye(4)
    if "scale" in n:
        m = np.diag([*n["scale"], 1.0]) @ m
    if "rotation" in n:
        x, y, z, w = n["rotation"]
        r = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ])
        m[:3, :3] = r @ m[:3, :3]
    if "translation" in n:
        m[:3, 3] = n["translation"]
    return m


def glb_bbox(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """World-space min/max of all POSITION data (node transforms applied)."""
    g = read_glb(path)
    pts: list[np.ndarray] = []

    def walk(idx: int, parent: np.ndarray) -> None:
        n = g["nodes"][idx]
        m = parent @ _node_matrix(n)
        if "mesh" in n:
            for prim in g["meshes"][n["mesh"]]["primitives"]:
                acc = g["accessors"][prim["attributes"]["POSITION"]]
                lo, hi = acc["min"], acc["max"]
                for cx in (lo[0], hi[0]):
                    for cy in (lo[1], hi[1]):
                        for cz in (lo[2], hi[2]):
                            pts.append((m @ np.array([cx, cy, cz, 1.0]))[:3])
        for c in n.get("children", []):
            walk(c, m)

    scene = g["scenes"][g.get("scene", 0)]
    for r in scene["nodes"]:
        walk(r, np.eye(4))
    arr = np.array(pts)
    return arr.min(axis=0), arr.max(axis=0)


def _write_step(tmp_path: Path, shape, name="part.step") -> Path:
    p = tmp_path / name
    export_step(shape, str(p))
    return p


@pytest.fixture
def box_step(tmp_path):
    b = Box(20, 10, 5)
    b.color = Color(1, 0, 0)
    return _write_step(tmp_path, b, "box.step")


@pytest.fixture
def two_colour_step(tmp_path):
    b = Box(20, 10, 5)
    b.color = Color(1, 0, 0)
    c = Pos(30, 0, 0) * Cylinder(3, 5)
    c.color = Color(0, 0, 1)
    comp = Compound(children=[b, c])
    return _write_step(tmp_path, comp, "two.step")


async def test_box_converts_to_glb_with_bbox_in_scene_frame(box_step, tmp_path):
    dst = tmp_path / "out" / "box.glb"
    res = await convert_step(box_step, dst)
    assert res.bbox_mm == pytest.approx([20, 5, 10], abs=1e-3)
    lo, hi = glb_bbox(dst)
    assert (hi - lo) == pytest.approx([20, 5, 10], abs=1e-2)
    assert (hi + lo) / 2 == pytest.approx([0, 0, 0], abs=1e-2)
    assert res.triangles >= 12


async def test_colours_survive(two_colour_step, tmp_path):
    dst = tmp_path / "two.glb"
    res = await convert_step(two_colour_step, dst)
    g = read_glb(dst)
    assert len(g["materials"]) >= 2
    # union: x spans -10 .. 33 (43), y(CAD)=10, z(CAD)=5 -> scene [43, 5, 10]
    assert res.bbox_mm == pytest.approx([43, 5, 10], abs=1e-3)
    lo, hi = glb_bbox(dst)
    assert (hi - lo) == pytest.approx([43, 5, 10], abs=1e-2)
    assert (hi + lo) / 2 == pytest.approx([0, 0, 0], abs=1e-2)


async def test_rotate_deg_applied(box_step, tmp_path):
    dst = tmp_path / "rot.glb"
    res = await convert_step(box_step, dst, rotate_deg=[0, 0, 90])  # CAD x<->y swap
    assert res.bbox_mm == pytest.approx([10, 5, 20], abs=1e-3)
    lo, hi = glb_bbox(dst)
    assert (hi - lo) == pytest.approx([10, 5, 20], abs=1e-2)


async def test_triangle_budget_coarsens(two_colour_step, tmp_path, monkeypatch):
    monkeypatch.setattr(convert_mod, "TRI_BUDGET", 50)
    res = await convert_step(two_colour_step, tmp_path / "small.glb")
    assert any("budget" in w or "coarsen" in w for w in res.warnings)
    assert any("exceeds budget" in w for w in res.warnings)  # cylinder can't get under 50 even coarsened


async def test_timeout_raises_convert_error(box_step, tmp_path, monkeypatch):
    monkeypatch.setattr(
        convert_mod, "_worker_cmd", lambda *a, **k: [sys.executable, "-c", "import time; time.sleep(30)"]
    )
    dst = tmp_path / "never.glb"
    with pytest.raises(ConvertError, match="timed out"):
        await convert_step(box_step, dst, timeout_s=0.5)
    assert not dst.exists()


async def test_worker_output_with_trailing_noise_is_parsed(box_step, tmp_path, monkeypatch):
    code = (
        "import sys\n"
        "sys.stdout.write('RWGltf_CafWriter skipped node B1,27 without geometry data\\r\\n')\n"
        "sys.stdout.write('@@FORGE_RESULT@@ {\"bbox_mm\": [1, 2, 3], \"triangles\": 7, \"warnings\": []}\\r\\n')\n"
        "sys.stdout.write('RWGltf_CafWriter skipped node B1,28 without geometry data\\r\\n')\n"
        "sys.stdout.write('\\r\\n')\n"
    )
    monkeypatch.setattr(convert_mod, "_worker_cmd", lambda *a, **k: [sys.executable, "-c", code])
    dst = tmp_path / "noisy.glb"
    # the fake worker writes no GLB, so only the parse step is exercised: expect "no GLB", not "bad output"
    with pytest.raises(ConvertError, match="no GLB"):
        await convert_step(box_step, dst)
    # and with a GLB present, the parsed result is returned
    code2 = code + "import re,sys\nopen(sys.argv[1],'wb').close()\n"
    monkeypatch.setattr(
        convert_mod,
        "_worker_cmd",
        lambda src, d, *a, **k: [sys.executable, "-c", code2, str(d)],
    )
    res = await convert_step(box_step, dst)
    assert res.bbox_mm == [1, 2, 3] and res.triangles == 7
    assert dst.exists()


async def test_worker_output_without_sentinel_raises(box_step, tmp_path, monkeypatch):
    code = "print('{\"bbox_mm\": [1, 2, 3], \"triangles\": 7}')"
    monkeypatch.setattr(convert_mod, "_worker_cmd", lambda *a, **k: [sys.executable, "-c", code])
    with pytest.raises(ConvertError, match="bad worker output"):
        await convert_step(box_step, tmp_path / "x.glb")


async def test_nonzero_exit_raises_convert_error(tmp_path):
    bad = tmp_path / "bad.step"
    bad.write_text("not a step file")
    with pytest.raises(ConvertError):
        await convert_step(bad, tmp_path / "bad.glb")


async def test_atomic_write_never_leaves_partial_file(box_step, tmp_path, monkeypatch):
    dst = tmp_path / "atomic.glb"
    dst.write_bytes(b"OLD")
    # failure keeps the old file and leaves no temp files
    monkeypatch.setattr(
        convert_mod, "_worker_cmd", lambda *a, **k: [sys.executable, "-c", "import sys; sys.exit(3)"]
    )
    with pytest.raises(ConvertError):
        await convert_step(box_step, dst)
    assert dst.read_bytes() == b"OLD"
    assert [p.name for p in tmp_path.glob("*.glb")] == ["atomic.glb"]
    assert not list(tmp_path.glob(".*tmp*"))
    monkeypatch.undo()
    # success replaces it with a complete GLB and leaves no temp files
    await convert_step(box_step, dst)
    assert dst.read_bytes()[:4] == b"glTF"
    assert not list(tmp_path.glob(".*tmp*"))


def test_cache_write_atomic_and_layout(tmp_path):
    c = PartlibCache(tmp_path / "pl")
    assert c.glb("kicad", "a") == tmp_path / "pl" / "glb" / "kicad" / "a.glb"
    assert c.url("kicad", "a") == "/partlib/glb/kicad/a.glb"
    assert c.user_dir == tmp_path / "pl" / "user"
    p = c.raw("vendor", "k")
    c.write_atomic(p, b"x")
    c.write_atomic(p, b"yz")
    assert p.read_bytes() == b"yz"
    assert [f.name for f in p.parent.iterdir()] == ["k.step"]


def test_convert_shape_to_glb_in_process(tmp_path):
    b = Box(20, 10, 5)
    b.color = Color(1, 0, 0)
    c = Pos(30, 0, 0) * Cylinder(3, 5)
    c.color = Color(0, 0, 1)
    comp = Compound(children=[b, c])
    dst = tmp_path / "own.glb"
    res = convert_shape_to_glb(comp, dst)
    assert res.bbox_mm == pytest.approx([43, 5, 10], abs=1e-3)
    assert len(read_glb(dst)["materials"]) >= 2
    lo, hi = glb_bbox(dst)
    assert (hi - lo) == pytest.approx([43, 5, 10], abs=1e-2)
