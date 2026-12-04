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


def parse_cad_ref(s: str | None) -> tuple[str | None, str | None, str | None]:
    """Split a part's `cad` string into (catalog_key, kicad, mpn). An unprefixed string is an mpn."""
    s = (s or "").strip()
    if not s:
        return None, None, None
    m = re.match(r"^(catalog|kicad|mpn)\s*:\s*(.*)$", s, re.IGNORECASE)
    if not m:
        return None, None, s
    kind, val = m.group(1).lower(), m.group(2).strip()
    if not val and kind != "kicad":  # an empty kicad hint stays explicit: it still suppresses the implicit guess
        return None, None, None
    return (val, None, None) if kind == "catalog" else (None, val, None) if kind == "kicad" else (None, None, val)


class Candidate(BaseModel):
    tier: Literal["user", "vendor", "kicad", "library"]
    key: str
    source: Literal["user", "url", "local", "script"]
    location: str
    entry: CatalogEntry | None = None
    implicit: bool = False  # guessed from the part's v2 `model` key only, not from explicit evidence


# Default KiCad 3D models per PartModel key, used when the part carries no kicad hint.
IMPLICIT_KICAD: dict[str, tuple[str, str]] = {
    "resistor": ("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"),
    "led_5mm": ("LED_THT", "LED_D5.0mm"),
    "push_button": ("Button_Switch_THT", "SW_PUSH_6mm_H5mm"),
    "capacitor_electrolytic": ("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm"),
    "diode": ("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal"),
    "mosfet_to220": ("Package_TO_SOT_THT", "TO-220-3_Vertical"),
    "potentiometer": ("Potentiometer_THT", "Potentiometer_Bourns_3296W_Vertical"),
    "buzzer": ("Buzzer_Beeper", "Buzzer_12x9.5RM7.6"),
    "terminal_block": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"),
    "jst_connector": ("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical"),
    "battery_holder": ("Battery", "BatteryHolder_Keystone_1042_1x18650"),
}
# Defaults picked from the label, for parts that only have a catch-all model key: (label regex, library, name).
LABEL_KICAD: list[tuple[str, str, str]] = [
    (r"^(?!.*\bdip\b).*\bslide[\s_-]*switch", "Button_Switch_THT", "SW_Slide_SPDT_Straight_CK_OS102011MS2Q"),
    (r"^(?!.*(electrolytic|film|board|kit))(?=.*\bcap).*(\d\s?[pn]f\b|\b0\.1\s?[uµμ]f\b)",
     "Capacitor_THT", "C_Disc_D3.0mm_W1.6mm_P2.50mm"),
]
CATCH_ALL_MODELS = ("generic_box", "generic_cylinder", "generic_board")
# Default vendor catalog entries per PartModel key.
IMPLICIT_VENDOR: dict[str, str] = {"lipo_pouch": "adafruit_lipo_500mah"}


def _user(part: ScenePart, user_dir: Path) -> list[Candidate]:
    cat, _, mpn = parse_cad_ref(part.cad)
    wanted = {n for n in (norm(mpn), norm(cat)) if n}
    if not wanted or not user_dir.is_dir():
        return []
    out = []
    for f in sorted(user_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in STEP_EXTS and norm(f.stem) in wanted:
            out.append(Candidate(tier="user", key=f.stem, source="local", location=str(f)))
    return out


def _vendor(part: ScenePart, entries: list[CatalogEntry]) -> list[Candidate]:
    vendors = [e for e in entries if e.tier == "vendor" and e.source_url]
    cat, _, mpn = parse_cad_ref(part.cad)
    found: CatalogEntry | None = None
    if cat:
        found = next((e for e in vendors if e.key == cat), None)
    if not found and norm(mpn):
        m = norm(mpn)
        found = next((e for e in vendors if m in {norm(x) for x in e.mpns} or m in {norm(a) for a in e.aliases}), None)
    if not found and norm(part.label):
        lab = norm(part.label)
        found = next((e for e in vendors if lab in {norm(a) for a in e.aliases}), None)
    if not found:
        return []
    return [Candidate(tier="vendor", key=found.key, source="url", location=found.source_url, entry=found)]


def _kicad(part: ScenePart, hint: str | None = None, implicit: bool = False) -> list[Candidate]:
    hint = hint or parse_cad_ref(part.cad)[1]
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
                return [Candidate(tier="kicad", key=f"{lib}__{n}", source="local", location=str(f), implicit=implicit)]
    if real:
        return [Candidate(tier="kicad", key=f"{lib}__{real}", source="url", location=kicad_raw_url(lib, real), implicit=implicit)]
    return []


def _kicad_implicit(part: ScenePart) -> list[Candidate]:
    if parse_cad_ref(part.cad)[1] is not None:  # any explicit hint (even unresolvable) suppresses the guess
        return []
    d = IMPLICIT_KICAD.get(part.model)
    if not d and part.model in CATCH_ALL_MODELS:
        d = next(((lib, name) for rx, lib, name in LABEL_KICAD if re.search(rx, part.label, re.IGNORECASE)), None)
    return _kicad(part, f"{d[0]}/{d[1]}", implicit=True) if d else []


def _vendor_implicit(part: ScenePart, entries: list[CatalogEntry]) -> list[Candidate]:
    key = IMPLICIT_VENDOR.get(part.model)
    e = next((e for e in entries if e.tier == "vendor" and e.key == key and e.source_url), None) if key else None
    return [Candidate(tier="vendor", key=e.key, source="url", location=e.source_url, entry=e, implicit=True)] if e else []


def _library(part: ScenePart, entries: list[CatalogEntry]) -> list[Candidate]:
    libs = [e for e in entries if e.tier == "library"]
    cat, _, mpn = parse_cad_ref(part.cad)
    found = next((e for e in libs if e.key == cat), None) if cat else None
    if not found and norm(mpn):
        found = next((e for e in libs if norm(mpn) in {norm(x) for x in e.mpns}), None)
    if found:
        hits, implicit = [found], False
    else:  # guesses, best first; the resolver's size check picks among them
        lab = norm(part.label)
        hits = [e for e in libs if any(norm(x) in lab for x in e.label_match if norm(x))]
        hits += [e for e in libs if part.model in e.models and e not in hits]
        implicit = True
    return [Candidate(tier="library", key=e.key, source="script", location=e.key, entry=e, implicit=implicit)
            for e in hits]


def candidates(part: ScenePart, user_dir: Path) -> list[Candidate]:
    entries = load_catalog()
    out: list[Candidate] = []
    steps = [] if part.is_context else [lambda: _user(part, user_dir), lambda: _vendor(part, entries), lambda: _kicad(part),
                                                      lambda: _kicad_implicit(part), lambda: _vendor_implicit(part, entries)]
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
