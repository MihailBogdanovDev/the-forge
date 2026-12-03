"""Candidate model sources for a scene part, in resolver order: user, vendor catalog, KiCad, own library."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from ..models import ScenePart
from .catalog import CatalogEntry, load_catalog
from .kicad_index import KicadIndex, kicad_raw_url, local_kicad_dir

STEP_EXTS = {".step", ".stp"}


def norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


class Candidate(BaseModel):
    tier: Literal["user", "vendor", "kicad", "library"]
    key: str
    source: Literal["user", "url", "local", "script"]
    location: str
    entry: CatalogEntry | None = None


def _user(part: ScenePart, user_dir: Path) -> list[Candidate]:
    wanted = {n for n in (norm(part.cad.mpn if part.cad else None), norm(part.cad.catalog_key if part.cad else None)) if n}
    if not wanted or not user_dir.is_dir():
        return []
    out = []
    for f in sorted(user_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in STEP_EXTS and norm(f.stem) in wanted:
            out.append(Candidate(tier="user", key=f.stem, source="local", location=str(f)))
    return out


def _vendor(part: ScenePart, entries: list[CatalogEntry]) -> list[Candidate]:
    vendors = [e for e in entries if e.tier == "vendor" and e.source_url]
    hint = part.cad
    found: CatalogEntry | None = None
    if hint and hint.catalog_key:
        found = next((e for e in vendors if e.key == hint.catalog_key), None)
    if not found and hint and norm(hint.mpn):
        m = norm(hint.mpn)
        found = next((e for e in vendors if m in {norm(x) for x in e.mpns} or m in {norm(a) for a in e.aliases}), None)
    if not found and norm(part.label):
        lab = norm(part.label)
        found = next((e for e in vendors if lab in {norm(a) for a in e.aliases}), None)
    if not found:
        return []
    return [Candidate(tier="vendor", key=found.key, source="url", location=found.source_url, entry=found)]


def _kicad(part: ScenePart) -> list[Candidate]:
    hint = part.cad.kicad if part.cad else None
    if not hint:
        return []
    m = re.match(r"^\s*([^/:]+)[/:](.+?)\s*$", hint)
    if not m:
        return []
    lib, name = m.group(1).strip(), m.group(2).strip()
    if name.lower().endswith((".step", ".stp")):
        name = name.rsplit(".", 1)[0]
    idx = KicadIndex.load()
    real = idx.closest(lib, name)
    local = local_kicad_dir()
    if local is not None:
        for n in ([name, real] if real and real != name else [name]):
            f = local / f"{lib}.3dshapes" / f"{n}.step"
            if f.is_file():
                return [Candidate(tier="kicad", key=f"{lib}__{n}", source="local", location=str(f))]
    if real:
        return [Candidate(tier="kicad", key=f"{lib}__{real}", source="url", location=kicad_raw_url(lib, real))]
    return []


def _library(part: ScenePart, entries: list[CatalogEntry]) -> list[Candidate]:
    libs = [e for e in entries if e.tier == "library"]
    found = None
    if part.cad and part.cad.catalog_key:
        found = next((e for e in libs if e.key == part.cad.catalog_key), None)
    if not found:
        found = next((e for e in libs if part.model in e.models), None)
    if not found:
        return []
    return [Candidate(tier="library", key=found.key, source="script", location=found.key, entry=found)]


def candidates(part: ScenePart, user_dir: Path) -> list[Candidate]:
    entries = load_catalog()
    out: list[Candidate] = []
    steps = [] if part.is_context else [lambda: _user(part, user_dir), lambda: _vendor(part, entries), lambda: _kicad(part)]
    steps.append(lambda: _library(part, entries))
    for step in steps:
        try:
            out.extend(step())
        except Exception:  # bad hints must never break resolving
            continue
    seen: set[tuple[str, str]] = set()
    uniq = []
    for c in out:
        if (c.tier, c.key) not in seen:
            seen.add((c.tier, c.key))
            uniq.append(c)
    return uniq
