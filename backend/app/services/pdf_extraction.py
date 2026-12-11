"""Turns an uploaded PDF or photo (JPG/PNG) into text, and records HOW
that text was obtained. A photo is read like a one-page scanned PDF.

Two sources, never blurred together:
- text_layer: the PDF's own embedded text (pypdf). Exact.
- ocr: recognised from page images (app/services/ocr/). Probabilistic —
  a misread digit in a section number or custody date looks exactly like
  a correct one to every downstream check, so OCR text carries a
  confidence score and is gated on it (see OCR_MIN_CONFIDENCE).

Statuses (documents.ocr_status):
  extracted         text layer found
  ocr_extracted     scanned; OCR confidence >= OCR_MIN_CONFIDENCE
  ocr_low_confidence scanned; OCR ran but confidence is below threshold
                    (or no words were recognised). Text is stored for a
                    human to look at but is NOT given to the chat model.
  no_text_layer     scanned and OCR is unavailable/disabled
  failed            file unreadable or OCR crashed

Scope: printed/typed scans. Handwriting is expected to land in
ocr_low_confidence.
"""

import logging
import unicodedata
from dataclasses import dataclass, field
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader

from ..config import settings
from .ocr import OCRError, OCRTimeout, OCRUnavailable, OCRWord, get_ocr_provider

logger = logging.getLogger(__name__)

STATUS_EXTRACTED = "extracted"
STATUS_OCR_EXTRACTED = "ocr_extracted"
STATUS_OCR_LOW_CONFIDENCE = "ocr_low_confidence"
STATUS_NO_TEXT_LAYER = "no_text_layer"
STATUS_FAILED = "failed"

SOURCE_TEXT_LAYER = "text_layer"
SOURCE_OCR = "ocr"
SOURCE_NONE = "none"

# Statuses whose text may be handed to the chat model as document context.
CHAT_USABLE_STATUSES = (STATUS_EXTRACTED, STATUS_OCR_EXTRACTED)


def _is_letterish(ch: str) -> bool:
    # Letters plus combining marks: Devanagari vowel signs and viramas
    # (categories Mn/Mc) are part of a word, not separators — without
    # this, "करण्यात" would count as fragments and real Marathi/Hindi
    # scans would fail the gate.
    return ch.isalpha() or unicodedata.category(ch) in ("Mn", "Mc")


def real_word_count(text: str | None) -> int:
    """Whitespace-separated tokens with 3+ letters (any script) — a cheap
    check that OCR output is text at all, not scanner noise."""
    return sum(1 for token in (text or "").split() if sum(map(_is_letterish, token)) >= 3)


def ocr_text_usable(text: str | None, confidence: float | None) -> bool:
    """The single gate for "may the chat model see this OCR text?" — used
    at upload and again at chat time, so raising the bar also excludes
    documents uploaded under an older, looser one."""
    return (
        bool(text)
        and confidence is not None
        and confidence >= settings.ocr_min_confidence
        and real_word_count(text) >= settings.ocr_min_words
    )


@dataclass(frozen=True)
class ExtractionResult:
    text: str | None
    status: str
    text_source: str
    confidence: float | None = None
    truncated: bool = False
    # OCR word spans (offsets into `text`) — used for per-field confidence,
    # not persisted. Empty for text-layer documents.
    words: tuple[OCRWord, ...] = field(default=(), repr=False)


# A4's long side in inches: a photo is placed on a page this tall, so OCR
# renders it at the same size as a scanned A4 page (OCR_DPI).
_A4_LONG_SIDE_IN = 11.69
_IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")


def is_image(data: bytes) -> bool:
    return data.startswith(_IMAGE_SIGNATURES)


def image_to_pdf(data: bytes) -> bytes:
    """One-page PDF holding the photo, upright (phone EXIF rotation
    applied), sized like an A4 scan. Raises ValueError if it isn't an image."""
    try:
        with Image.open(BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            dpi = max(img.size) / _A4_LONG_SIDE_IN
            out = BytesIO()
            img.save(out, format="PDF", resolution=dpi)
            return out.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"not a readable image: {exc}") from exc


def extract_document(data: bytes) -> ExtractionResult:
    """Blocking (OCR is CPU-heavy) — call via run_in_threadpool."""
    if is_image(data):
        try:
            data = image_to_pdf(data)
        except ValueError:
            return ExtractionResult(None, STATUS_FAILED, SOURCE_NONE)
    try:
        reader = PdfReader(BytesIO(data))
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except Exception:
        return ExtractionResult(None, STATUS_FAILED, SOURCE_NONE)

    text = "\n".join(pages_text).strip()
    if text:
        return ExtractionResult(text, STATUS_EXTRACTED, SOURCE_TEXT_LAYER)

    # No text layer: a scan. Try OCR if it's available.
    provider = get_ocr_provider()
    if provider is None:
        return ExtractionResult(None, STATUS_NO_TEXT_LAYER, SOURCE_NONE)

    try:
        result = provider.ocr_pdf(data)
    except OCRUnavailable as exc:
        logger.warning("OCR unavailable, leaving scan as no_text_layer: %s", exc)
        return ExtractionResult(None, STATUS_NO_TEXT_LAYER, SOURCE_NONE)
    except OCRTimeout as exc:
        # The engine thrashed on a degraded page: an unreadable scan, not
        # a broken file. Same outcome and same advice as low confidence.
        logger.warning("OCR timed out, treating as unreadable scan: %s", exc)
        return ExtractionResult(None, STATUS_OCR_LOW_CONFIDENCE, SOURCE_OCR, confidence=0.0)
    except OCRError as exc:
        logger.warning("OCR failed: %s", exc)
        return ExtractionResult(None, STATUS_FAILED, SOURCE_NONE)

    confidence = result.confidence if result.confidence is not None else 0.0
    ocr_text = result.text or None
    if ocr_text and result.truncated:
        # Partial text must never read as the whole document: a chat
        # answer of "the document doesn't mention X" would be wrong if X
        # is on page 25. The marker travels with the text everywhere it
        # goes (DB, document viewer, chat context).
        ocr_text += (
            f"\n\n[Scan continues — only the first {result.pages_processed} "
            "pages were read.]"
        )
    status = (
        STATUS_OCR_EXTRACTED
        if ocr_text_usable(ocr_text, confidence)
        else STATUS_OCR_LOW_CONFIDENCE
    )
    return ExtractionResult(
        text=ocr_text,
        status=status,
        text_source=SOURCE_OCR,
        confidence=confidence,
        truncated=result.truncated,
        words=result.words if ocr_text else (),
    )
