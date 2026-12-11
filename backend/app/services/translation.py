"""English -> Hindi / Marathi translation of chat answers, via Bhashini
(the Government of India's language platform, ULCA pipeline API).

Why translate instead of asking the model for Hindi/Marathi: the team's
model (nyaymitra-v2) writes good English and poor Hindi/Marathi, so the
prompt keeps it in English (app/llm/prompts.py) and the finished, checked
answer is translated here. The English original is returned too, so the
reader can compare.

Two calls, as Bhashini documents them:
  1. config: POST getModelsPipeline with the account's userID + ulcaApiKey
     -> which service translates en->hi (or en->mr), the compute URL and a
     short-lived inference key. Cached per language for an hour.
  2. compute: POST that URL with the inference key -> the translation.
Newer Bhashini accounts also get the inference key directly (shown with
the API key on My Profile); with only that key set, step 1 is skipped and
the compute call goes straight to Dhruva with IndicTrans2.

Failure is never silent and never fatal: any problem raises
TranslationFailed, and /chat then returns the English answer with
translationFailed=true so the app says so.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

import httpx

CONFIG_URL = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
DHRUVA_URL = "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"
DEFAULT_SERVICE_ID = "ai4bharat/indictrans-v2-all-gpu--t4"
# MeitY's public pipeline (IndicTrans translation among others).
DEFAULT_PIPELINE_ID = "64392f96daac500b55c543cd"
SUPPORTED_TARGETS = ("hi", "mr")
# IndicTrans works sentence by sentence; long inputs get cut. Sentences
# are grouped up to this many characters per input item.
_MAX_CHUNK = 400
_CONFIG_TTL_S = 3600


class TranslationFailed(Exception):
    pass


@dataclass
class _Route:
    url: str
    header_name: str
    header_value: str
    service_id: str
    fetched_at: float


def split_for_translation(text: str) -> list[list[str]]:
    """Paragraphs, each split into sentence groups of at most _MAX_CHUNK
    characters. Section numbers like "Section 437." or "Rs. 500" don't
    end a sentence."""
    paragraphs = []
    for para in re.split(r"\n\s*\n|\n", text.strip()):
        para = para.strip()
        if not para:
            continue
        sentences = re.split(r"(?<=[.?!])\s+(?=[A-Z0-9\"'(])", para)
        merged: list[str] = []
        for s in sentences:
            if merged and re.search(r"\b(Rs|No|Sec|Mr|Mrs|Dr|vs|u/s|S)\.$", merged[-1]):
                merged[-1] = f"{merged[-1]} {s}"
            else:
                merged.append(s)
        chunks: list[str] = []
        for s in merged:
            if chunks and len(chunks[-1]) + 1 + len(s) <= _MAX_CHUNK:
                chunks[-1] = f"{chunks[-1]} {s}"
            else:
                chunks.append(s)
        paragraphs.append(chunks)
    return paragraphs


class BhashiniTranslator:
    def __init__(
        self,
        *,
        user_id: str = "",
        api_key: str = "",
        inference_key: str = "",
        service_id: str = DEFAULT_SERVICE_ID,
        pipeline_id: str = DEFAULT_PIPELINE_ID,
        timeout_s: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.user_id = user_id
        self.api_key = api_key
        self.inference_key = inference_key
        self.service_id = service_id
        self.pipeline_id = pipeline_id
        self.timeout_s = timeout_s
        self._transport = transport
        self._routes: dict[str, _Route] = {}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout_s, transport=self._transport)

    def _direct_route(self) -> _Route:
        if not self.inference_key:
            raise TranslationFailed("No Bhashini inference key")
        return _Route(DHRUVA_URL, "Authorization", self.inference_key, self.service_id, time.monotonic())

    async def _route(self, target: str, *, force: bool = False) -> _Route:
        if not (self.user_id and self.api_key):
            return self._direct_route()
        try:
            return await self._config_route(target, force=force)
        except TranslationFailed:
            if self.inference_key:
                return self._direct_route()
            raise

    async def _config_route(self, target: str, *, force: bool = False) -> _Route:
        cached = self._routes.get(target)
        if cached and not force and time.monotonic() - cached.fetched_at < _CONFIG_TTL_S:
            return cached
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "translation",
                    "config": {"language": {"sourceLanguage": "en", "targetLanguage": target}},
                }
            ],
            "pipelineRequestConfig": {"pipelineId": self.pipeline_id},
        }
        headers = {"userID": self.user_id, "ulcaApiKey": self.api_key}
        try:
            async with self._client() as client:
                response = await client.post(CONFIG_URL, json=payload, headers=headers)
        except httpx.HTTPError as e:
            raise TranslationFailed(f"Bhashini config call failed: {type(e).__name__}") from e
        if response.status_code != 200:
            raise TranslationFailed(f"Bhashini config call returned {response.status_code}")
        try:
            data = response.json()
            endpoint = data["pipelineInferenceAPIEndPoint"]
            key = endpoint["inferenceApiKey"]
            service_id = None
            for task in data["pipelineResponseConfig"]:
                if task.get("taskType") != "translation":
                    continue
                for option in task["config"]:
                    lang = option["language"]
                    if lang.get("sourceLanguage") == "en" and lang.get("targetLanguage") == target:
                        service_id = option["serviceId"]
                        break
                if service_id:
                    break
            if not service_id:
                raise KeyError("no en->%s translation service" % target)
            route = _Route(
                url=endpoint["callbackUrl"],
                header_name=key["name"],
                header_value=key["value"],
                service_id=service_id,
                fetched_at=time.monotonic(),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise TranslationFailed(f"Unexpected Bhashini config response: {e}") from e
        if not route.url.startswith("https://"):
            raise TranslationFailed("Bhashini compute URL is not https")
        self._routes[target] = route
        return route

    async def _compute(self, route: _Route, target: str, pieces: list[str]) -> httpx.Response:
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "translation",
                    "config": {
                        "language": {"sourceLanguage": "en", "targetLanguage": target},
                        "serviceId": route.service_id,
                    },
                }
            ],
            "inputData": {"input": [{"source": p} for p in pieces]},
        }
        try:
            async with self._client() as client:
                return await client.post(route.url, json=payload, headers={route.header_name: route.header_value})
        except httpx.HTTPError as e:
            raise TranslationFailed(f"Bhashini compute call failed: {type(e).__name__}") from e

    async def translate(self, text: str, target: str) -> str:
        if target not in SUPPORTED_TARGETS:
            raise TranslationFailed(f"Unsupported language {target!r}")
        paragraphs = split_for_translation(text)
        pieces = [chunk for para in paragraphs for chunk in para]
        if not pieces:
            return text
        route = await self._route(target)
        response = await self._compute(route, target, pieces)
        if response.status_code in (401, 403):
            # The inference key is short-lived: fetch a fresh one once.
            route = await self._route(target, force=True)
            response = await self._compute(route, target, pieces)
        if response.status_code != 200:
            raise TranslationFailed(f"Bhashini compute call returned {response.status_code}")
        try:
            outputs = None
            for task in response.json()["pipelineResponse"]:
                if task.get("taskType", "translation") == "translation":
                    outputs = [item["target"] for item in task["output"]]
                    break
        except (KeyError, TypeError, ValueError) as e:
            raise TranslationFailed(f"Unexpected Bhashini compute response: {e}") from e
        if outputs is None or len(outputs) != len(pieces) or not all(isinstance(o, str) and o.strip() for o in outputs):
            raise TranslationFailed("Bhashini returned an incomplete translation")
        # Put paragraphs back together in the original shape.
        result, i = [], 0
        for para in paragraphs:
            result.append(" ".join(o.strip() for o in outputs[i : i + len(para)]))
            i += len(para)
        return "\n".join(result)


_translator: BhashiniTranslator | None = None


def get_translator() -> BhashiniTranslator | None:
    """FastAPI dependency: the Bhashini client, or None when no Bhashini
    account is configured (then Hindi/Marathi answers come back in
    English with translationFailed=true). Tests override this."""
    global _translator
    from app.config import settings

    if not ((settings.bhashini_user_id and settings.bhashini_api_key) or settings.bhashini_inference_key):
        return None
    if _translator is None:
        _translator = BhashiniTranslator(
            user_id=settings.bhashini_user_id,
            api_key=settings.bhashini_api_key,
            inference_key=settings.bhashini_inference_key,
            pipeline_id=settings.bhashini_pipeline_id,
            timeout_s=settings.translation_timeout_s,
        )
    return _translator
