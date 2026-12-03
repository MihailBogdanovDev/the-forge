"""Pipeline nodes. Each module exports `async def run(state, ctx) -> dict`."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable

from ..llm import LLM
from ..models import Inventory, StageStatus
from ..store import Store

Emit = Callable[[str, StageStatus], Awaitable[None]]


@dataclass
class NodeCtx:
    llm: LLM
    store: Store
    project_id: str
    inventory: Inventory
    emit: Emit
