"""STEP/Shape -> GLB conversion (mm units, scene frame, recentred on the bbox centre)."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

from pydantic import BaseModel

TRI_BUDGET = 150_000
RESULT_SENTINEL = "@@FORGE_RESULT@@"  # keep in sync with _convert_worker.py
BACKEND_ROOT = Path(__file__).resolve().parents[2]
WORKER = Path(__file__).with_name("_convert_worker.py")


class ConvertError(RuntimeError):
    pass


class ConvertResult(BaseModel):
    bbox_mm: list[float]
    triangles: int
    warnings: list[str] = []


def _tmp_for(dst: Path) -> Path:
    return dst.with_name(f".{dst.stem}.{uuid.uuid4().hex[:8]}.tmp.glb")


def convert_shape_to_glb(shape, dst: Path, rotate_deg=(0, 0, 0), budget: int | None = None) -> ConvertResult:
    """In-process core for a build123d Shape/Compound (colours from `shape.color` are carried)."""
    from build123d import Unit  # noqa: PLC0415
    from build123d.exporters3d import _create_xde  # noqa: PLC0415

    from . import _core  # noqa: PLC0415

    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_for(dst)
    try:
        doc = _create_xde(shape, Unit.MM, auto_naming=False)
        res = _core.convert_doc(doc, tmp, rotate_deg, TRI_BUDGET if budget is None else budget)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return ConvertResult(**res)


def _worker_cmd(src: Path, dst: Path, rotate_deg, budget: int) -> list[str]:
    r = [float(v) for v in rotate_deg]
    return [sys.executable, str(WORKER), str(src), str(dst), "--rotate", *map(str, r), "--budget", str(budget)]


def _tail(text: str, limit: int = 1500) -> str:
    text = text.strip()
    return text if len(text) <= limit else "..." + text[-limit:]


async def convert_step(
    src: Path, dst: Path, rotate_deg: list[float] | None = None, timeout_s: float = 90, budget: int | None = None
) -> ConvertResult:
    """Convert in a subprocess (killed on timeout/cancel); dst is replaced atomically on success only."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_for(dst)
    cmd = _worker_cmd(Path(src), tmp, rotate_deg or [0, 0, 0], TRI_BUDGET if budget is None else budget)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise ConvertError(f"conversion timed out after {timeout_s:g} s") from None
        except asyncio.CancelledError:
            proc.kill()
            await proc.wait()
            raise
        if proc.returncode != 0:
            raise ConvertError(_tail(err.decode("utf-8", "replace")) or f"worker exit code {proc.returncode}")
        text = out.decode("utf-8", "replace")
        payloads = [s[len(RESULT_SENTINEL):] for s in (ln.strip() for ln in text.splitlines()) if s.startswith(RESULT_SENTINEL)]
        try:
            result = ConvertResult(**json.loads(payloads[-1]))
        except (IndexError, ValueError, TypeError) as exc:
            raise ConvertError(f"bad worker output: {_tail(out.decode('utf-8', 'replace'), 300)!r}") from exc
        if not tmp.is_file():
            raise ConvertError("worker produced no GLB")
        os.replace(tmp, dst)
        return result
    finally:
        tmp.unlink(missing_ok=True)
