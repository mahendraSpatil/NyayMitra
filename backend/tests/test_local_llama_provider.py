import asyncio
import logging

import httpx

from app.llm.local_llama import LocalLlamaProvider, _trim_runaway_output


def test_trim_cuts_at_a_configured_stop_string():
    text = "This is the answer.<|im_end|>\n<|im_start|>assistant\nmore junk"
    result = _trim_runaway_output(text, ["<|im_end|>", "<|im_start|>"], model_name="test")
    assert result == "This is the answer."


def test_trim_cuts_at_a_bare_question_line_even_if_not_in_the_stop_list():
    text = "This is the answer.\nQUESTION: What about bail?\nA made-up follow-up answer."
    result = _trim_runaway_output(text, [], model_name="test")
    assert result == "This is the answer."


def test_trim_does_not_cut_a_mid_line_question_mention():
    text = "The document mentions QUESTION: as a section header sometimes."
    result = _trim_runaway_output(text, [], model_name="test")
    assert result == text


def test_trim_cuts_at_a_bare_q_colon_line():
    text = (
        "Bail is a way to be released from custody before trial.\n"
        "Q: What is the purpose of bail?\n"
        "A: To ensure the person isn't punished before being found guilty."
    )
    result = _trim_runaway_output(text, [], model_name="test")
    assert result == "Bail is a way to be released from custody before trial."


def test_trim_does_not_cut_a_mid_line_q_colon_mention():
    text = "The form has a field labeled Q: for the applicant's question."
    result = _trim_runaway_output(text, [], model_name="test")
    assert result == text


def test_trim_picks_whichever_cut_point_comes_first():
    text = "Answer part one.\nQUESTION: fake follow-up <|im_end|> more junk"
    result = _trim_runaway_output(text, ["<|im_end|>"], model_name="test")
    assert result == "Answer part one."


def test_trim_leaves_clean_output_untouched_and_logs_nothing(caplog):
    text = "  A clean answer with no runaway markers.  "
    with caplog.at_level(logging.WARNING, logger="nyaymitra.llm"):
        result = _trim_runaway_output(text, ["<|im_end|>"], model_name="test")
    assert result == text.strip()
    assert caplog.text == ""


def test_trim_logs_a_warning_naming_the_model_when_it_actually_fires(caplog):
    text = "Clean answer.<|im_end|>garbage the client must never see"
    with caplog.at_level(logging.WARNING, logger="nyaymitra.llm"):
        result = _trim_runaway_output(text, ["<|im_end|>"], model_name="nyaymitra-demo")
    assert result == "Clean answer."
    assert "nyaymitra-demo" in caplog.text
    assert "trim" in caplog.text.lower()


class _FakeAsyncClient:
    def __init__(self, response_json):
        self._response_json = response_json
        self.captured_payload: dict | None = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def post(self, url, json):
        self.captured_payload = json
        request = httpx.Request("POST", url)
        return httpx.Response(200, json=self._response_json, request=request)


def _run(coro):
    return asyncio.run(coro)


def test_stop_array_is_sent_when_configured(monkeypatch):
    fake_client = _FakeAsyncClient(
        response_json={"choices": [{"message": {"content": "A clean answer."}}], "usage": {}}
    )
    monkeypatch.setattr(
        "app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: fake_client
    )

    provider = LocalLlamaProvider(
        base_url="http://127.0.0.1:8080",
        model_name="test-model",
        timeout_s=5.0,
        stop=["<|im_end|>", "<|im_start|>", "QUESTION:"],
    )
    result = _run(provider.generate([{"role": "user", "content": "hi"}]))

    assert fake_client.captured_payload["stop"] == ["<|im_end|>", "<|im_start|>", "QUESTION:"]
    assert result.text == "A clean answer."
    assert result.model == "local:test-model"


def test_no_stop_key_sent_when_llm_stop_is_empty(monkeypatch):
    fake_client = _FakeAsyncClient(
        response_json={"choices": [{"message": {"content": "A clean answer."}}], "usage": {}}
    )
    monkeypatch.setattr(
        "app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: fake_client
    )

    provider = LocalLlamaProvider(
        base_url="http://127.0.0.1:8080", model_name="test-model", timeout_s=5.0, stop=[]
    )
    _run(provider.generate([{"role": "user", "content": "hi"}]))

    assert "stop" not in fake_client.captured_payload


