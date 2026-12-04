import httpx

from forge import linkcheck
from forge.models import Inventory, Learning, LearningResource, LearningTopic
from forge.nodes import learn


def _learning(*urls):
    return Learning(topics=[LearningTopic(topic="t", why_it_matters="w", resources=[
        LearningResource(title=u, url=u, kind="docs") for u in urls])])


def _transport(table, calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append((request.method, str(request.url)))
        v = table[request.url.host + request.url.path]
        if isinstance(v, Exception):
            raise v
        if request.method == "HEAD" and isinstance(v, tuple):  # (head status, get status)
            return httpx.Response(v[0])
        return httpx.Response(v[1] if isinstance(v, tuple) else v)
    return httpx.MockTransport(handler)


async def test_drops_dead_keeps_unverified():
    table = {
        "a.com/ok": 200, "a.com/gone": 404, "a.com/removed": 410, "a.com/limited": 429, "a.com/err": 503,
        "a.com/nohead": (405, 200), "a.com/nohead404": (405, 404),
        "nodns.example/x": httpx.ConnectError("dns"), "a.com/slow": httpx.ReadTimeout("slow"),
    }
    urls = ["https://" + k for k in table]
    calls = []
    out = await linkcheck.check_links(_learning(*urls), transport=_transport(table, calls))
    kept = {r.url for r in out.topics[0].resources}
    assert kept == {"https://a.com/ok", "https://a.com/limited", "https://a.com/err", "https://a.com/nohead",
                    "https://a.com/slow"}
    assert ("GET", "https://a.com/nohead") in calls and ("GET", "https://a.com/ok") not in calls


async def test_follows_redirects_and_rejects_non_http():
    def handler(request):
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "https://a.com/new"})
        return httpx.Response(200)
    out = await linkcheck.check_links(_learning("https://a.com/old", "ftp://a.com/x"), transport=httpx.MockTransport(handler))
    assert [r.url for r in out.topics[0].resources] == ["https://a.com/old"]


async def test_node_uses_single_structured_call_and_checks(monkeypatch):
    seen = {}

    class LLM:
        async def structured(self, **kw):
            seen.update(kw)
            return _learning("https://a.com/ok", "https://a.com/gone")

        async def research(self, **kw):
            raise AssertionError("no web search expected")

    real = linkcheck.check_links
    table = {"a.com/ok": 200, "a.com/gone": 404}

    async def patched(learning):
        return await real(learning, transport=_transport(table))
    monkeypatch.setattr(learn, "check_links", patched)

    class Ctx:
        llm, inventory = LLM(), Inventory()

    out = await learn.run({"prompt": "p"}, Ctx())
    assert seen["stage"] == "learn" and seen["step"] == "extract"
    assert [r.url for r in out["learning"].topics[0].resources] == ["https://a.com/ok"]
