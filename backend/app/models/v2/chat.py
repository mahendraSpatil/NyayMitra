from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str
    caseId: str | None = None
    # The app's language. 'hi'/'mr': the model still answers in English and
    # the answer is translated with Bhashini (app/services/translation.py).
    # Anything else is treated as English.
    language: str = "en"


class CitedDocument(BaseModel):
    docId: str
    docType: str
    # 'text_layer' | 'ocr' — how the text the model saw was obtained.
    textSource: str = "text_layer"
    # 0-100; only for OCR'd scans.
    ocrConfidence: float | None = None


class SkippedDocument(BaseModel):
    """A document with text that was NOT given to the model, and why."""

    docId: str
    docType: str
    reason: str  # 'low_ocr_confidence'
    ocrConfidence: float | None = None


class LegalSource(BaseModel):
    """A past Supreme Court judgment or an Article of the Constitution the
    answer relies on (app/llm/precedent_kb.py): shown under the answer."""

    kind: str  # "judgment" | "article"
    title: str  # "Arnesh Kumar v. State of Bihar (2014)" / "Article 22 of the Constitution"
    citation: str | None = None  # "(2014) 8 SCC 273"
    summary: str
    url: str


class ChatResponse(BaseModel):
    text: str
    verificationStatus: str = "unverified"
    citedSections: list[str] = Field(default_factory=list)
    citedDocuments: list[CitedDocument] = Field(default_factory=list)
    skippedDocuments: list[SkippedDocument] = Field(default_factory=list)
    # Key facts (dates, sections, FIR numbers) read from documents that are
    # still waiting for a person to confirm them — the model was NOT shown
    # these values. The UI says so, so a family knows why an answer is vague.
    fieldsPendingReview: int = 0
    # Optional, additive: existing clients ignore fields they don't parse
    # (see client/lib/features/chatbot/chat_service.dart). Useful for
    # debugging which provider actually answered, and this is what
    # section 9's future eval script (README_chat.md, not built here)
    # will want per-response latency for.
    modelUsed: str | None = None
    latencyMs: int | None = None
    # The language `text` is in. When it was translated, textEnglish is the
    # model's own English answer (what the checks above ran on).
    language: str = "en"
    textEnglish: str | None = None
    # Hindi/Marathi was asked for but translation failed (or Bhashini isn't
    # set up), so `text` is English. Never silently swapped.
    translationFailed: bool = False
    legalSources: list[LegalSource] = Field(default_factory=list)
