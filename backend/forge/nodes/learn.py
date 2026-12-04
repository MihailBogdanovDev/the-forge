from .. import logbus
from ..linkcheck import check_links
from ..llm import MockLLM
from ..models import Learning
from ..prompts import SYSTEM_LEARN
from ._common import build_prompt


async def run(state, ctx) -> dict:
    _, prompt = build_prompt("learn", state, ctx.inventory)
    # No web search: Sonnet names well-known, long-lived resources; dead links are dropped afterwards.
    learning = await ctx.llm.structured(
        stage="learn", system=SYSTEM_LEARN, prompt=prompt, schema=Learning, effort="medium", step="extract",
    )
    if isinstance(ctx.llm, MockLLM):  # demo fixtures: never hit the network
        logbus.log("info", "learn: demo mode, link check skipped")
        return {"learning": learning}
    return {"learning": await check_links(learning)}
