"""Deterministic parametric enclosure (base + lid) used when the AI-written script fails twice.

`template_script(spec)` returns build123d source that passes `validate_script` and returns
{"base": Part, "lid": Part} in the CAD frame described by `cad.brief`.
"""
from __future__ import annotations

from ..models import EnclosureSpec, Scene
from .brief import cad_geometry

_LIP_H = 3.0
_STANDOFF_D = 6.0

_BODY = '''
def _tool(c):
    # One subtract tool per cutout, straddling the wall on the named face.
    x, y, z, face, shape, a, b = c
    t = WALL * 4
    axis = face[1]
    if shape == "circle":
        rot = {"X": (0, 90, 0), "Y": (90, 0, 0), "Z": (0, 0, 0)}[axis]
        with Locations((x, y, z)):
            Cylinder(a / 2, t, rotation=rot, mode=Mode.SUBTRACT)
    else:
        size = {"X": (t, a, b), "Y": (a, t, b), "Z": (a, b, t)}[axis]
        with Locations((x, y, z)):
            Box(*size, mode=Mode.SUBTRACT)


def build():
    with BuildPart() as base:
        Box(W, D, BASE_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, WALL)):
            Box(W - 2 * WALL, D - 2 * WALL, BASE_H, align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT)
        for (sx, sy, sh, hd) in STANDOFFS:
            with Locations((sx, sy, WALL)):
                Cylinder(STANDOFF_D / 2, sh, align=(Align.CENTER, Align.CENTER, Align.MIN))
            with Locations((sx, sy, WALL + 1.0)):
                Cylinder(hd / 2, sh, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        for c in CUTOUTS:
            _tool(c)
    with BuildPart() as lid:
        with Locations((0, 0, BASE_H)):
            Box(W, D, LID_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Lip: a thin ring hanging below the lid that nests inside the base opening.
        with Locations((0, 0, BASE_H - LIP_H)):
            Box(W - 2 * WALL - 0.6, D - 2 * WALL - 0.6, LIP_H,
                align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, BASE_H - LIP_H)):
            Box(W - 2 * WALL - 0.6 - 3.2, D - 2 * WALL - 0.6 - 3.2, LIP_H,
                align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        for c in CUTOUTS:
            _tool(c)
    return {"base": base.part, "lid": lid.part}
'''


def template_script(spec: EnclosureSpec) -> str:
    g = cad_geometry(spec)
    standoffs = [tuple(s) for s in g.standoffs]
    cutouts = [(*c.center, c.face, c.shape, c.a, c.b) for c in g.cutouts]
    lines = [
        "from build123d import *",
        "import math",
        "",
        "# Parametric enclosure template (base + lid). CAD frame: Z up, box centred on X/Y, bottom at z=0.",
        f"W, D, H = {g.w}, {g.d}, {g.h}   # outer X, Y, Z",
        f"WALL = {g.wall}",
        f"LID_H = {g.lid_h}",
        "BASE_H = H - LID_H",
        f"LIP_H = {_LIP_H}",
        f"STANDOFF_D = {_STANDOFF_D}",
        "# (x, y, height, pilot hole diameter)",
        f"STANDOFFS = {standoffs!r}",
        "# (x, y, z, face, shape, a, b): a is the width (or circle diameter), b the height",
        f"CUTOUTS = {cutouts!r}",
        _BODY,
    ]
    return "\n".join(lines)


def derive_spec(scene: Scene, margin: float = 6.0, wall: float = 2.0, lid_h: float = 8.0) -> EnclosureSpec:
    """An enclosure sized around the parts' bench extents (v1 scenes without an enclosure spec)."""
    inside = [p for p in scene.parts if not p.is_context] or scene.parts
    if not inside:
        return EnclosureSpec(center_mm=[0.0, 0.0, 0.0], outer_mm=[100.0, 50.0, 80.0])
    xs = [p.position_mm[0] + s * p.size_mm[0] / 2 for p in inside for s in (-1, 1)]
    zs = [p.position_mm[2] + s * p.size_mm[2] / 2 for p in inside for s in (-1, 1)]
    w = min(max(xs) - min(xs), 140.0) + 2 * (wall + margin)
    d = min(max(zs) - min(zs), 100.0) + 2 * (wall + margin)
    h = min(max(p.size_mm[1] for p in inside) + wall + 4.0, 60.0) + lid_h
    return EnclosureSpec(
        center_mm=[0.0, 0.0, 0.0], outer_mm=[round(w, 1), round(h, 1), round(d, 1)],
        wall_mm=wall, lid_height_mm=lid_h,
    )
