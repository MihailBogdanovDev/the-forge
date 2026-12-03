"""On-disk cache layout for converted part models."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


class PartlibCache:
    """<root>/{raw,glb,meta}/<tier>/<key>.<ext> plus <root>/user for drop-in STEP files."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def raw(self, tier: str, key: str) -> Path:
        return self.root / "raw" / tier / f"{key}.step"

    def glb(self, tier: str, key: str) -> Path:
        return self.root / "glb" / tier / f"{key}.glb"

    def meta(self, tier: str, key: str) -> Path:
        return self.root / "meta" / tier / f"{key}.json"

    def url(self, tier: str, key: str) -> str:
        return f"/partlib/glb/{tier}/{key}.glb"

    @property
    def user_dir(self) -> Path:
        return self.root / "user"

    def write_atomic(self, path: Path, data: bytes) -> None:
        """Write via a temp file in the same directory, then os.replace (readers never see a partial file)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def default_cache() -> PartlibCache:
    env = os.environ.get("FORGE_DATA_DIR")
    root = Path(env) if env else Path(__file__).resolve().parent.parent.parent / "data"
    return PartlibCache(root / "partlib")
