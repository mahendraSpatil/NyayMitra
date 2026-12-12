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
    database_url = with_psycopg_driver(os.environ.get("DATABASE_URL", ""))
    jwt_secret = os.environ.get("JWT_SECRET", "")
    _cors_origins_raw = os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:5000")
    cors_allowed_origins = [origin.strip() for origin in _cors_origins_raw.split(",") if origin.strip()]
    cors_allow_localhost_regex = os.environ.get("CORS_ALLOW_LOCALHOST_REGEX", "false").lower() == "true"

    llm_provider = os.environ.get("LLM_PROVIDER", "local")
    llm_base_url = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8080")
    llm_discovery_url = os.environ.get("LLM_DISCOVERY_URL", "")
    llm_api_key = os.environ.get("LLM_API_KEY", "")
    bhashini_user_id = os.environ.get("BHASHINI_USER_ID", "")
    bhashini_api_key = os.environ.get("BHASHINI_API_KEY", "")
    bhashini_inference_key = os.environ.get("BHASHINI_INFERENCE_KEY", "")
    bhashini_pipeline_id = os.environ.get("BHASHINI_PIPELINE_ID", "64392f96daac500b55c543cd")
    translation_timeout_s = float(os.environ.get("TRANSLATION_TIMEOUT_S", "20"))
    llm_model_name = os.environ.get("LLM_MODEL_NAME", "nyaymitra-demo")
    llm_timeout_s = float(os.environ.get("LLM_TIMEOUT_S", "120"))
    llm_max_tokens = int(os.environ.get("LLM_MAX_TOKENS", "320"))
    llm_temperature = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
    llm_repeat_penalty = float(os.environ["LLM_REPEAT_PENALTY"]) if os.environ.get("LLM_REPEAT_PENALTY") else None
    llm_retry_repeat_penalty = float(os.environ.get("LLM_RETRY_REPEAT_PENALTY", "1.15"))
    answer_checks_enabled = os.environ.get("ANSWER_CHECKS", "true").lower() == "true"
    llm_merge_system = os.environ.get("LLM_MERGE_SYSTEM", "false").lower() == "true"
    _llm_stop_raw = os.environ.get(
        "LLM_STOP",
        "<|im_end|>,<|im_start|>,QUESTION:,DOCUMENT EXCERPT:,RELEVANT LAW:,CASE DETAILS:",
    )
    llm_stop = (
        [part.strip() for part in _llm_stop_raw.split(",") if part.strip()] if _llm_stop_raw else []
    )
    max_excerpt_chars = int(os.environ.get("MAX_EXCERPT_CHARS", "6000"))
    llm_prompt_format = os.environ.get("LLM_PROMPT_FORMAT", "alpaca").lower()
    llm_alpaca_preamble = os.environ.get("LLM_ALPACA_PREAMBLE", "false").lower() == "true"
    _alpaca_stop_raw = os.environ.get("LLM_ALPACA_STOP", "</s>,### Instruction,### Input,### Response")
    llm_alpaca_stop = [part.strip() for part in _alpaca_stop_raw.split(",") if part.strip()]
    statute_kb_enabled = os.environ.get("STATUTE_KB_ENABLED", "true").lower() == "true"
    precedent_kb_enabled = os.environ.get("PRECEDENT_KB_ENABLED", "true").lower() == "true"
    display_utc_offset_minutes = int(os.environ.get("DISPLAY_UTC_OFFSET_MINUTES", "330"))
    ocr_provider = os.environ.get("OCR_PROVIDER", "tesseract")
    ocr_languages = os.environ.get("OCR_LANGUAGES", "eng+hin+mar")
    ocr_min_confidence = float(os.environ.get("OCR_MIN_CONFIDENCE", "70"))
    ocr_min_words = int(os.environ.get("OCR_MIN_WORDS", "10"))
    ocr_max_pages = int(os.environ.get("OCR_MAX_PAGES", "20"))
    ocr_dpi = int(os.environ.get("OCR_DPI", "300"))
    ocr_page_timeout_s = int(os.environ.get("OCR_PAGE_TIMEOUT_S", "60"))
    ocr_max_seconds = int(os.environ.get("OCR_MAX_SECONDS", "180"))
    _ocr_field_auto_accept_raw = os.environ.get("OCR_FIELD_AUTO_ACCEPT", "").strip()
    ocr_field_auto_accept = float(_ocr_field_auto_accept_raw) if _ocr_field_auto_accept_raw else None
    ocr_uncertain_word_confidence = float(os.environ.get("OCR_UNCERTAIN_WORD_CONFIDENCE", "80"))
    ocr_mask_all_numbers = os.environ.get("OCR_MASK_ALL_NUMBERS", "true").lower() == "true"
    ocr_preprocess = os.environ.get("OCR_PREPROCESS", "auto").lower()
    ocr_retry_below = float(os.environ.get("OCR_RETRY_BELOW", "90"))
    ocr_uneven_light = float(os.environ.get("OCR_UNEVEN_LIGHT", "25"))
    tesseract_cmd = os.environ.get("TESSERACT_CMD", "")
    poppler_path = os.environ.get("POPPLER_PATH", "")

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
