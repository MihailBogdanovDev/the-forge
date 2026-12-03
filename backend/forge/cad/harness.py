"""Subprocess entry point: python -m forge.cad.harness <script.py> <out_dir>

Runs an already-validated build123d script, calls build() and exports
enclosure.stl (mm, Z-up, for slicers) and enclosure.glb (rotated to Y-up, as glTF/three.js expect).
"""
from __future__ import annotations

import runpy
import sys
import traceback
from pathlib import Path


def main(script_path: str, out_dir: str) -> None:
    from build123d import Axis, export_gltf, export_stl

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    namespace = runpy.run_path(script_path, run_name="forge_cad_script")
    build = namespace.get("build")
    if not callable(build):
        raise RuntimeError("script does not define build()")
    part = build()
    if part is None:
        raise RuntimeError("build() returned None")
    if hasattr(part, "part"):  # a BuildPart builder was returned instead of its Part
        part = part.part
    export_stl(part, str(out / "enclosure.stl"))
    # build123d is Z-up; glTF is Y-up. Rotate only the GLB so STL stays print-oriented.
    export_gltf(part.rotate(Axis.X, -90), str(out / "enclosure.glb"), binary=True)


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except BaseException:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
