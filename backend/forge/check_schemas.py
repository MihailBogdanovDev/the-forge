"""Check that every structured-output schema compiles on its routed model.

Sends one tiny streaming request per stage (max_tokens=64). Running out of tokens or failing to parse
the partial output means the grammar compiled (PASS); a 400 BadRequestError means it did not (FAIL).
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from .env import load_env
from .llm import _FALLBACK_KWARGS, is_mock_mode, model_for
from .models import Assessment, Bom, Brief, CadDraft, Design, Guide, Learning, PriorArt, Scene, Usage
from .pricing import cost_usd

# (stage, step, schema) for every structured() call in forge/nodes.
CHECKS: list[tuple[str, str, type]] = [
    ("intake", "", Brief),
    ("research", "extract", PriorArt),
    ("design", "", Design),
    ("source_parts", "extract", Bom),
    ("learn", "extract", Learning),
    ("scene", "", Scene),
    ("cad", "", CadDraft),
    ("assess", "", Assessment),
    ("guide", "", Guide),
]


def make_client():
    import anthropic

    return anthropic.AsyncAnthropic(max_retries=2)


async def check_one(client, model: str, schema: type) -> tuple[bool, str, Usage | None]:
    import anthropic

    try:
        async with client.beta.messages.stream(
            model=model, max_tokens=64, output_format=schema,
            messages=[{"role": "user", "content": "Reply with a minimal valid object."}],
            **_FALLBACK_KWARGS,
        ) as stream:
            async for _ in stream:
                pass
            msg = await stream.get_final_message()
    except anthropic.BadRequestError as exc:
        return False, str(exc)[:200], None
    except ValueError:  # truncated/unparseable partial output: the grammar compiled
        return True, "parse error (grammar compiled)", None
    u = getattr(msg, "usage", None)
    usage = Usage(input_tokens=getattr(u, "input_tokens", 0) or 0, output_tokens=getattr(u, "output_tokens", 0) or 0)
    return True, str(getattr(msg, "stop_reason", "") or ""), usage


async def run_checks(stages: list[str] | None = None) -> int:
    client = make_client()
    rows = [c for c in CHECKS if not stages or c[0] in stages]
    total = 0.0
    failed = 0
    print(f"{'stage':<14}{'model':<22}{'schema':<12}result")
    for stage, step, schema in rows:
        model = model_for(stage, step)
        ok, detail, usage = await check_one(client, model, schema)
        if usage is not None:
            total += cost_usd(model, usage) or 0.0
        failed += not ok
        print(f"{stage:<14}{model:<22}{schema.__name__:<12}{'PASS' if ok else 'FAIL'}" + ("" if ok else f"  {detail}"))
    print(f"estimated cost: ${total:.4f}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="forge-check-schemas", description=__doc__)
    ap.add_argument("--stages", help="comma-separated stages to check (default: all)")
    args = ap.parse_args(argv)
    load_env()
    if is_mock_mode():
        print("Mock mode is active (no API key or FORGE_MOCK set); nothing to check against the real API.")
        return 2
    stages = [s.strip() for s in args.stages.split(",") if s.strip()] if args.stages else None
    known = {c[0] for c in CHECKS}
    if stages and (bad := set(stages) - known):
        print(f"Unknown stage(s): {', '.join(sorted(bad))}. Known: {', '.join(c[0] for c in CHECKS)}")
        return 2
    return asyncio.run(run_checks(stages))


if __name__ == "__main__":
    sys.exit(main())
