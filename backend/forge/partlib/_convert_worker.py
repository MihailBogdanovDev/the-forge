"""Subprocess entry: STEP -> GLB. Prints one JSON line to stdout; errors go to stderr with a non-zero exit.

Usage: _convert_worker.py SRC DST [--rotate X Y Z] [--budget N]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


RESULT_SENTINEL = "@@FORGE_RESULT@@"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--rotate", nargs=3, type=float, default=[0.0, 0.0, 0.0])
    ap.add_argument("--budget", type=int, default=150_000)
    args = ap.parse_args(argv)

    # OCCT prints messages on stdout (C++ streams, possibly buffered until exit). Point fd 1 at stderr for the
    # whole process lifetime and emit the result on a private dup of the real stdout, behind a sentinel.
    sys.stdout.flush()
    real_out = os.dup(1)
    os.dup2(2, 1)
    try:
        from forge.partlib import _core  # noqa: PLC0415 (heavy import, keep after fd swap)

        doc = _core.read_step_doc(Path(args.src))
        result = _core.convert_doc(doc, Path(args.dst), args.rotate, args.budget)
    except Exception as exc:  # noqa: BLE001
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    sys.stderr.flush()
    os.write(real_out, (RESULT_SENTINEL + " " + json.dumps(result) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
