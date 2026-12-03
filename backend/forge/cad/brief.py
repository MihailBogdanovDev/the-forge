"""Scene -> CAD frame conversion for the enclosure.

Scene frame: mm, Y up, y=0 is the bench. CAD frame: build123d, Z up. The harness rotates the GLB by
Axis.X -90, so CAD (x, y, z) <-> scene (x, z, -y), relative to enclosure.center_mm. All conversion happens
here, in Python; the LLM only ever sees finished CAD-frame numbers.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import EnclosureSpec, Scene

# scene face -> CAD face
FACE_TO_CAD = {"+x": "+X", "-x": "-X", "+z": "-Y", "-z": "+Y", "+y": "+Z", "-y": "-Z"}


def _r(v: float) -> float:
    return round(float(v), 2)


@dataclass
class CadCutout:
    name: str
    face: str                    # CAD face: +X -X +Y -Y +Z -Z
    shape: str                   # rect | circle
    center: tuple[float, float, float]   # CAD absolute, z up from the base bottom
    a: float                     # rect: width along the first in-face CAD axis (Y for +-X faces, else X)
    b: float                     # rect: height along the second in-face CAD axis (Z for side faces, else Y)


@dataclass
class CadGeometry:
    w: float                     # outer X
    d: float                     # outer Y
    h: float                     # outer Z (base + lid)
    wall: float
    lid_h: float
    standoffs: list[tuple[float, float, float, float]] = field(default_factory=list)  # x, y, height, hole d
    cutouts: list[CadCutout] = field(default_factory=list)

    @property
    def base_h(self) -> float:
        return _r(self.h - self.lid_h)


def to_cad_point(spec: EnclosureSpec, x: float, y: float, z: float) -> tuple[float, float, float]:
    """Scene point -> CAD point (origin: base bottom-centre; CAD Z up)."""
    cx, _, cz = (list(spec.center_mm) + [0.0, 0.0, 0.0])[:3]
    return _r(x - cx), _r(-(z - cz)), _r(y)


def cad_geometry(spec: EnclosureSpec) -> CadGeometry:
    W, H, D = (float(v) for v in spec.outer_mm)
    g = CadGeometry(w=_r(W), d=_r(D), h=_r(H), wall=_r(spec.wall_mm), lid_h=_r(spec.lid_height_mm))
    cx, _, cz = (list(spec.center_mm) + [0.0, 0.0, 0.0])[:3]
    for s in spec.standoffs:
        x, z = s.position_mm[0], s.position_mm[1]
        g.standoffs.append((_r(x - cx), _r(-(z - cz)), _r(s.height_mm), _r(s.hole_d_mm)))
    for c in spec.cutouts:
        u, v = c.center_mm[0], c.center_mm[1]
        w = float(c.size_mm[0])
        h = float(c.size_mm[1]) if len(c.size_mm) > 1 else w
        # Face axes (scene frame): +-x faces: u = scene z, v = scene y; +-z faces: u = scene x, v = scene y;
        # +-y faces: u = scene x, v = scene z. u, v are measured from the face centre (mid-height for side
        # faces). CAD point = (dx, -dz, y) with dx, dz relative to the enclosure centre.
        if c.face in ("+x", "-x"):
            center = (_r(W / 2 if c.face == "+x" else -W / 2), _r(-u), _r(H / 2 + v))
        elif c.face in ("+z", "-z"):
            center = (_r(u), _r(-D / 2 if c.face == "+z" else D / 2), _r(H / 2 + v))
        else:
            center = (_r(u), _r(-v), _r(H if c.face == "+y" else 0.0))
        g.cutouts.append(CadCutout(c.name, FACE_TO_CAD[c.face], c.shape, center, _r(w), _r(h)))
    return g


def enclosure_brief(scene: Scene) -> str:
    """Plain-text CAD-frame brief of the enclosure for the cad prompt. Empty if the scene has none."""
    spec = scene.enclosure
    if spec is None:
        return ""
    g = cad_geometry(spec)
    L: list[str] = []
    L.append("CAD frame: build123d, millimetres, Z up. The box is centred on X and Y (origin at the middle of the "
             "footprint) and its bottom is at z=0. Faces are named in the CAD frame: +X/-X are the short sides "
             "(width), +Y/-Y the long sides (depth), +Z is the lid top, -Z the floor. All numbers below are final: "
             "do not convert or re-derive them.")
    L.append(f"Outer box: X {g.w} (width) x Y {g.d} (depth) x Z {g.h} (height, base + lid). "
             f"x in [{_r(-g.w / 2)}, {_r(g.w / 2)}], y in [{_r(-g.d / 2)}, {_r(g.d / 2)}], z in [0, {g.h}].")
    L.append(f"Wall thickness: {g.wall}. Floor thickness: {g.wall}. Open-top base: z from 0 to {g.base_h}.")
    L.append(f"Lid: the top slab z from {g.base_h} to {g.h} ({g.lid_h} thick), full outer footprint, modelled in its "
             f"assembled position sitting on the base. Add a lip: a thin ring hanging down from the lid "
             f"underside (z {_r(g.base_h - 3)} to {g.base_h}) that fits inside the base opening with about 0.3 mm "
             f"clearance. Keep the lip out of the standoff and part area.")
    L.append(f"Interior free volume for parts: x in [{_r(-g.w / 2 + g.wall)}, {_r(g.w / 2 - g.wall)}], "
             f"y in [{_r(-g.d / 2 + g.wall)}, {_r(g.d / 2 - g.wall)}], z in [{g.wall}, {g.base_h}].")
    if g.standoffs:
        L.append("Standoffs (cylinders on the floor, standing from z=%s up to the stated height above the floor, "
                 "with a blind pilot hole of the stated diameter):" % g.wall)
        for i, (x, y, h, hd) in enumerate(g.standoffs, 1):
            L.append(f"  {i}. centre (x={x}, y={y}), height {h}, hole diameter {hd}, outer diameter 6")
    else:
        L.append("Standoffs: none specified.")
    if g.cutouts:
        L.append("Cutouts (subtract through the wall or lid on the named CAD face; centre is an absolute CAD point):")
        for c in g.cutouts:
            x, y, z = c.center
            axis = {"X": "x", "Y": "y", "Z": "z"}[c.face[1]]
            if c.shape == "circle":
                size = f"circle diameter {c.a}"
            elif axis == "x":
                size = f"rect {c.a} along Y x {c.b} along Z"
            elif axis == "y":
                size = f"rect {c.a} along X x {c.b} along Z"
            else:
                size = f"rect {c.a} along X x {c.b} along Y"
            L.append(f"  - \"{c.name}\": face {c.face}, centre (x={x}, y={y}, z={z}), {size}, "
                     f"cut along the {axis.upper()} axis")
    else:
        L.append("Cutouts: none specified.")
    inside = [p for p in scene.parts if p.mount == "enclosure" and (p.assembled_position_mm or p.position_mm)]
    if inside:
        L.append("Parts that sit inside (centre in CAD frame, size X x Y x Z) - keep clear of them:")
        for p in inside:
            pos = p.assembled_position_mm or p.position_mm
            x, y, z = to_cad_point(spec, pos[0], pos[1], pos[2])
            sx, sy, sz = p.size_mm[0], p.size_mm[2], p.size_mm[1]
            L.append(f"  - {p.id}: centre ({x}, {y}, {z}), size {_r(sx)} x {_r(sy)} x {_r(sz)}")
    L.append("Script contract: define `def build()` returning {\"base\": <Part>, \"lid\": <Part>}. Both parts are in "
             "this one CAD frame (the lid is NOT moved or rotated for printing).")
    return "\n".join(L)
