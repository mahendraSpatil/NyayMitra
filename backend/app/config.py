"""Loads backend/.env once at import time. Never hardcode a secret here —
this module only reads from the environment."""

import os
import re

from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()


def with_psycopg_driver(url: str) -> str:
    return re.sub(r"^postgres(?:ql)?://", "postgresql+psycopg://", url)


class Settings:
    cloudinary_cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME", "")
    cloudinary_api_key = os.environ.get("CLOUDINARY_API_KEY", "")
    cloudinary_api_secret = os.environ.get("CLOUDINARY_API_SECRET", "")
    # postgresql+psycopg://... — same var name Neon expects, so prod is
    # just a different value here. Local dev points at a Postgres running
    # in Docker (see .env's comment for the exact command/port).
    # Hosted Postgres (Neon, Render, Heroku-style) hands out postgres:// or
    # postgresql:// URLs; SQLAlchemy needs the driver named.
    database_url = with_psycopg_driver(os.environ.get("DATABASE_URL", ""))
    # Signs access + refresh tokens. A real secret — see app/security/tokens.py.
    jwt_secret = os.environ.get("JWT_SECRET", "")
    # Comma-separated, no wildcard — see app/main.py's CORSMiddleware setup
    # for why "*" is never valid here (we send credentials; a wildcard
    # origin combined with allow_credentials is both spec-invalid and
    # unsafe). Defaults to the fixed dev port this project's README tells
    # you to run `flutter run -d chrome --web-port=5000` on.
    _cors_origins_raw = os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:5000")
    cors_allowed_origins = [origin.strip() for origin in _cors_origins_raw.split(",") if origin.strip()]
    # Dev convenience, off by default: `flutter run -d chrome` picks a
    # random port every run unless --web-port is pinned, which makes a
    # fixed CORS_ALLOWED_ORIGINS list fragile while iterating locally.
    # When this is "true", app/main.py additionally allows any
    # http://localhost:<port> origin via regex — deliberately a separate
    # opt-in from CORS_ALLOWED_ORIGINS, not folded into it, so a deployed
    # config can never end up with this on by accident just because
    # CORS_ALLOWED_ORIGINS was copied from a dev .env. Must stay unset (or
    # "false") in any deployed environment: it would let any local process
    # on the same machine as a visitor's browser — not just the Flutter
    # dev server — send this backend credentialed cross-origin requests.
    cors_allow_localhost_regex = os.environ.get("CORS_ALLOW_LOCALHOST_REGEX", "false").lower() == "true"

    # /chat's model backend — see app/llm/. "local" (default) talks to a
    # llama-server instance this machine runs itself; "gemini" is a stub
    # (app/llm/gemini.py) until a real integration exists. Never a
    # fallback between the two at request time — get_llm() picks exactly
    # one provider for the life of the process, per README_chat.md's
    # "no silent fallback" rule.
    llm_provider = os.environ.get("LLM_PROVIDER", "local")
    llm_base_url = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8080")
    # Model on another machine behind a changing tunnel (deploy/README.md,
    # "AI on the laptop"): where that machine publishes {"url": ...}, and
    # the key its llama-server was started with (--api-key).
    llm_discovery_url = os.environ.get("LLM_DISCOVERY_URL", "")
    llm_api_key = os.environ.get("LLM_API_KEY", "")
    # Bhashini (app/services/translation.py): translates chat answers into
    # Hindi/Marathi. From bhashini.gov.in -> ULCA -> My Profile: the User ID
    # and generated API key, and/or the inference (authorization) key.
    # With none set, Hindi/Marathi answers come back in English, flagged.
    bhashini_user_id = os.environ.get("BHASHINI_USER_ID", "")
    bhashini_api_key = os.environ.get("BHASHINI_API_KEY", "")
    bhashini_inference_key = os.environ.get("BHASHINI_INFERENCE_KEY", "")
    bhashini_pipeline_id = os.environ.get("BHASHINI_PIPELINE_ID", "64392f96daac500b55c543cd")
    translation_timeout_s = float(os.environ.get("TRANSLATION_TIMEOUT_S", "20"))
    llm_model_name = os.environ.get("LLM_MODEL_NAME", "nyaymitra-demo")
    llm_timeout_s = float(os.environ.get("LLM_TIMEOUT_S", "120"))
    llm_max_tokens = int(os.environ.get("LLM_MAX_TOKENS", "400"))
    llm_temperature = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
    # llama-server's repeat penalty (None = the server's default). The retry
    # value is used once when an answer repeats one sentence 3+ times.
    llm_repeat_penalty = float(os.environ["LLM_REPEAT_PENALTY"]) if os.environ.get("LLM_REPEAT_PENALTY") else None
    llm_retry_repeat_penalty = float(os.environ.get("LLM_RETRY_REPEAT_PENALTY", "1.15"))
    # app/llm/answer_checks.py: fix answers that contradict checked facts.
    answer_checks_enabled = os.environ.get("ANSWER_CHECKS", "true").lower() == "true"
    # Some chat templates reject a separate system role — set this if
    # llama-server errors on alternating-role/system-message validation.
    llm_merge_system = os.environ.get("LLM_MERGE_SYSTEM", "false").lower() == "true"
    # Sent as the OpenAI-compatible "stop" array in LocalLlamaProvider's
    # payload — without it, the local model was observed inventing and
    # answering its own follow-up "QUESTION:" blocks, with chat-template
    # control tokens (<|im_end|>, <|im_start|>assistant) leaking into the
    # text, instead of stopping after one answer (finish_reason: "length"
    # instead of "stop"). An empty LLM_STOP sends no stop array at all —
    # not the same as an empty list silently keeping the default; a
    # deliberate override to test whether llama-server's own defaults
    # handle it.
    # Also the prompt's own section headers: the model was seen appending
    # "DOCUMENT EXCERPT: ... RELEVANT LAW: ..." after a correct answer.
    _llm_stop_raw = os.environ.get(
        "LLM_STOP",
        "<|im_end|>,<|im_start|>,QUESTION:,DOCUMENT EXCERPT:,RELEVANT LAW:,CASE DETAILS:",
    )
    llm_stop = (
        [part.strip() for part in _llm_stop_raw.split(",") if part.strip()] if _llm_stop_raw else []
    )
    max_excerpt_chars = int(os.environ.get("MAX_EXCERPT_CHARS", "6000"))
    # How prompts are sent to the local model. Must match how the model was
    # trained (see Vedant's manifest.json for each GGUF):
    #   "alpaca" - nyaymitra-v2 (and later): raw "### Instruction / ### Input /
    #              ### Response" prompt to llama-server's /completion.
    #   "chat"   - the older nyaymitra-demo.gguf: /v1/chat/completions.
    llm_prompt_format = os.environ.get("LLM_PROMPT_FORMAT", "alpaca").lower()
    # Prepend the standard Alpaca preamble ("Below is an instruction that
    # describes a task, paired with an input...") — v2's manifest says no
    # system prompt, so off by default.
    llm_alpaca_preamble = os.environ.get("LLM_ALPACA_PREAMBLE", "false").lower() == "true"
    # Stops for alpaca mode: end-of-sequence plus the start of a new
    # Alpaca turn (the model inventing a follow-up instruction).
    _alpaca_stop_raw = os.environ.get("LLM_ALPACA_STOP", "</s>,### Instruction,### Input,### Response")
    llm_alpaca_stop = [part.strip() for part in _alpaca_stop_raw.split(",") if part.strip()]
    # Send short law summaries (app/llm/statute_kb.py) as RELEVANT LAW when
    # the question matches one. Turn off to compare against the bare model.
    statute_kb_enabled = os.environ.get("STATUTE_KB_ENABLED", "true").lower() == "true"
    # Past Supreme Court judgments and Articles of the Constitution
    # (app/llm/precedent_kb.py) given to the model with RELEVANT LAW.
    precedent_kb_enabled = os.environ.get("PRECEDENT_KB_ENABLED", "true").lower() == "true"
    # Offset used when dates are written for people to read (chat answers).
    # 330 = India (UTC+5:30, no daylight saving).
    display_utc_offset_minutes = int(os.environ.get("DISPLAY_UTC_OFFSET_MINUTES", "330"))
    # OCR for scanned PDFs (app/services/ocr/). Printed/typed scans only —
    # handwriting is out of scope and is expected to come back low
    # confidence. Tesseract and poppler are separate native installs, not
    # pip packages; if they aren't on PATH, point at them here.
    ocr_provider = os.environ.get("OCR_PROVIDER", "tesseract")
    ocr_languages = os.environ.get("OCR_LANGUAGES", "eng+hin+mar")
    # Mean per-word confidence (0-100) below which a scan is stored but
    # kept OUT of /chat's context — see case_document_context.py.
    # 70, not 60: on real Tesseract 5 + eng/hin/mar, a junk photocopy
    # scored 66 while readable scans scored 88-96.
    ocr_min_confidence = float(os.environ.get("OCR_MIN_CONFIDENCE", "70"))
    # A scan must also contain at least this many real words (3+ letters,
    # any script). Noise and photos of non-documents come back as a handful
    # of fragments ("PMN II TT", "eer aw") that can still average a passing
    # confidence; no real legal document is that short.
    ocr_min_words = int(os.environ.get("OCR_MIN_WORDS", "10"))
    ocr_max_pages = int(os.environ.get("OCR_MAX_PAGES", "20"))
    ocr_dpi = int(os.environ.get("OCR_DPI", "300"))
    # Per-page and whole-document ceilings, so one degraded scan can't
    # hold an upload request open indefinitely.
    ocr_page_timeout_s = int(os.environ.get("OCR_PAGE_TIMEOUT_S", "60"))
    ocr_max_seconds = int(os.environ.get("OCR_MAX_SECONDS", "180"))
    # Key fields (dates, sections, FIR numbers) read by OCR need a person
    # to confirm them before the chat model may use them. Unset (default)
    # = ALWAYS. Set to e.g. 95 to auto-accept an OCR field whose every
    # word scored at least that — only once you've measured on real scans
    # that this is safe. See app/services/field_extraction.py.
    _ocr_field_auto_accept_raw = os.environ.get("OCR_FIELD_AUTO_ACCEPT", "").strip()
    ocr_field_auto_accept = float(_ocr_field_auto_accept_raw) if _ocr_field_auto_accept_raw else None
    # OCR'd numbers outside any key field scoring below this are masked
    # ("[unclear number]") in what the model sees.
    ocr_uncertain_word_confidence = float(os.environ.get("OCR_UNCERTAIN_WORD_CONFIDENCE", "80"))
    # Strict mode (default on): on a scan, EVERY number outside a key fact
    # is hidden from the model, not just low-confidence ones — so a date
    # the extractor missed can't reach the model misread. Costs the model
    # amounts/phone numbers on scans; set "false" to mask only numbers below
    # OCR_UNCERTAIN_WORD_CONFIDENCE.
    ocr_mask_all_numbers = os.environ.get("OCR_MASK_ALL_NUMBERS", "true").lower() == "true"
    # Image clean-up before OCR (app/services/ocr/preprocess.py):
    #   "auto"   - read the page as is; if it reads badly (average word
    #              confidence under OCR_RETRY_BELOW, few words, or uneven
    #              light over OCR_UNEVEN_LIGHT), read a
    #              cleaned-up copy too and keep the better result
    #   "always" - always use the cleaned-up copy;  "off" - never
    ocr_preprocess = os.environ.get("OCR_PREPROCESS", "auto").lower()
    ocr_retry_below = float(os.environ.get("OCR_RETRY_BELOW", "90"))
    # ...or when the paper's lighting spread (preprocess.uneven_lighting,
    # 0-255) is above this: scans measure 0-2, phone photos about 56.
    ocr_uneven_light = float(os.environ.get("OCR_UNEVEN_LIGHT", "25"))
    # Optional absolute paths; empty means "look on PATH".
    tesseract_cmd = os.environ.get("TESSERACT_CMD", "")
    poppler_path = os.environ.get("POPPLER_PATH", "")

    # Not read anywhere yet — GeminiProvider is a stub (app/llm/gemini.py)
    # until a real integration exists. Kept here, not scattered, so
    # wiring one in later is a one-file change.
    gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
    gemini_model = os.environ.get("GEMINI_MODEL", "")

    def require_cloudinary(self) -> None:
        if not (self.cloudinary_cloud_name and self.cloudinary_api_key and self.cloudinary_api_secret):
            raise HTTPException(
                status_code=500,
                detail=(
                    "Cloudinary credentials are not set on the server. Copy "
                    "backend/.env.example to backend/.env and fill in "
                    "CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and "
                    "CLOUDINARY_API_SECRET."
                ),
            )


settings = Settings()
