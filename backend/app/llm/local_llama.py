"""Talks to a locally-hosted llama-server instance (see README_chat.md)
over its OpenAI-compatible /v1/chat/completions endpoint. Never streams
(stream: False, always) — /chat only ever sends a reply after
verify_draft has run over the full text, so a partial, unverified
streamed token is never something the client can see.
"""

import logging
import re
import time

import httpx

from .base import LLMProvider, LLMResult, LLMUnavailable

logger = logging.getLogger("nyaymitra.llm")

# Matches "QUESTION:" or the shorthand "Q:" at the start of a line — the
# shape of the model inventing and answering its own follow-up turns, as
# opposed to either substring appearing mid-sentence in a legitimate
# answer. "Q:" was added after live testing against the real model with
# a real (longer, document-grounded) prompt: the QUESTION:/stop-array
# fix alone stopped a short prompt cleanly but not this one — with more
# context to work with, the model invented "Q: ...\nA: ..." pairs
# instead, a related but distinct pattern neither the stop array nor the
# original QUESTION:-only check caught.
_BARE_QUESTION_RE = re.compile(r"^\s*(?:QUESTION|Q):", re.MULTILINE)


def _trim_runaway_output(text: str, stop_strings: list[str], *, model_name: str) -> str:
    """Defensive trim for when llama-server's own stop-sequence handling
    (the "stop" array in the request payload) doesn't cut cleanly — this
    varies between llama.cpp builds. Cuts at the earliest occurrence of
    any configured stop string, or of a bare "QUESTION:"/"Q:" line
    (checked unconditionally, not only when one of those happens to be a
    configured stop), whichever comes first.

    If the stop array is doing its job, this should never actually fire.
    Logged at warning level specifically so a silent regression — a
    llama.cpp update that changes stop-token behavior, say — is visible
    instead of quietly eating extra tokens off every reply forever.
    """
    cut_at = len(text)

    for stop in stop_strings:
        if not stop:
            continue
        idx = text.find(stop)
        if idx != -1 and idx < cut_at:
            cut_at = idx

    question_match = _BARE_QUESTION_RE.search(text)
    if question_match is not None and question_match.start() < cut_at:
        cut_at = question_match.start()

    if cut_at >= len(text):
        return text.strip()

    trimmed = text[:cut_at].rstrip()
    logger.warning(
        "local LLM output required defensive trimming (model=%s, dropped %d of %d chars) "
        "— the stop-sequence array may not be working as expected",
        model_name,
        len(text) - len(trimmed),
        len(text),
    )
    return trimmed


# A tunnel that has gone away: no such host / refused, or Cloudflare's
# 530/502 for a quick tunnel that no longer exists.
_GONE_STATUS = {502, 530}
_DISCOVERY_MAX_AGE_S = 120


