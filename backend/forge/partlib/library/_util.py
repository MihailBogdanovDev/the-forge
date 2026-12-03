"""Tiny helpers shared by the library models (algebra mode, coloured solids)."""
from __future__ import annotations

from build123d import Align, Box, Color, Compound, Cone, Cylinder, Pos, Rot

GREEN = (0.05, 0.35, 0.15)
BLUE = (0.1, 0.25, 0.6)
BLACK = (0.04, 0.04, 0.05)
METAL = (0.75, 0.75, 0.78)
WHITE = (0.93, 0.93, 0.9)
GOLD = (0.85, 0.65, 0.2)

_MIN = (Align.CENTER, Align.CENTER, Align.MIN)


def box(w, d, h, x=0.0, y=0.0, z=0.0, c=GREEN):
    """Box centred on (x, y), bottom at z."""
    s = Pos(x, y, z) * Box(w, d, h, align=_MIN)
    s.color = Color(*c)
    return s


def cyl(r, h, x=0.0, y=0.0, z=0.0, c=METAL, axis="z"):
    """Cylinder with its base at (x, y, z), extending along +axis."""
    s = Cylinder(r, h, align=_MIN)
    if axis == "y":
        s = Rot(-90, 0, 0) * s
    elif axis == "x":
        s = Rot(0, 90, 0) * s
    s = Pos(x, y, z) * s
    s.color = Color(*c)
    return s


def cone(r_bottom, r_top, h, x=0.0, y=0.0, z=0.0, c=METAL):
    s = Pos(x, y, z) * Cone(r_bottom, r_top, h, align=_MIN)
    return s


def colored(s, c):
    s.color = Color(*c)
    return s


def pin_row(n, pitch, x0, y, z, h, c=METAL, w=0.64):
    """n square pins along +X starting at x0."""
    return [box(w, w, h, x0 + i * pitch, y, z, c) for i in range(n)]


def make(parts) -> Compound:
    flat = []
    for p in parts:
        flat.extend(p if isinstance(p, (list, tuple)) else [p])
    return Compound(children=flat)
