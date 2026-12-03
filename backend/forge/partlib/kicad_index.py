"""Index of the KiCad 3D model library (kicad-packages3D): {lib: [model names]}."""
from __future__ import annotations

import difflib
import gzip
import json
import os
from pathlib import Path
from urllib.parse import quote

INDEX_PATH = Path(__file__).with_name("kicad_index.json.gz")
_ENV_VARS = ("KICAD10_3DMODEL_DIR", "KICAD9_3DMODEL_DIR", "KICAD8_3DMODEL_DIR", "KICAD7_3DMODEL_DIR")


def kicad_raw_url(lib: str, name: str) -> str:
    return ("https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master/"
            f"{quote(lib, safe='')}.3dshapes/{quote(name, safe='')}.step")


def local_kicad_dir() -> Path | None:
    for var in _ENV_VARS:
        v = os.environ.get(var)
        if v and Path(v).is_dir():
            return Path(v)
    root = Path("C:/Program Files/KiCad")
    if root.is_dir():
        found = sorted(root.glob("*/share/kicad/3dmodels"), reverse=True)
        for p in found:
            if p.is_dir():
                return p
    return None


class KicadIndex:
    def __init__(self, libs: dict[str, list[str]]):
        self.libs = libs
        self._lower = {lib: {n.lower(): n for n in names} for lib, names in libs.items()}

    @classmethod
    def load(cls, path: Path | None = None) -> "KicadIndex":
        try:
            with gzip.open(path or INDEX_PATH, "rt", encoding="utf-8") as f:
                return cls(dict(json.load(f).get("libs", {})))
        except (OSError, ValueError):
            return cls({})

    def _lib(self, lib: str) -> dict[str, str]:
        if lib in self._lower:
            return self._lower[lib]
        for k, v in self._lower.items():
            if k.lower() == lib.lower():
                return v
        return {}

    def exists(self, lib: str, name: str) -> bool:
        return name.lower() in self._lib(lib)

    def closest(self, lib: str, name: str, cutoff: float = 0.85) -> str | None:
        names = self._lib(lib)
        if name.lower() in names:
            return names[name.lower()]
        m = difflib.get_close_matches(name.lower(), list(names), n=1, cutoff=cutoff)
        return names[m[0]] if m else None
