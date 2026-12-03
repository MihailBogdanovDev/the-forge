"""Subprocess entry: STEP -> GLB. Prints one JSON line to stdout; errors go to stderr with a non-zero exit.

Usage: _convert_worker.py SRC DST [--rotate X Y Z] [--budget N]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--rotate", nargs=3, type=float, default=[0.0, 0.0, 0.0])
    ap.add_argument("--budget", type=int, default=150_000)
    args = ap.parse_args(argv)

    # OCCT prints progress banners on stdout: route fd 1 to stderr while it runs, keep the JSON line clean.
    sys.stdout.flush()
    saved = os.dup(1)
    os.dup2(2, 1)
    try:
        from forge.partlib import _core  # noqa: PLC0415 (heavy import, keep after fd swap)

        doc = _core.read_step_doc(Path(args.src))
        result = _core.convert_doc(doc, Path(args.dst), args.rotate, args.budget)
    except Exception as exc:  # noqa: BLE001
        os.dup2(saved, 1)
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    os.dup2(saved, 1)
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
