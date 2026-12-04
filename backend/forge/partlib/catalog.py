"""Part catalog: vendor STEP sources and our own library models. Loaded from catalog.json."""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

log = logging.getLogger("forge.partlib")

CATALOG_PATH = Path(__file__).with_name("catalog.json")


class CatalogEntry(BaseModel):
    key: str
    tier: Literal["vendor", "library"]
    title: str
    aliases: list[str] = []
    mpns: list[str] = []
    label_match: list[str] = []  # library only: a part label containing one of these selects the entry (implicit)
    source_url: str | None = None
    license: str
    attribution: str = ""
    rotate_deg: list[float] = [0.0, 0.0, 0.0]
    size_mm: list[float]
    models: list[str] = []


@lru_cache(maxsize=1)
def load_catalog() -> list[CatalogEntry]:
    try:
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log.warning("catalog unreadable: %s", e)
        return []
    out: list[CatalogEntry] = []
    for item in raw:
        try:
            e = CatalogEntry.model_validate(item)
        except ValidationError as err:
            log.warning("catalog entry %r invalid, skipped: %s", item.get("key") if isinstance(item, dict) else item, err)
            continue
        if e.license.strip().lower() in ("", "unknown"):
            log.warning("catalog entry %s dropped: license missing or unknown", e.key)
            continue
        out.append(e)
    out.sort(key=lambda e: e.tier != "vendor")  # stable: vendor first, then library
    return out


def catalog_prompt_keys() -> str:
    return "\n".join(f"{e.key} — {e.title}" for e in load_catalog())
