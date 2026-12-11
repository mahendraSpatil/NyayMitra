"""Bhashini translation of chat answers (app/services/translation.py),
against a fake Bhashini built on httpx.MockTransport — the two calls
(config, then compute), the cached route, the retry on an expired key,
and every way it can fail turning into TranslationFailed."""

import asyncio
import json

import httpx
import pytest

from app.services.translation import (
    CONFIG_URL,
    BhashiniTranslator,
    TranslationFailed,
    split_for_translation,
)

COMPUTE_URL = "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"


class FakeBhashini:
    def __init__(self):
        self.config_calls = 0
        self.compute_calls = []  # (headers, payload)
        self.compute_status = [200]  # consumed one per call; last repeats
        self.key = "key-1"
        self.config_body = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if str(request.url) == CONFIG_URL:
            self.config_calls += 1
            assert request.headers["userID"] == "user"
            assert request.headers["ulcaApiKey"] == "ulca"
            target = payload["pipelineTasks"][0]["config"]["language"]["targetLanguage"]
            body = self.config_body or {
                "pipelineResponseConfig": [
                    {
                        "taskType": "translation",
                        "config": [
                            {"serviceId": "svc-en-bn", "language": {"sourceLanguage": "en", "targetLanguage": "bn"}},
                            {"serviceId": f"svc-en-{target}", "language": {"sourceLanguage": "en", "targetLanguage": target}},
                        ],
                    }
                ],
                "pipelineInferenceAPIEndPoint": {
                    "callbackUrl": COMPUTE_URL,
                    "inferenceApiKey": {"name": "Authorization", "value": self.key},
                },
            }
            return httpx.Response(200, json=body)
        if str(request.url) == COMPUTE_URL:
            self.compute_calls.append((dict(request.headers), payload))
            status = self.compute_status.pop(0) if len(self.compute_status) > 1 else self.compute_status[0]
            if status != 200:
                return httpx.Response(status, json={"message": "no"})
            target = payload["pipelineTasks"][0]["config"]["language"]["targetLanguage"]
            out = [{"source": i["source"], "target": f"[{target}] {i['source']}"} for i in payload["inputData"]["input"]]
            return httpx.Response(200, json={"pipelineResponse": [{"taskType": "translation", "output": out}]})
        return httpx.Response(404)


def _translator(fake):
    return BhashiniTranslator(user_id="user", api_key="ulca", transport=httpx.MockTransport(fake.handler))


def run(coro):
    return asyncio.run(coro)


def test_translates_sentence_by_sentence_and_keeps_paragraphs():
    fake = FakeBhashini()
    text = "Bail is release from custody. You must give a surety.\nThe next hearing is on 24 Oct."
    out = run(_translator(fake).translate(text, "hi"))
    assert out == (
        "[hi] Bail is release from custody. You must give a surety.\n"
        "[hi] The next hearing is on 24 Oct."
    )
    headers, payload = fake.compute_calls[0]
    assert headers["authorization"] == "key-1"
    assert payload["pipelineTasks"][0]["config"]["serviceId"] == "svc-en-hi"


def test_route_is_cached_per_language():
    fake = FakeBhashini()
    t = _translator(fake)
    run(t.translate("One.", "mr"))
    run(t.translate("Two.", "mr"))
    assert fake.config_calls == 1
    run(t.translate("Three.", "hi"))
    assert fake.config_calls == 2


def test_expired_inference_key_is_refetched_once():
    fake = FakeBhashini()
    t = _translator(fake)
    run(t.translate("Warm up.", "hi"))
    fake.compute_status = [401, 200]
    fake.key = "key-2"
    out = run(t.translate("Hello.", "hi"))
    assert out == "[hi] Hello."
    assert fake.config_calls == 2
    assert fake.compute_calls[-1][0]["authorization"] == "key-2"


@pytest.mark.parametrize("status", [500, 403])
def test_compute_errors_raise(status):
    fake = FakeBhashini()
    fake.compute_status = [status]
    with pytest.raises(TranslationFailed):
        run(_translator(fake).translate("Hello.", "hi"))


def test_config_without_the_language_raises():
    fake = FakeBhashini()
    fake.config_body = {
        "pipelineResponseConfig": [{"taskType": "translation", "config": []}],
        "pipelineInferenceAPIEndPoint": {"callbackUrl": COMPUTE_URL, "inferenceApiKey": {"name": "A", "value": "k"}},
    }
    with pytest.raises(TranslationFailed):
        run(_translator(fake).translate("Hello.", "mr"))


def test_network_error_raises():
    def boom(request):
        raise httpx.ConnectError("down", request=request)

    t = BhashiniTranslator(user_id="user", api_key="ulca", transport=httpx.MockTransport(boom))
    with pytest.raises(TranslationFailed):
        run(t.translate("Hello.", "hi"))


def test_short_or_missing_output_raises():
    fake = FakeBhashini()
    t = _translator(fake)
    original = fake.handler

    def short(request):
        response = original(request)
        if str(request.url) == COMPUTE_URL:
            return httpx.Response(200, json={"pipelineResponse": [{"taskType": "translation", "output": []}]})
        return response

    t._transport = httpx.MockTransport(short)
    with pytest.raises(TranslationFailed):
        run(t.translate("One. Two.", "hi"))


def test_unsupported_language_raises():
    with pytest.raises(TranslationFailed):
        run(_translator(FakeBhashini()).translate("Hello.", "ta"))


def test_split_keeps_abbreviations_and_section_numbers_together():
    parts = split_for_translation("Pay Rs. 500 now. See Sec. 437 CrPC. Then wait.")
    assert parts == [["Pay Rs. 500 now. See Sec. 437 CrPC. Then wait."]]
    long = " ".join(f"Sentence number {i} is here." for i in range(40))
    chunks = split_for_translation(long)[0]
    assert len(chunks) > 1 and all(len(c) <= 400 for c in chunks)
    assert " ".join(chunks) == long


def test_inference_key_alone_goes_straight_to_dhruva():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        payload = json.loads(request.content)
        assert request.headers["authorization"] == "inf-key"
        assert payload["pipelineTasks"][0]["config"]["serviceId"] == "ai4bharat/indictrans-v2-all-gpu--t4"
        out = [{"source": i["source"], "target": "अनुवाद"} for i in payload["inputData"]["input"]]
        return httpx.Response(200, json={"pipelineResponse": [{"taskType": "translation", "output": out}]})

    t = BhashiniTranslator(inference_key="inf-key", transport=httpx.MockTransport(handler))
    assert run(t.translate("Hello.", "hi")) == "अनुवाद"
    assert seen == [COMPUTE_URL]


def test_config_failure_falls_back_to_the_inference_key():
    def handler(request):
        if str(request.url) == CONFIG_URL:
            return httpx.Response(401)
        out = [{"source": "x", "target": "भाषांतर"}]
        return httpx.Response(200, json={"pipelineResponse": [{"taskType": "translation", "output": out}]})

    t = BhashiniTranslator(user_id="u", api_key="bad", inference_key="k", transport=httpx.MockTransport(handler))
    assert run(t.translate("Hello.", "mr")) == "भाषांतर"
