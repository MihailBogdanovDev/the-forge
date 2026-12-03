"""Models stage: resolve each scene part to a real CAD model (user > vendor > KiCad > library > built-in)."""
from __future__ import annotations

from pathlib import Path

from .. import logbus
from ..llm import is_mock_mode
from ..models import Asset, Scene, SceneAssets
from ..partlib.cache import default_cache
from ..partlib.fetch import Fetcher, HttpFetcher, LocalDirFetcher, OfflineFetcher
from ..partlib.resolve import resolve_scene

DEMO_DATA_DIR = Path(__file__).resolve().parents[2] / "tests" / "data" / "partlib"


def fitted_scene(scene: Scene, assets: SceneAssets | None) -> Scene:
    """Deep copy of `scene` where parts with a resolved model take that model's bounding box as size_mm."""
    out = scene.model_copy(deep=True)
    if assets is None:
        return out
    for part in out.parts:
        asset = assets.parts.get(part.id)
        if asset is not None and asset.glb_url and asset.bbox_mm:
            part.size_mm = list(asset.bbox_mm)
    return out


def make_fetcher() -> Fetcher:
    if is_mock_mode():
        if DEMO_DATA_DIR.is_dir() and any(DEMO_DATA_DIR.iterdir()):
            return LocalDirFetcher(DEMO_DATA_DIR)
        return OfflineFetcher()
    return HttpFetcher()


def _all_procedural(scene: Scene, note: str) -> SceneAssets:
    return SceneAssets(parts={p.id: Asset(tier="procedural", key=p.model, glb_url=None, note=note) for p in scene.parts})


async def run(state, ctx) -> dict:
    scene: Scene = state["scene"]
    try:
        assets = await resolve_scene(scene, default_cache(), make_fetcher())
    except Exception as e:  # noqa: BLE001  never fail the run over models
        logbus.log("error", f"model resolution failed, using built-in shapes: {e}")
        assets = _all_procedural(scene, "resolver error")
    labels = {p.id: p.label for p in scene.parts}
    for pid, a in assets.parts.items():
        label = labels.get(pid, pid)
        if a.glb_url:
            logbus.log("info", f"{label}: {a.tier} {a.key}")
        else:
            logbus.log("info", f"{label}: built-in ({a.note})")
    real = sum(1 for a in assets.parts.values() if a.glb_url and a.tier != "library")
    lib = sum(1 for a in assets.parts.values() if a.glb_url and a.tier == "library")
    built = len(assets.parts) - real - lib
    logbus.log("info", f"{real} real / {lib} library / {built} built-in · $0")
    return {"models": assets}
