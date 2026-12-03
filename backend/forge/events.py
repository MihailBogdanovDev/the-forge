"""In-process pub/sub keyed by project id (one asyncio.Queue per subscriber)."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import AsyncIterator


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    async def publish(self, project_id: str, event: dict) -> None:
        for q in list(self._subs.get(project_id, ())):
            q.put_nowait(event)

    def subscribe(self, project_id: str) -> AsyncIterator[dict]:
        # Register immediately (not on first iteration) so no event is missed between
        # subscribing and reading the current project state.
        q: asyncio.Queue = asyncio.Queue()
        self._subs[project_id].add(q)

        async def gen() -> AsyncIterator[dict]:
            try:
                while True:
                    yield await q.get()
            finally:
                self._subs[project_id].discard(q)
                if not self._subs[project_id]:
                    self._subs.pop(project_id, None)

        return gen()
