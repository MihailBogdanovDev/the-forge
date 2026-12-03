"""Resolve scene parts to real CAD models: user > vendor > KiCad > own library > procedural."""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from ..models import Asset, Scene, SceneAssets, ScenePart
from .cache import PartlibCache
from .convert import ConvertResult, convert_step
from .fetch import Fetcher
from .match import Candidate, candidates

log = logging.getLogger("forge.partlib")

KICAD_LICENSE = "CC-BY-SA-4.0 with KiCad library exception"
KICAD_ATTRIBUTION = "KiCad Libraries (kicad-packages3D)"


class _Gate:
    """Per-(tier,key) locks (convert once) and a semaphore bounding concurrent conversions."""

    def __init__(self, concurrency: int = 3):
        self.sem = asyncio.Semaphore(concurrency)
        self.locks: dict[tuple[str, str], asyncio.Lock] = {}

    def lock(self, tier: str, key: str) -> asyncio.Lock:
        return self.locks.setdefault((tier, key), asyncio.Lock())


SMALL_PART_MM = 20.0
IMPLICIT_MAX_RATIO = 1.6
EXPLICIT_MAX_RATIO = 3.0


def _size_problem(bbox: list[float], want: list[float], implicit: bool = False) -> str | None:
    limit = EXPLICIT_MAX_RATIO
    if implicit and not (max(bbox) < SMALL_PART_MM and max(want) < SMALL_PART_MM):
        limit = IMPLICIT_MAX_RATIO
    a, b = sorted(bbox), sorted(want)
    for x, y in zip(a, b):
        x, y = max(x, 0.5), max(y, 0.5)
        if max(x, y) / min(x, y) > limit:
            fmt = lambda v: "x".join(f"{n:g}" for n in v)  # noqa: E731
            return f"size mismatch{' (implicit)' if implicit else ''} {fmt(bbox)} vs {fmt(want)}"
    return None


def _write_json_atomic(cache: PartlibCache, path: Path, data: dict) -> None:
    cache.write_atomic(path, json.dumps(data).encode("utf-8"))


def _provenance(c: Candidate) -> tuple[str | None, str | None, str | None]:
    """(source_url, license, attribution)"""
    if c.tier == "user":
        return None, "user-supplied", f"Your file: {Path(c.location).name}"
    if c.tier == "kicad":
        return (c.location if c.source == "url" else None), KICAD_LICENSE, KICAD_ATTRIBUTION
    e = c.entry
    return (e.source_url if e else None), (e.license if e else None), (e.attribution if e else None) or None


def _asset(c: Candidate, cache: PartlibCache, meta: dict, note: str = "") -> Asset:
    src, lic, attr = _provenance(c)
    return Asset(
        tier=c.tier, key=c.key, glb_url=cache.url(c.tier, c.key),
        source_url=meta.get("source_url", src), license=meta.get("license", lic),
        attribution=meta.get("attribution", attr), bbox_mm=meta["bbox_mm"], note=note,
    )


async def _build(c: Candidate, cache: PartlibCache, fetcher: Fetcher, gate: _Gate) -> dict:
    """Produce the GLB + meta for a candidate (under its lock); returns the meta dict."""
    glb = cache.glb(c.tier, c.key)
    rotate = list(c.entry.rotate_deg) if c.entry else [0.0, 0.0, 0.0]
    if c.source == "script":
        from .library import build_library_model  # noqa: PLC0415  (built by another task; lazy)

        async with gate.sem:
            res: ConvertResult = await asyncio.to_thread(build_library_model, c.key, glb)
    else:
        if c.source in ("user", "local"):
            raw = Path(c.location)
        else:
            raw = cache.raw(c.tier, c.key)
            cache.write_atomic(raw, await fetcher.get(c.location))
        async with gate.sem:
            res = await convert_step(raw, glb, rotate)
    src, lic, attr = _provenance(c)
    meta = {
        "bbox_mm": list(res.bbox_mm), "triangles": res.triangles, "warnings": list(res.warnings),
        "tier": c.tier, "key": c.key, "source_url": src, "license": lic, "attribution": attr,
        "rotate_deg": rotate,
    }
    _write_json_atomic(cache, cache.meta(c.tier, c.key), meta)
    return meta


async def materialize(c: Candidate, cache: PartlibCache, fetcher: Fetcher) -> dict:
    """Fetch/build + convert one candidate and write its meta (no cache short-circuit); returns the meta dict."""
    return await _build(c, cache, fetcher, _Gate(1))


def _cached_meta(cache: PartlibCache, c: Candidate) -> dict | None:
    mp, gp = cache.meta(c.tier, c.key), cache.glb(c.tier, c.key)
    if not (mp.is_file() and gp.is_file()):
        return None
    try:
        meta = json.loads(mp.read_text(encoding="utf-8"))
        if len(meta["bbox_mm"]) != 3:
            return None
        if c.source != "script":
            want = [float(v) for v in (c.entry.rotate_deg if c.entry else [0.0, 0.0, 0.0])]
            have = [float(v) for v in meta.get("rotate_deg", [0.0, 0.0, 0.0])]
            if want != have:
                return None  # stale: rotation changed since conversion
        return meta
    except (OSError, ValueError, KeyError, TypeError):
        return None


async def resolve_part(part: ScenePart, cache: PartlibCache, fetcher: Fetcher, index=None, catalog=None,
                       _gate: _Gate | None = None) -> Asset:
    gate = _gate or _Gate()
    notes: list[str] = []
    try:
        cands = candidates(part, cache.user_dir)
    except Exception as e:  # noqa: BLE001
        cands, notes = [], [f"matching failed: {e}"]
    for c in cands:
        try:
            async with gate.lock(c.tier, c.key):
                meta = _cached_meta(cache, c)
                if meta is None:
                    meta = await _build(c, cache, fetcher, gate)
            problem = _size_problem(meta["bbox_mm"], part.size_mm, c.implicit)
            if problem:
                notes.append(f"{c.tier} {c.key}: {problem}")
                continue
            return _asset(c, cache, meta, "implicit match" if c.implicit else "")
        except ImportError:
            notes.append(f"{c.tier} {c.key}: library model not available")
        except KeyError as e:
            notes.append(f"{c.tier} {c.key}: library model not available" if c.source == "script"
                         else f"{c.tier} {c.key}: missing {e}")
        except Exception as e:  # noqa: BLE001  every failure falls through to the next tier
            msg = str(e).strip().splitlines()[0][:160] if str(e).strip() else type(e).__name__
            notes.append(f"{c.tier} {c.key}: {msg}")
            log.info("candidate %s/%s failed: %s", c.tier, c.key, e)
    return Asset(tier="procedural", key=part.model, glb_url=None, note="; ".join(notes) or "no matching model")


async def resolve_scene(scene: Scene, cache: PartlibCache, fetcher: Fetcher, concurrency: int = 3) -> SceneAssets:
    gate = _Gate(concurrency)
    results = await asyncio.gather(*(resolve_part(p, cache, fetcher, _gate=gate) for p in scene.parts))
    return SceneAssets(parts={p.id: a for p, a in zip(scene.parts, results)})
