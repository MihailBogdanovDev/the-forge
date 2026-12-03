import time

from .. import logbus
from ..cad.runner import cad_available, run_cad
from ..llm import StageSkipped
from ..models import Cad, CadDraft
from ._common import build_prompt


async def _run_script(script: str, out_dir, label: str):
    started = time.monotonic()
    result = await run_cad(script, out_dir)
    secs = round(time.monotonic() - started, 1)
    if result.ok:
        logbus.log("info", f"{label}: ok in {secs}s", duration_s=secs)
    else:
        logbus.log("error", f"{label}: failed in {secs}s: {result.error[-600:]}", duration_s=secs)
    return result


async def run(state, ctx) -> dict:
    if not cad_available():
        raise StageSkipped("install the cad extra (uv sync --extra cad)")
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
    base = f"/api/projects/{ctx.project_id}/files"
    cad = Cad(**draft.model_dump())
    if result.ok:
        cad.stl_url = f"{base}/enclosure.stl"
        cad.glb_url = f"{base}/enclosure.glb"
    else:
        cad.error = result.error
    return {"cad": cad}
