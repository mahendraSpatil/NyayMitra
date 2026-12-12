import logging
import re
import time

import httpx

from .base import LLMProvider, LLMResult, LLMUnavailable

logger = logging.getLogger("nyaymitra.llm")

_BARE_QUESTION_RE = re.compile(r"^\s*(?:QUESTION|Q):", re.MULTILINE)


def _trim_runaway_output(text: str, stop_strings: list[str], *, model_name: str) -> str:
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


_SENTENCE_END = re.compile(r"[.!?\u0964][\"')\]]*(?=\s|$)")


def cut_to_last_sentence(text: str) -> str:
    text = text.rstrip()
    ends = [m.end() for m in _SENTENCE_END.finditer(text)]
    if not ends or ends[-1] == len(text):
        return text
    return text[: ends[-1]] if ends[-1] >= len(text) * 0.4 else text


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
        if not url.startswith("https://") or url == self._discovered:
            return False
        logger.info("model address is now %s", url)
        self._discovered = url
        return True

    async def _post(self, path: str, payload: dict) -> httpx.Response:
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
        if self.stop:
            payload["stop"] = self.stop

        start = time.perf_counter()
        resp = await self._post("/v1/chat/completions", payload)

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
        if data.get("stopped_limit") or data.get("stop_type") == "limit":
            text = cut_to_last_sentence(text)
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
                return resp.json().get("status") == "ok"
        except (httpx.HTTPError, ValueError, AttributeError):
            return False
