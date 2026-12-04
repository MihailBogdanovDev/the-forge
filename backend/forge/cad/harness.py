"""Subprocess entry point: python -m forge.cad.harness <script.py> <out_dir>

Runs an already-validated build123d script, calls build() and exports
enclosure.stl (mm, Z-up, for slicers) and enclosure.glb (export_gltf itself converts Z-up to Y-up, as glTF/three.js expect; no manual rotation).
build() may return one Part (base only) or {"base": Part, "lid": Part}; a lid is exported as lid.stl / lid.glb.
"""
from __future__ import annotations

import runpy
import sys
import traceback
from pathlib import Path


def main(script_path: str, out_dir: str) -> None:
    from build123d import export_gltf, export_stl

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    namespace = runpy.run_path(script_path, run_name="forge_cad_script")
    build = namespace.get("build")
    if not callable(build):
        raise RuntimeError("script does not define build()")
    result = build()
    if result is None:
        raise RuntimeError("build() returned None")
    if isinstance(result, dict):  # {"base": Part, "lid": Part}
        if "base" not in result:
            raise RuntimeError('build() returned a dict without a "base" part')
        parts = {"enclosure": result["base"], "lid": result.get("lid")}
    else:
        parts = {"enclosure": result, "lid": None}
    for name, part in parts.items():
        if part is None:
            continue
        if hasattr(part, "part"):  # a BuildPart builder was returned instead of its Part
            part = part.part
        export_stl(part, str(out / f"{name}.stl"))
        # export_gltf itself converts build123d Z-up to glTF Y-up (do NOT rotate again); STL stays Z-up for slicers.
        export_gltf(part, str(out / f"{name}.glb"), binary=True)


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except BaseException:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
