"""Sandboxed execution of validated build123d scripts in a subprocess."""
from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from ..llm import StageSkipped
from .validate import validate_script

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def cad_available() -> bool:
    return importlib.util.find_spec("build123d") is not None


@dataclass
class CadRunResult:
    ok: bool
    stl_path: Path | None = None
    glb_path: Path | None = None
    lid_stl_path: Path | None = None
    lid_glb_path: Path | None = None
    error: str = ""


def _tail(text: str, limit: int = 1500) -> str:
    text = text.strip()
    return text if len(text) <= limit else "..." + text[-limit:]


async def run_cad(script: str, out_dir: Path, timeout: float = 60.0) -> CadRunResult:
    if not cad_available():
        raise StageSkipped("install the cad extra (uv sync --extra cad)")
    problems = validate_script(script)
    if problems:
        return CadRunResult(False, error="Script rejected: " + "; ".join(problems))

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    script_path = out_dir / "enclosure_script.py"
    script_path.write_text(script, encoding="utf-8")
    for name in ("enclosure.stl", "enclosure.glb", "lid.stl", "lid.glb"):  # never serve stale output
        (out_dir / name).unlink(missing_ok=True)

    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "forge.cad.harness", str(script_path), str(out_dir),
        cwd=str(out_dir), env=env,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return CadRunResult(False, error=f"CAD script timed out after {timeout:g} s")
    except asyncio.CancelledError:  # run stopped by the user: don't leave the child behind
        proc.kill()
        await proc.wait()
        raise

    if proc.returncode != 0:
        return CadRunResult(False, error=_tail(stderr.decode("utf-8", "replace")) or f"exit code {proc.returncode}")
    stl, glb = out_dir / "enclosure.stl", out_dir / "enclosure.glb"
    if not (stl.is_file() and glb.is_file()):
        return CadRunResult(False, error="CAD script ran but produced no STL/GLB files")
    lid_stl, lid_glb = out_dir / "lid.stl", out_dir / "lid.glb"
    has_lid = lid_stl.is_file() and lid_glb.is_file()
    return CadRunResult(
        True, stl_path=stl, glb_path=glb,
        lid_stl_path=lid_stl if has_lid else None, lid_glb_path=lid_glb if has_lid else None,
    )
