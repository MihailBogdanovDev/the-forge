"""Byte fetchers for STEP downloads: real HTTP, offline, and a local-directory stand-in for demo/tests."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol
from urllib.parse import unquote, urlparse

import httpx


class FetchError(Exception):
    pass


class Fetcher(Protocol):
    async def get(self, url: str) -> bytes: ...


class HttpFetcher:
    def __init__(self, max_bytes: int = 40_000_000, timeout_s: float = 30):
        self.max_bytes = max_bytes
        self.timeout_s = timeout_s

    async def get(self, url: str) -> bytes:
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=self.timeout_s) as client:
                async with client.stream("GET", url) as resp:
                    if resp.status_code < 200 or resp.status_code >= 300:
                        raise FetchError(f"HTTP {resp.status_code}")
                    declared = resp.headers.get("content-length")
                    if declared and declared.isdigit() and int(declared) > self.max_bytes:
                        raise FetchError(f"download too large ({int(declared)} bytes, cap {self.max_bytes})")
                    buf = bytearray()
                    async for chunk in resp.aiter_bytes():
                        buf.extend(chunk)
                        if len(buf) > self.max_bytes:
                            raise FetchError(f"download too large (over {self.max_bytes} bytes)")
                    return bytes(buf)
        except FetchError:
            raise
        except httpx.HTTPError as e:
            raise FetchError(f"{type(e).__name__}: {e}") from e


class OfflineFetcher:
    async def get(self, url: str) -> bytes:
        raise FetchError("offline/demo mode")


class LocalDirFetcher:
    """Serves the file in `dir` named like the URL's last path segment."""

    def __init__(self, dir: Path):
        self.dir = Path(dir)

    async def get(self, url: str) -> bytes:
        name = unquote(urlparse(url).path.rsplit("/", 1)[-1])
        if not name or "/" in name or "\\" in name or name in (".", ".."):
            raise FetchError("offline/demo mode: no local file")
        f = self.dir / name
        if not f.is_file():
            raise FetchError(f"offline/demo mode: {name} not available locally")
        return f.read_bytes()
