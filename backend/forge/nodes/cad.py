import time

from .. import logbus
from ..cad.runner import cad_available, run_cad
from ..cad.template import derive_spec, template_script
from ..llm import StageSkipped
from ..models import Cad, CadDraft
from ._common import build_prompt
from .models import fitted_scene


async def _run_script(script: str, out_dir, label: str):
    started = time.monotonic()
    result = await run_cad(script, out_dir)
    secs = round(time.monotonic() - started, 1)
    if result.ok:
        logbus.log("info", f"{label}: ok in {secs}s", duration_s=secs)
    else:
        logbus.log("error", f"{label}: failed in {secs}s: {result.error[-600:]}", duration_s=secs)
    return result


def _with_urls(cad: Cad, result, project_id: str) -> Cad:
    base = f"/api/projects/{project_id}/files"
    cad.stl_url = f"{base}/enclosure.stl"
    cad.glb_url = f"{base}/enclosure.glb"
    if result.lid_stl_path and result.lid_glb_path:
        cad.lid_stl_url = f"{base}/lid.stl"
        cad.lid_glb_url = f"{base}/lid.glb"
    return cad


async def run(state, ctx) -> dict:
    if not cad_available():
        raise StageSkipped("install the cad extra (uv sync --extra cad)")
    scene = state.get("scene")
    if scene is not None:  # size parts by their real model's bounding box where one was resolved
        scene = fitted_scene(scene, state.get("models"))
        state = {**state, "scene": scene}
    system, prompt = build_prompt("cad", state, ctx.inventory)
    out_dir = ctx.store.cad_dir(ctx.project_id)
    draft = await ctx.llm.structured(stage="cad", system=system, prompt=prompt, schema=CadDraft, effort="medium")
    result = await _run_script(draft.script, out_dir, "CAD script")
    if not result.ok:  # one retry: feed the error back
        logbus.log("warn", "CAD script failed; asking the model for a corrected one")
        retry = (
            f"{prompt}\n\n# Your previous script failed\n```python\n{draft.script}\n```\n"
            f"Error:\n{result.error}\n\nReturn a corrected script."
        )
        draft = await ctx.llm.structured(stage="cad", system=system, prompt=retry, schema=CadDraft, effort="medium")
        result = await _run_script(draft.script, out_dir, "CAD script (retry)")
    cad = Cad(**draft.model_dump())
    if result.ok:
        return {"cad": _with_urls(cad, result, ctx.project_id)}

    # Both AI scripts failed: fall back to the deterministic parametric template.
    spec = scene.enclosure if scene is not None and scene.enclosure is not None else None
    if spec is None and scene is not None:
        spec = derive_spec(scene)
    if spec is None:
        cad.error = result.error
        return {"cad": cad}
    logbus.log("warn", "AI CAD script failed twice; using the parametric template enclosure", fallback=True)
    script = template_script(spec)
    tmpl = await _run_script(script, out_dir, "template enclosure")
    if not tmpl.ok:
        cad.error = f"AI script failed: {result.error}\nTemplate failed: {tmpl.error}"
        return {"cad": cad}
    cad = Cad(
        part_name="Enclosure (parametric template)",
        description=(
            f"Parametric base + lid from the scene's enclosure spec: {spec.outer_mm[0]:g} x {spec.outer_mm[1]:g} x "
            f"{spec.outer_mm[2]:g} mm, {spec.wall_mm:g} mm walls, lid lip, standoffs and cutouts. "
            "Used because the AI-written script did not run."
        ),
        script=script, print_settings=draft.print_settings, fallback=True,
    )
    return {"cad": _with_urls(cad, tmpl, ctx.project_id),
            "_note": "AI script failed twice; the parametric template enclosure was used instead"}
