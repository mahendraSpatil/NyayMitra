"""LocalLlamaProvider talking to a model on another machine (the team
laptop) behind a tunnel whose address changes: it reads the published
address, sends the API key, and follows the tunnel when it moves."""

import asyncio

import httpx
import pytest

from app.config import with_psycopg_driver
from app.llm.base import LLMUnavailable
from app.llm.local_llama import LocalLlamaProvider

DISCOVERY = "https://raw.githubusercontent.com/x/y/demo-server/llm.json"


class _Net:
    """Fake httpx.AsyncClient: `published` is what llm.json says; `alive`
    is the set of tunnel addresses that currently answer."""

    def __init__(self, published, alive):
        self.published = published
        self.alive = set(alive)
        self.posts = []  # (url, headers)

    def client(self, **_kwargs):
        net = self

        class C:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def get(self, url, params=None, headers=None):
                req = httpx.Request("GET", url)
                if url == DISCOVERY:
                    return httpx.Response(200, json={"url": net.published}, request=req)
                base = url.rsplit("/health", 1)[0]
                if base in net.alive:
                    return httpx.Response(200, json={"status": "ok"}, request=req)
                return httpx.Response(530, request=req)

            async def post(self, url, json, headers=None):
                net.posts.append((url, headers))
                req = httpx.Request("POST", url)
                base = url.rsplit("/", 1)[0]
                if base not in net.alive:
                    return httpx.Response(530, request=req)
                return httpx.Response(200, json={"content": "An answer.", "tokens_evaluated": 1,
                                                 "tokens_predicted": 1}, request=req)

        return C()


def _provider(**kw):
    return LocalLlamaProvider(base_url="http://127.0.0.1:8080", model_name="m", timeout_s=5, **kw)


def test_published_address_and_key_are_used(monkeypatch):
    net = _Net("https://a.trycloudflare.com", {"https://a.trycloudflare.com"})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", net.client)
    p = _provider(api_key="k1", discovery_url=DISCOVERY)
    r = asyncio.run(p.complete("hi"))
    assert r.text == "An answer."
    url, headers = net.posts[-1]
    assert url == "https://a.trycloudflare.com/completion"
    assert headers == {"Authorization": "Bearer k1"}
    assert asyncio.run(p.health()) is True


def test_follows_the_tunnel_when_it_moves(monkeypatch):
    net = _Net("https://a.trycloudflare.com", {"https://a.trycloudflare.com"})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", net.client)
    p = _provider(api_key="k1", discovery_url=DISCOVERY)
    asyncio.run(p.complete("hi"))
    # The laptop restarted: old tunnel gone, new one published.
    net.alive = {"https://b.trycloudflare.com"}
    net.published = "https://b.trycloudflare.com"
    r = asyncio.run(p.complete("hi again"))
    assert r.text == "An answer."
    assert net.posts[-1][0] == "https://b.trycloudflare.com/completion"


def test_laptop_off_reads_as_ai_offline(monkeypatch):
    net = _Net("https://a.trycloudflare.com", set())
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", net.client)
    p = _provider(discovery_url=DISCOVERY)
    with pytest.raises(LLMUnavailable):
        asyncio.run(p.complete("hi"))
    assert asyncio.run(p.health()) is False


def test_plain_http_in_the_published_file_is_ignored(monkeypatch):
    net = _Net("http://evil.example", {"http://evil.example"})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", net.client)
    p = _provider(discovery_url=DISCOVERY)
    assert p.base_url == "http://127.0.0.1:8080"
    asyncio.run(p._discover(force=True))
    assert p.base_url == "http://127.0.0.1:8080"


def test_no_key_sends_no_auth_header(monkeypatch):
    net = _Net("", {"http://127.0.0.1:8080"})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", net.client)
    asyncio.run(_provider().complete("hi"))
    assert net.posts[-1] == ("http://127.0.0.1:8080/completion", None)


@pytest.mark.parametrize("raw", ["postgres://u:p@h/db?sslmode=require", "postgresql://u:p@h/db?sslmode=require"])
def test_hosted_postgres_urls_get_the_driver(raw):
    assert with_psycopg_driver(raw) == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert with_psycopg_driver("postgresql+psycopg://x@h/d") == "postgresql+psycopg://x@h/d"
