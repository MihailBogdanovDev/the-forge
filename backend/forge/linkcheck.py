"""Drop dead links: async HEAD/GET checks with httpx. Only clear failures (404/410, DNS, connection) drop a link."""
from __future__ import annotations

import asyncio
from typing import Literal

import httpx

from . import logbus
from .models import Learning

Verdict = Literal["ok", "dead", "unverified"]
USER_AGENT = "Mozilla/5.0 (TheForge link check)"
TIMEOUT_S = 6.0
CONCURRENCY = 8
_DEAD = {404, 410}
_RETRY_WITH_GET = {400, 403, 405}


async def check_url(client: httpx.AsyncClient, url: str) -> Verdict:
    if not url.lower().startswith(("http://", "https://")):
        return "dead"
    try:
        resp = await client.head(url)
        if resp.status_code in _RETRY_WITH_GET:
            resp = await client.get(url)
    except (httpx.ConnectError, httpx.InvalidURL, httpx.UnsupportedProtocol, httpx.TooManyRedirects):
        return "dead"  # DNS failure, refused connection, bad URL, redirect loop
    except httpx.TimeoutException:
        return "unverified"
    except httpx.HTTPError:
        return "dead"
    code = resp.status_code
    if code in _DEAD:
        return "dead"
    if code < 400:
        return "ok"
    return "unverified"  # 400/401/403/429/5xx: the site may just dislike bots


async def check_links(learning: Learning, transport: httpx.AsyncBaseTransport | None = None) -> Learning:
    """A copy of `learning` without dead links (topics keep their other resources)."""
    urls = sorted({r.url for t in learning.topics for r in t.resources})
    sem = asyncio.Semaphore(CONCURRENCY)
    verdicts: dict[str, Verdict] = {}
    async with httpx.AsyncClient(
        follow_redirects=True, timeout=TIMEOUT_S, transport=transport, headers={"User-Agent": USER_AGENT},
    ) as client:
        async def one(url: str) -> None:
            async with sem:
                verdicts[url] = await check_url(client, url)

        await asyncio.gather(*(one(u) for u in urls))
    out = learning.model_copy(deep=True)
    total = dropped = 0
    for t in out.topics:
        total += len(t.resources)
        kept = [r for r in t.resources if verdicts.get(r.url) != "dead"]
        dropped += len(t.resources) - len(kept)
        t.resources = kept
    for url, v in verdicts.items():
        if v == "unverified":
            logbus.log("info", f"learn: could not verify {url} (kept)")
    verified = sum(1 for v in verdicts.values() if v == "ok")
    logbus.log("info", f"learn: {total} links, {verified} verified, {dropped} dropped")
    return out
