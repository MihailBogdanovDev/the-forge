"""Cross-project price cache: reuse BOM prices and shop links found in the last few days.

One JSON file (<data dir>/price_cache.json). A corrupt or unreadable file is treated as empty; writes are atomic.
Failures are never cached: only items that have a price or a link are stored.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import Alternative, BomItem, Component

TTL = timedelta(days=7)
FILE_NAME = "price_cache.json"
_FIELDS = ("unit_price", "currency", "vendor", "url", "alternatives")
_MPN_KEYS = ("mpn", "part_number", "part number", "manufacturer part number")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def part_key(c: Component) -> str:
    """Normalised identity: the MPN when the design gives one, else the alphanumeric lower-case name."""
    for k, v in c.key_specs.items():
        if k.strip().lower() in _MPN_KEYS and _norm(v):
            return "mpn:" + _norm(v)
    return "name:" + _norm(c.name)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PriceCache:
    def __init__(self, root: Path, now=_now):
        self.path = Path(root) / FILE_NAME
        self._now = now

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self, key: str) -> dict | None:
        """The fresh entry for `key` (price fields only) or None."""
        entry = self._load().get(key)
        if not isinstance(entry, dict):
            return None
        try:
            fetched = datetime.fromisoformat(entry["fetched_at"])
            if fetched.tzinfo is None:
                fetched = fetched.replace(tzinfo=timezone.utc)
            if self._now() - fetched > TTL:
                return None
            item = {k: entry[k] for k in _FIELDS if k in entry}
            BomItem(component_id="x", name="x", **item)  # validate
        except (KeyError, ValueError, TypeError):
            return None
        return item

    def item_for(self, c: Component) -> BomItem | None:
        entry = self.get(part_key(c))
        if entry is None:
            return None
        return BomItem(component_id=c.id, name=c.name, qty=c.qty, **entry)

    def put_items(self, pairs: list[tuple[Component, BomItem]]) -> int:
        """Store the priced/linked items; returns how many were written. Never raises on I/O failure."""
        data = self._load()
        stamp = self._now().isoformat()
        n = 0
        for c, item in pairs:
            if item.unit_price is None and not item.url and not any(a.url for a in item.alternatives):
                continue
            entry = {k: getattr(item, k) for k in _FIELDS if k != "alternatives"}
            entry["alternatives"] = [a.model_dump() for a in item.alternatives]
            entry["fetched_at"] = stamp
            data[part_key(c)] = entry
            n += 1
        if n:
            try:
                self._write(data)
            except OSError:
                return 0
        return n

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
