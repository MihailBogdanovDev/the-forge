"""Per-project run log: ContextVars for the current log and stage, JSONL persistence, SSE emit."""
from __future__ import annotations

import asyncio
import json
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Awaitable, Callable, Iterator

from .models import LogEntry, Usage

Emit = Callable[[dict], Awaitable[None]]

_current_log: ContextVar["ProjectLog | None"] = ContextVar("forge_project_log", default=None)
_current_stage: ContextVar[str | None] = ContextVar("forge_stage", default=None)
_current_usage: ContextVar[Usage | None] = ContextVar("forge_stage_usage", default=None)


def _log_path(store, project_id: str):
    return store.project_dir(project_id) / "log.jsonl"


def read_log(store, project_id: str) -> list[LogEntry]:
    path = _log_path(store, project_id)
    if not path.is_file():
        return []
    out: list[LogEntry] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(LogEntry.model_validate_json(line))
            except ValueError:
                continue  # a torn last line after a crash
    return out


class ProjectLog:
    """Appends entries to log.jsonl and emits them as SSE `log` events. seq continues from the file."""

    def __init__(self, store, project_id: str, emit: Emit | None = None):
        self.path = _log_path(store, project_id)
        self.emit = emit
        self.seq = max((e.seq for e in read_log(store, project_id)), default=0)
        self._pending: list[asyncio.Task] = []

    def write(self, level: str, msg: str, stage: str | None = None, data: dict | None = None) -> LogEntry:
        self.seq += 1
        entry = LogEntry(
            seq=self.seq, ts=datetime.now(timezone.utc), stage=stage, level=level, msg=msg, data=data or {}
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(entry.model_dump_json() + "\n")
        if self.emit is not None:
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return entry
            payload = {"type": "log", **json.loads(entry.model_dump_json())}
            self._pending.append(asyncio.ensure_future(self.emit(payload)))
        return entry

    def log(self, level: str, msg: str, **data) -> LogEntry:
        return self.write(level, msg, _current_stage.get(), data)

    async def flush(self) -> None:
        """Wait until every queued SSE emit has been delivered."""
        pending, self._pending = self._pending, []
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)


def log(level: str, msg: str, **data) -> None:
    """Log to the current project run; a no-op outside one."""
    plog = _current_log.get()
    if plog is not None:
        plog.log(level, msg, **data)


@contextmanager
def use_project_log(plog: ProjectLog | None) -> Iterator[None]:
    token = _current_log.set(plog)
    try:
        yield
    finally:
        _current_log.reset(token)


@contextmanager
def use_stage(name: str) -> Iterator[Usage]:
    """Set the current stage; yields the Usage accumulator for LLM calls made inside."""
    usage = Usage()
    t1, t2 = _current_stage.set(name), _current_usage.set(usage)
    try:
        yield usage
    finally:
        _current_stage.reset(t1)
        _current_usage.reset(t2)


def add_usage(usage: Usage) -> None:
    """Accumulate into the current stage's usage (no-op outside a stage)."""
    acc = _current_usage.get()
    if acc is not None:
        acc.add(usage)
