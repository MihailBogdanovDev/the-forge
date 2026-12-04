"""Scene stage: LLM layout, then a deterministic validator that clamps and nudges (never fails)."""
from __future__ import annotations

import math
import re

from .. import logbus
from ..llm import StageError
from ..models import Cutout, EnclosureSpec, Scene, ScenePart
from ..partlib.catalog import catalog_prompt_keys
from ..prompts import scene_system
from ._common import build_prompt

EPS = 0.01          # mm; touching boxes are not overlapping
GAP = 0.5           # mm; extra clearance when separating overlapping boxes
BENCH_GAP = 60.0    # mm between the enclosure and the bench layout (+X side)
INF = float("inf")


def _vec3(v, default: float = 0.0) -> list[float]:
    v = [float(x) for x in (v or [])][:3]
    return v + [default] * (3 - len(v))


def half_extents(size: list[float], rot_deg: list[float]) -> list[float]:
    """Half extents of the axis-aligned box around a box of `size` rotated by three.js Euler XYZ (degrees)."""
    hx, hy, hz = (abs(float(s)) / 2 for s in _vec3(size, 1.0))
    a, b, c = (math.radians(r) for r in _vec3(rot_deg))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    # R = Rx(a) @ Ry(b) @ Rz(c)
    m = [
        [cb * cc, -cb * sc, sb],
        [ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb],
        [sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb],
    ]
    h = (hx, hy, hz)
    return [round(sum(abs(m[i][j]) * h[j] for j in range(3)), 6) for i in range(3)]


class _Box:
    __slots__ = ("id", "c", "h", "lo", "hi", "fixed", "moved")

    def __init__(self, id: str, c: list[float], h: list[float], lo: list[float], hi: list[float], fixed: bool = False):
        self.id, self.c, self.h, self.lo, self.hi, self.fixed, self.moved = id, c, h, lo, hi, fixed, False

    def fit(self, axis: int, value: float) -> float:
        """`value` clamped so the box stays within [lo, hi] on `axis`; centred if it cannot fit."""
        lo, hi, h = self.lo[axis], self.hi[axis], self.h[axis]
        if hi - lo < 2 * h:
            return (lo + hi) / 2
        return min(max(value, lo + h), hi - h)

    def clamp(self) -> None:
        for ax in range(3):
            new = self.fit(ax, self.c[ax])
            if abs(new - self.c[ax]) > 1e-9:
                self.c[ax] = round(new, 2)
                self.moved = True


def _overlap(a: _Box, b: _Box, axes: tuple[int, ...]) -> list[float] | None:
    ov = []
    for ax in axes:
        o = min(a.c[ax] + a.h[ax], b.c[ax] + b.h[ax]) - max(a.c[ax] - a.h[ax], b.c[ax] - b.h[ax])
        if o <= EPS:
            return None
        ov.append(o)
    return ov


def _separate(boxes: list[_Box], axes: tuple[int, ...], passes: int = 40) -> bool:
    """Push overlapping boxes apart along the horizontal axes in `axes`. Returns True if all separated."""
    for _ in range(passes):
        changed = False
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                ov = _overlap(a, b, axes)
                if ov is None or (a.fixed and b.fixed):
                    continue
                mover, still = (b, a) if not b.fixed else (a, b)
                best: tuple[float, int, float] | None = None
                for ax, pen in zip(axes, ov):
                    if ax == 1:
                        continue
                    sign = 1.0 if mover.c[ax] >= still.c[ax] else -1.0
                    for s in (sign, -sign):
                        target = mover.c[ax] + s * (pen + GAP)
                        if abs(mover.fit(ax, target) - target) < 1e-9 and (best is None or pen < best[0]):
                            best = (pen, ax, target)
                            break
                if best is None:
                    continue
                _, ax, target = best
                mover.c[ax] = round(target, 2)
                mover.moved = True
                changed = True
        if not changed:
            return True
    return not any(
        _overlap(a, b, axes) is not None and not (a.fixed and b.fixed)
        for i, a in enumerate(boxes) for b in boxes[i + 1:]
    )


def _clamp_enclosure_extras(enc: EnclosureSpec) -> None:
    W, H, D = enc.outer_mm
    wall = enc.wall_mm
    cx, cz = enc.center_mm[0], enc.center_mm[2]
    for s in enc.standoffs:
        x = min(max(s.position_mm[0], cx - W / 2 + wall + 3), cx + W / 2 - wall - 3)
        z = min(max(s.position_mm[1], cz - D / 2 + wall + 3), cz + D / 2 - wall - 3)
        s.position_mm = [round(x, 2) if x != s.position_mm[0] else x, round(z, 2) if z != s.position_mm[1] else z]
    for c in enc.cutouts:
        _clamp_cutout(c, W, H, D, wall)


