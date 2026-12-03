"""Models stage: resolve each scene part to a real CAD model (stub: every part procedural for now)."""
from __future__ import annotations

from .. import logbus
from ..models import Asset, Scene, SceneAssets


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


async def run(state, ctx) -> dict:
    scene: Scene = state["scene"]
    assets = SceneAssets(parts={
        p.id: Asset(tier="procedural", key=p.model, glb_url=None, note="resolver not built yet")
        for p in scene.parts
    })
    logbus.log("info", f"0 real / 0 library / {len(assets.parts)} procedural")
    return {"models": assets}
