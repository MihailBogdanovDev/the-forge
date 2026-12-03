"""forge-partlib: maintain the part-model library (index, prefetch, add, credits)."""
from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import re
import shutil
import sys
import time
from pathlib import Path

import httpx

from .cache import PartlibCache, default_cache
from .kicad_index import INDEX_PATH

TREE_URL = (
    "https://gitlab.com/api/v4/projects/kicad%2Flibraries%2Fkicad-packages3D/repository/tree"
    "?recursive=true&per_page=100&pagination=keyset"
)
USER_AGENT = "the-forge-partlib"
_STEP_RE = re.compile(r"^([^/]+)\.3dshapes/([^/]+)\.step$", re.IGNORECASE)
_NEXT_RE = re.compile(r'<([^>]+)>\s*;\s*rel="next"')


def _get(client: httpx.Client, url: str, retries: int = 4, sleep=time.sleep) -> httpx.Response:
    for attempt in range(retries + 1):
        try:
            resp = client.get(url)
        except httpx.TransportError:
            if attempt == retries:
                raise
        else:
            if resp.status_code not in (429, 500, 502, 503, 504):
                resp.raise_for_status()
                return resp
            if attempt == retries:
                resp.raise_for_status()
        sleep(min(2 ** attempt, 20))
    raise RuntimeError("unreachable")


def fetch_index(client: httpx.Client, sleep=time.sleep) -> dict[str, list[str]]:
    libs: dict[str, set[str]] = {}
    url: str | None = TREE_URL
    page = 1
    seen: set[str] = set()
    while url and url not in seen:
        seen.add(url)
        resp = _get(client, url, sleep=sleep)
        for item in resp.json():
            if item.get("type") != "blob":
                continue
            m = _STEP_RE.match(item.get("path", ""))
            if m:
                libs.setdefault(m.group(1), set()).add(m.group(2))
        nxt = _NEXT_RE.search(resp.headers.get("link", ""))
        if nxt:
            url = nxt.group(1)
        elif resp.headers.get("x-next-page"):  # keyset unsupported: page-number pagination
            page = int(resp.headers["x-next-page"])
            url = TREE_URL.replace("&pagination=keyset", "") + f"&page={page}"
        else:
            url = None
    return {lib: sorted(names) for lib, names in sorted(libs.items())}


def cmd_index(args, client: httpx.Client | None = None) -> int:
    out = Path(args.out) if args.out else INDEX_PATH
    own = client is None
    client = client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    try:
        libs = fetch_index(client)
    finally:
        if own:
            client.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump({"libs": libs}, f, separators=(",", ":"))
    print(f"{len(libs)} libraries, {sum(len(v) for v in libs.values())} models -> {out} ({out.stat().st_size} bytes)")
    return 0


def cmd_prefetch(args, cache: PartlibCache | None = None, fetcher=None) -> int:
    from .catalog import load_catalog  # noqa: PLC0415
    from .fetch import HttpFetcher  # noqa: PLC0415
    from .match import Candidate  # noqa: PLC0415
    from .resolve import materialize  # noqa: PLC0415

    cache = cache or default_cache()
    fetcher = fetcher or HttpFetcher()
    wanted = {k.strip() for k in (args.keys or "").split(",") if k.strip()}
    entries = [e for e in load_catalog() if not wanted or e.key in wanted]
    failures = 0

    async def one(e) -> None:
        nonlocal failures
        if e.tier == "library":
            c = Candidate(tier="library", key=e.key, source="script", location=e.key, entry=e)
        elif e.source_url:
            c = Candidate(tier="vendor", key=e.key, source="url", location=e.source_url, entry=e)
        else:
            print(f"{e.key}\t{e.tier}\tskipped: no source_url")
            return
        try:
            meta = await materialize(c, cache, fetcher)
            bbox = "x".join(f"{v:.1f}" for v in meta["bbox_mm"])
            warn = f" warnings: {'; '.join(meta['warnings'])}" if meta.get("warnings") else ""
            print(f"{e.key}\t{e.tier}\t{bbox} mm\t{meta['triangles']} tris{warn}")
        except Exception as exc:  # noqa: BLE001  continue on errors
            failures += 1
            msg = str(exc).strip().splitlines()[0][:200] if str(exc).strip() else type(exc).__name__
            print(f"{e.key}\t{e.tier}\tERROR: {msg}")

    async def main() -> None:
        for e in entries:
            await one(e)

    asyncio.run(main())
    print(f"{len(entries) - failures}/{len(entries)} ok")
    return 0


def cmd_add(args, cache: PartlibCache | None = None) -> int:
    cache = cache or default_cache()
    src = Path(args.file)
    if not src.is_file():
        print(f"no such file: {src}", file=sys.stderr)
        return 1
    key = re.sub(r"[^a-z0-9_.-]", "", args.key.strip().lower().replace(" ", "_"))
    if not key:
        print("invalid --key", file=sys.stderr)
        return 1
    cache.user_dir.mkdir(parents=True, exist_ok=True)
    dst = cache.user_dir / f"{key}.step"
    shutil.copyfile(src, dst)
    print(f"added {dst}")
    return 0


def cmd_credits(args, cache: PartlibCache | None = None) -> int:
    cache = cache or default_cache()
    rows = []
    for p in sorted((cache.root / "meta").glob("*/*.json")):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rows.append(m)
    lines = ["# Part model credits", "", "| Key | Tier | License | Attribution | Source |", "|---|---|---|---|---|"]
    for m in sorted(rows, key=lambda m: (m.get("tier", ""), m.get("key", ""))):
        cell = lambda k: str(m.get(k) or "").replace("|", "\\|")  # noqa: E731
        lines.append(f"| {cell('key')} | {cell('tier')} | {cell('license')} | {cell('attribution')} | {cell('source_url')} |")
    out = cache.root / "ATTRIBUTION.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} models)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="forge-partlib", description="Manage The Forge part-model library.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("index", help="regenerate the KiCad 3D model index from GitLab")
    p.add_argument("--out", help=f"output path (default {INDEX_PATH})")
    p = sub.add_parser("prefetch", help="download and convert catalog entries into the cache")
    p.add_argument("--all", action="store_true", help="all catalog entries (default)")
    p.add_argument("--keys", help="comma-separated catalog keys")
    p = sub.add_parser("add", help="add a STEP file to the user drop-in folder")
    p.add_argument("file")
    p.add_argument("--key", required=True)
    sub.add_parser("credits", help="write ATTRIBUTION.md for every cached model")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return {"index": cmd_index, "prefetch": cmd_prefetch, "add": cmd_add, "credits": cmd_credits}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