def _clamp_cutout(c: Cutout, W: float, H: float, D: float, wall: float) -> None:
    if len(c.center_mm) < 2:
        c.center_mm = (list(c.center_mm) + [0.0, 0.0])[:2]
    if not c.size_mm:
        c.size_mm = [5.0, 5.0]
    w = float(c.size_mm[0])
    h = w if c.shape == "circle" or len(c.size_mm) < 2 else float(c.size_mm[1])
    if c.face in ("+x", "-x"):
        u_span, v_lo, v_hi = D, wall + h / 2 - H / 2, H - wall - h / 2 - H / 2
    elif c.face in ("+z", "-z"):
        u_span, v_lo, v_hi = W, wall + h / 2 - H / 2, H - wall - h / 2 - H / 2
    else:
        u_span, v_lo, v_hi = W, -(D / 2 - wall - h / 2), D / 2 - wall - h / 2
    u_lim = max(u_span / 2 - wall - w / 2, 0.0)
    u = min(max(c.center_mm[0], -u_lim), u_lim)
    v = min(max(c.center_mm[1], min(v_lo, v_hi)), max(v_lo, v_hi))
    if u != c.center_mm[0] or v != c.center_mm[1]:
        c.center_mm = [round(u, 2), round(v, 2)]


def validate_scene(scene: Scene) -> Scene:
    """Clamp and nudge a scene so its assembled layout is physically sane. Pure; never raises.

    - enclosure-mounted parts lie inside the inner volume (outer minus wall, below the lid) and do not overlap
    - lid-mounted parts sit on or in the lid
    - external parts and context props stay outside the enclosure's outer box
    - the bench layout (position_mm) sits on the +X side of the enclosure with a 60 mm gap, without overlaps
    A scene with no enclosure (v1) is returned unchanged.
    """
    enc0 = scene.enclosure
    if enc0 is None or len(enc0.outer_mm) != 3 or len(enc0.center_mm) < 3:
        return scene
    sc = scene.model_copy(deep=True)
    enc = sc.enclosure
    assert enc is not None
    W, H, D = (float(v) for v in enc.outer_mm)
    wall, lid_h = float(enc.wall_mm), float(enc.lid_height_mm)
    cx, cz = float(enc.center_mm[0]), float(enc.center_mm[2])
    outer_lo = [cx - W / 2, 0.0, cz - D / 2]
    outer_hi = [cx + W / 2, H, cz + D / 2]
    inner_lo = [outer_lo[0] + wall, wall, outer_lo[2] + wall]
    inner_hi = [outer_hi[0] - wall, max(H - lid_h, wall), outer_hi[2] - wall]
    lid_lo = [inner_lo[0], H - lid_h, inner_lo[2]]
    lid_hi = [inner_hi[0], INF, inner_hi[2]]

    parts: list[ScenePart] = [p for p in sc.parts if len(p.size_mm) == 3 and len(p.position_mm) == 3]
    # Context props stay put: bench pose == assembled pose.
    for p in parts:
        if p.is_context and p.assembled_position_mm and p.assembled_position_mm != p.position_mm:
            p.position_mm = list(p.assembled_position_mm)
        if p.assembled_position_mm is None:
            p.assembled_position_mm = list(p.position_mm)
        if p.assembled_rotation_deg is None:
            p.assembled_rotation_deg = list(p.rotation_deg)
        p.assembled_position_mm = _vec3(p.assembled_position_mm)

    # ---- assembled layout -------------------------------------------------
    groups: dict[str, list[_Box]] = {"inside": [], "lid": []}
    by_id: dict[str, tuple[ScenePart, _Box]] = {}
    for p in parts:
        if p.is_context or p.mount == "external":
            continue
        h = half_extents(p.size_mm, p.assembled_rotation_deg or p.rotation_deg)
        if p.mount == "lid":
            box = _Box(p.id, list(p.assembled_position_mm), h, lid_lo, lid_hi)
            groups["lid"].append(box)
        else:
            box = _Box(p.id, list(p.assembled_position_mm), h, inner_lo, inner_hi)
            groups["inside"].append(box)
        if 2 * h[0] > box.hi[0] - box.lo[0] or 2 * h[2] > box.hi[2] - box.lo[2]:
            logbus.log("warn", f"scene: '{p.id}' is wider than the enclosure interior; centred", part=p.id)
        by_id[p.id] = (p, box)
        box.clamp()
    for name, boxes in groups.items():
        if boxes and not _separate(boxes, (0, 1, 2)):
            logbus.log("warn", f"scene: could not fully separate overlapping {name} parts")
    for p, box in by_id.values():
        if box.moved:
            logbus.log("info", f"scene: moved '{p.id}' into the enclosure", part=p.id)
            p.assembled_position_mm = [round(v, 2) for v in box.c]

    # External parts and context props: keep out of the enclosure's outer box (push along +X/-X/+Z/-Z).
    for p in parts:
        if not (p.is_context or p.mount == "external"):
            continue
        h = half_extents(p.size_mm, p.assembled_rotation_deg or p.rotation_deg)
        c = list(p.assembled_position_mm)
        box = _Box(p.id, c, h, [-INF] * 3, [INF] * 3)
        if _overlap(box, _Box("enc", [cx, H / 2, cz], [W / 2, H / 2, D / 2], [-INF] * 3, [INF] * 3), (0, 1, 2)):
            options = [
                (outer_hi[0] + h[0] + 10 - c[0], 0, outer_hi[0] + h[0] + 10),
                (c[0] - (outer_lo[0] - h[0] - 10), 0, outer_lo[0] - h[0] - 10),
                (outer_hi[2] + h[2] + 10 - c[2], 2, outer_hi[2] + h[2] + 10),
                (c[2] - (outer_lo[2] - h[2] - 10), 2, outer_lo[2] - h[2] - 10),
            ]
            _, ax, target = min(options)
            c[ax] = round(target, 2)
            p.assembled_position_mm = c
            if p.is_context:
                p.position_mm = list(c)
            logbus.log("info", f"scene: moved '{p.id}' outside the enclosure", part=p.id)

    # ---- bench layout -----------------------------------------------------
    bench: list[_Box] = []
    for p in parts:
        h = half_extents(p.size_mm, p.rotation_deg)
        c = _vec3(p.position_mm)
        if not p.is_context:
            c[1] = max(c[1], h[1])  # rests on the bench, never below it
        bench.append(_Box(p.id, c, h, [-INF] * 3, [INF] * 3, fixed=p.is_context))
    movable = [b for b in bench if not b.fixed]
    if movable:
        threshold = outer_hi[0] + BENCH_GAP
        min_x = min(b.c[0] - b.h[0] for b in movable)
        if min_x < threshold - EPS:
            dx = round(threshold - min_x, 2)
            for b in movable:
                b.c[0] = round(b.c[0] + dx, 2)
            logbus.log("info", f"scene: shifted the bench layout {dx} mm to the +X side of the enclosure")
        if not _separate(bench, (0, 2)):
            logbus.log("warn", "scene: could not fully separate overlapping bench parts")
    for p, b in zip(parts, bench):
        if not p.is_context and [round(v, 2) for v in b.c] != [round(v, 2) for v in p.position_mm]:
            p.position_mm = [round(v, 2) for v in b.c]

    _clamp_enclosure_extras(enc)
    # Unchanged scene in, unchanged scene out (the filled-in assembled defaults compare equal only if given).
    return sc if sc != scene else scene


