from ..cad.runner import cad_available, run_cad
from ..llm import StageSkipped
from ..models import Cad, CadDraft
from ._common import build_prompt


async def run(state, ctx) -> dict:
    if not cad_available():
        raise StageSkipped("install the cad extra (uv sync --extra cad)")
    system, prompt = build_prompt("cad", state, ctx.inventory)
    out_dir = ctx.store.cad_dir(ctx.project_id)
    draft = await ctx.llm.structured(stage="cad", system=system, prompt=prompt, schema=CadDraft, effort="medium")
    result = await run_cad(draft.script, out_dir)
    if not result.ok:  # one retry: feed the error back
        retry = (
            f"{prompt}\n\n# Your previous script failed\n```python\n{draft.script}\n```\n"
            f"Error:\n{result.error}\n\nReturn a corrected script."
        )
        draft = await ctx.llm.structured(stage="cad", system=system, prompt=retry, schema=CadDraft, effort="medium")
        result = await run_cad(draft.script, out_dir)
    base = f"/api/projects/{ctx.project_id}/files"
    cad = Cad(**draft.model_dump())
    if result.ok:
        cad.stl_url = f"{base}/enclosure.stl"
        cad.glb_url = f"{base}/enclosure.glb"
    else:
        cad.error = result.error
    return {"cad": cad}