def test_generate_trims_runaway_output_from_a_real_shaped_response(monkeypatch, caplog):
    runaway_content = (
        "Bail under Section 436A CrPC applies when custody exceeds half "
        "the maximum sentence.<|im_end|>\n<|im_start|>assistant\n"
        "QUESTION: What about BNSS?\nUnder BNSS the equivalent is Section 479."
    )
    fake_client = _FakeAsyncClient(
        response_json={
            "choices": [{"message": {"content": runaway_content}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 90},
        }
    )
    monkeypatch.setattr(
        "app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: fake_client
    )

    provider = LocalLlamaProvider(
        base_url="http://127.0.0.1:8080",
        model_name="nyaymitra-demo",
        timeout_s=5.0,
        stop=["<|im_end|>", "<|im_start|>", "QUESTION:"],
    )
    with caplog.at_level(logging.WARNING, logger="nyaymitra.llm"):
        result = _run(provider.generate([{"role": "user", "content": "What about bail?"}]))

    assert result.text == (
        "Bail under Section 436A CrPC applies when custody exceeds half "
        "the maximum sentence."
    )
    assert "QUESTION:" not in result.text
    assert "<|im_end|>" not in result.text
    assert "<|im_start|>" not in result.text
    assert "nyaymitra-demo" in caplog.text


class _HtmlClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    def _page(self, method, url):
        return httpx.Response(
            200,
            text="<html><title>Login - Adminer</title></html>",
            headers={"content-type": "text/html"},
            request=httpx.Request(method, url),
        )

    async def post(self, url, json):
        return self._page("POST", url)

    async def get(self, url):
        return self._page("GET", url)


def test_non_llama_answer_on_the_port_is_llm_unavailable_not_a_crash(monkeypatch):
    from app.llm.base import LLMUnavailable

    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: _HtmlClient())
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8080", model_name="m", timeout_s=5.0)
    try:
        _run(provider.generate([{"role": "user", "content": "hi"}]))
    except LLMUnavailable as exc:
        assert "not like llama-server" in str(exc)
    else:
        raise AssertionError("expected LLMUnavailable")


def test_health_is_false_when_another_app_answers_200(monkeypatch):
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: _HtmlClient())
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8080", model_name="m", timeout_s=5.0)
    assert _run(provider.health()) is False


class _CompletionClient:
    def __init__(self, response_json):
        self._response_json = response_json
        self.url = None
        self.payload = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def post(self, url, json):
        self.url, self.payload = url, json
        return httpx.Response(200, json=self._response_json, request=httpx.Request("POST", url))


def test_complete_sends_the_raw_prompt_to_slash_completion(monkeypatch):
    client = _CompletionClient({"content": " He was arrested on 14 March 2026.", "tokens_predicted": 9, "tokens_evaluated": 120})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: client)
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8081", model_name="nyaymitra-v2", timeout_s=5.0)
    prompt = "### Instruction:\nWhen?\n\n### Response:\n"
    result = _run(provider.complete(prompt, max_tokens=50, temperature=0.1, stop=["</s>", "### Instruction"]))
    assert client.url.endswith("/completion")
    assert client.payload["prompt"] == prompt
    assert client.payload["stop"] == ["</s>", "### Instruction"]
    assert client.payload["n_predict"] == 50
    assert "messages" not in client.payload
    assert result.text == "He was arrested on 14 March 2026."
    assert (result.prompt_tokens, result.completion_tokens) == (120, 9)


def test_complete_with_non_llama_answer_is_llm_unavailable(monkeypatch):
    from app.llm.base import LLMUnavailable

    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: _HtmlClient())
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8081", model_name="m", timeout_s=5.0)
    try:
        _run(provider.complete("x"))
    except LLMUnavailable:
        pass
    else:
        raise AssertionError("expected LLMUnavailable")


def test_cut_to_last_sentence_drops_a_half_written_sentence():
    from app.llm.local_llama import cut_to_last_sentence

    assert cut_to_last_sentence("Bail is a right in some cases. The court looks at the risk of flee") == (
        "Bail is a right in some cases."
    )
    assert cut_to_last_sentence("He was arrested on 14 March 2026.") == "He was arrested on 14 March 2026."
    # Nearly everything is one unfinished sentence: keep it rather than lose the answer.
    assert cut_to_last_sentence("Yes. The court may grant bail if the accused has been in jail for a very long time and") == (
        "Yes. The court may grant bail if the accused has been in jail for a very long time and"
    )


def test_complete_cuts_an_answer_stopped_by_the_length_limit_at_a_full_sentence(monkeypatch):
    client = _CompletionClient({
        "content": " Default bail is bail you get as of right. The police must file the charge sheet within 60 or 90 days. If they do not, the acc",
        "stopped_limit": True, "tokens_predicted": 30, "tokens_evaluated": 100,
    })
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: client)
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8081", model_name="m", timeout_s=5.0)
    result = _run(provider.complete("x", max_tokens=30))
    assert result.text.endswith("within 60 or 90 days.")


def test_complete_leaves_a_normally_finished_answer_alone(monkeypatch):
    client = _CompletionClient({"content": " Ask your lawyer", "stopped_limit": False, "stop_type": "eos"})
    monkeypatch.setattr("app.llm.local_llama.httpx.AsyncClient", lambda **kwargs: client)
    provider = LocalLlamaProvider(base_url="http://127.0.0.1:8081", model_name="m", timeout_s=5.0)
    assert _run(provider.complete("x")).text == "Ask your lawyer"