_CAD_RE = re.compile(r"^(catalog|kicad|mpn):[A-Za-z0-9_.\-/+ ]{1,120}$", re.I)
_CAD_CUT = re.compile(r"""['",{}]""")
_ENCLOSURE_RE = re.compile(r"\b(enclosure|case|housing|casing)\b", re.I)


def sanitize_cad_hints(scene: Scene) -> Scene:
    """Repair `cad` hints the model leaked JSON into (cut at the first quote/comma/brace); drop unusable ones."""
    for p in scene.parts:
        if p.cad is None:
            continue
        cleaned = _CAD_CUT.split(p.cad, maxsplit=1)[0].strip()
        new = cleaned if _CAD_RE.match(cleaned) else None
        if new != p.cad:
            logbus.log("warn", f"scene: repaired cad hint of '{p.id}': {p.cad[:60]!r} -> {new!r}", part=p.id)
            p.cad = new
    return scene


def _expected_parts(design) -> int:
    """Physical components the scene should contain (mechanical ones are enclosure, tubing, fasteners: optional)."""
    return sum(1 for c in design.components if c.category != "mechanical")


def _wants_enclosure(design) -> bool:
    return any(_ENCLOSURE_RE.search(c.name) or _ENCLOSURE_RE.search(c.id) for c in design.components
               if c.category == "mechanical")


def scene_problem(scene: Scene, design) -> str | None:
    """Why `scene` looks truncated or incomplete relative to `design`, or None if it looks fine."""
    if design is None:
        return None
    parts = [p for p in scene.parts if not p.is_context]
    m = _expected_parts(design)
    if m:
        need = min(m, max(2, math.ceil(0.6 * m)))
        if len(parts) < need:
            return f"scene looked truncated ({len(parts)} of {m} parts)"
    if len(parts) >= 2 and design.connections and not scene.wires:
        return f"scene has {len(parts)} parts but no wires for {len(design.connections)} design connections"
    if scene.enclosure is None and _wants_enclosure(design):
        return "scene has no enclosure although the design calls for one"
    return None


async def run(state, ctx) -> dict:
    _, prompt = build_prompt("scene", state, ctx.inventory)
    system = scene_system(catalog_prompt_keys())
    design = state.get("design")
    scene, problem = None, None
    for attempt in (1, 2):
        scene = await ctx.llm.structured(stage="scene", system=system, prompt=prompt, schema=Scene, effort="medium")
        scene = sanitize_cad_hints(scene)
        problem = scene_problem(scene, design)
        if problem is None:
            break
        if attempt == 1:
            logbus.log("warn", f"{problem} — retrying")
    if problem is not None:
        raise StageError(f"Scene generation failed twice: {problem}. Retry the stage.")
    return {"scene": validate_scene(scene)}
