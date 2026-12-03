"""JSON-file persistence under data/."""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from .models import Inventory, Project, ProjectSummary

_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _check(self, id: str) -> None:
        if not _ID_RE.match(id):
            raise KeyError(id)

    def project_dir(self, id: str) -> Path:
        self._check(id)
        return self.root / "projects" / id

    def cad_dir(self, id: str) -> Path:
        d = self.project_dir(id) / "cad"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _atomic_write(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def save(self, project: Project) -> None:
        self._atomic_write(
            self.project_dir(project.id) / "project.json", project.model_dump_json(indent=2)
        )

    def load(self, id: str) -> Project:
        path = self.project_dir(id) / "project.json"
        if not path.is_file():
            raise KeyError(id)
        return Project.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self) -> list[ProjectSummary]:
        out: list[ProjectSummary] = []
        base = self.root / "projects"
        if base.is_dir():
            for d in base.iterdir():
                try:
                    p = self.load(d.name)
                except (KeyError, ValueError):
                    continue
                out.append(ProjectSummary(id=p.id, title=p.title, status=p.status, created_at=p.created_at))
        return sorted(out, key=lambda s: s.created_at, reverse=True)

    def load_inventory(self) -> Inventory:
        path = self.root / "inventory.json"
        if not path.is_file():
            return Inventory()
        return Inventory.model_validate_json(path.read_text(encoding="utf-8"))

    def save_inventory(self, inv: Inventory) -> None:
        self._atomic_write(self.root / "inventory.json", inv.model_dump_json(indent=2))


def default_store() -> Store:
    env = os.environ.get("FORGE_DATA_DIR")
    root = Path(env) if env else Path(__file__).resolve().parent.parent / "data"
    return Store(root)