class LocalLlamaProvider(LLMProvider):
    name = "local"

    def __init__(
        self,
        base_url: str,
        model_name: str,
        timeout_s: float,
        stop: list[str] | None = None,
        api_key: str = "",
        discovery_url: str = "",
    ):
        self._static_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout = httpx.Timeout(timeout_s, connect=5.0)
        self.stop = stop or []
        # The model can run on another machine (the team laptop) behind a
        # tunnel whose address changes on every restart. That machine
        # publishes {"url": "https://..."} at discovery_url
        # (demo/start_ai_node.ps1); this provider reads it, re-reads it
        # when the tunnel stops answering, and sends api_key, which
        # llama-server checks (--api-key), so only this backend can use it.
        self.api_key = api_key
        self.discovery_url = discovery_url
        self._discovered: str | None = None
        self._discovered_at = 0.0

    @property
    def base_url(self) -> str:
        return self._discovered or self._static_url

    def _auth(self) -> dict:
        return {"headers": {"Authorization": f"Bearer {self.api_key}"}} if self.api_key else {}

    async def _discover(self, force: bool = False) -> bool:
        """Re-reads the published address. True if it changed."""
        if not self.discovery_url:
            return False
        if not force and self._discovered and time.monotonic() - self._discovered_at < _DISCOVERY_MAX_AGE_S:
            return False
        self._discovered_at = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(self.discovery_url, params={"t": int(time.time())})
            url = str(resp.json().get("url", "")).rstrip("/") if resp.status_code == 200 else ""
        except (httpx.HTTPError, ValueError, AttributeError):
            return False
        # Only ever an https address: a bad file must not point us at plain http.
        if not url.startswith("https://") or url == self._discovered:
            return False
        logger.info("model address is now %s", url)
        self._discovered = url
        return True

    async def _post(self, path: str, payload: dict) -> httpx.Response:
        """POST to the model; if its tunnel has moved, look the address up
        again and retry once."""
        await self._discover()
        for attempt in (1, 2):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(f"{self.base_url}{path}", json=payload, **self._auth())
                if resp.status_code in _GONE_STATUS and attempt == 1 and await self._discover(force=True):
                    continue
                resp.raise_for_status()
                return resp
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                if attempt == 1 and await self._discover(force=True):
                    continue
                raise LLMUnavailable(f"Local model at {self.base_url} failed: {exc}") from exc
            except httpx.HTTPError as exc:
                raise LLMUnavailable(f"Local model at {self.base_url} failed: {exc}") from exc
        raise LLMUnavailable(f"Local model at {self.base_url} is not reachable")

    async def generate(self, messages, *, max_tokens=400, temperature=0.2) -> LLMResult:
        payload = {
            "model": self.model_name,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        # Omitted entirely (not sent as []) when LLM_STOP is empty — an
        # explicit choice to test llama-server's own default handling,
        # not indistinguishable from "no override configured".
        if self.stop:
            payload["stop"] = self.stop

        start = time.perf_counter()
        resp = await self._post("/v1/chat/completions", payload)

        # Whatever answered must actually be llama-server. Something else on
        # the same port (seen: an Adminer container on 8080 returning its
        # HTML login page with a 200) must read as "AI offline" (503), not
        # crash /chat with a 500.
        try:
            data = resp.json()
            usage = data.get("usage") or {}
            raw_text = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMUnavailable(
                f"{self.base_url} answered, but not like llama-server "
                f"(content-type {resp.headers.get('content-type')!r}) — is another app on that port?"
            ) from exc
        text = _trim_runaway_output(raw_text, self.stop, model_name=self.model_name).strip()

        return LLMResult(
            text=text,
            model=f"local:{self.model_name}",
            latency_ms=int((time.perf_counter() - start) * 1000),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
        )

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int = 400,
        temperature: float = 0.2,
        stop: list[str] | None = None,
        repeat_penalty: float | None = None,
    ) -> LLMResult:
        """llama-server's native /completion endpoint: the prompt goes in
        exactly as written, with no chat template. Required for models
        trained on a raw format (nyaymitra-v2: Alpaca) whose GGUF carries no
        chat template — /v1/chat/completions would wrap the text in
        llama-server's default (ChatML-like) template, a format the model
        never saw, which is what made answers repeat the question and run
        on. The BOS token is added by llama-server itself.
        """
        stop_list = stop if stop is not None else self.stop
        payload = {
            "prompt": prompt,
            "n_predict": max_tokens,
            "temperature": temperature,
            "stream": False,
            "cache_prompt": True,
        }
        if stop_list:
            payload["stop"] = stop_list
        if repeat_penalty is not None:
            payload["repeat_penalty"] = repeat_penalty
            payload["repeat_last_n"] = 128

        start = time.perf_counter()
        resp = await self._post("/completion", payload)

        try:
            data = resp.json()
            raw_text = data["content"]
            if not isinstance(raw_text, str):
                raise TypeError("content is not text")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMUnavailable(
                f"{self.base_url} answered, but not like llama-server "
                f"(content-type {resp.headers.get('content-type')!r}) — is another app on that port?"
            ) from exc
        text = _trim_runaway_output(raw_text, stop_list or [], model_name=self.model_name).strip()
        return LLMResult(
            text=text,
            model=f"local:{self.model_name}",
            latency_ms=int((time.perf_counter() - start) * 1000),
            prompt_tokens=data.get("tokens_evaluated"),
            completion_tokens=data.get("tokens_predicted"),
        )

    async def health(self) -> bool:
        await self._discover()
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/health", **self._auth())
                if resp.status_code in _GONE_STATUS and await self._discover(force=True):
                    resp = await client.get(f"{self.base_url}/health", **self._auth())
                if resp.status_code != 200:
                    return False
                # llama-server answers {"status": "ok"}; any other app that
                # happens to return 200 on /health is not the model.
                return resp.json().get("status") == "ok"
        except (httpx.HTTPError, ValueError, AttributeError):
            return False
