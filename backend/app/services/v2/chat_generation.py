"""/chat's generation step: build the prompt from a case's own columns
and document context, then call whichever LLMProvider is configured
(app/llm/factory.py's get_llm()).

Deliberately takes plain values (a dict for case details, the
DocumentContext list fetch_case_document_context() already returns) —
never a live Case ORM row or an open Session. The caller
(app/routers/v2/chat.py) reads everything from Postgres and closes its
session *before* calling this, since llm.generate() can take up to
settings.llm_timeout_s (120s by default) and holding a connection open
for that whole time would exhaust the connection pool
(app/db/base.py has no explicit pool_size — SQLAlchemy's default 5 +10
overflow is shared by every route in the app) for as long as a chat
reply is in flight.
"""

import json
import re
from dataclasses import replace

from ...config import settings
from ...llm.answer_checks import check_answer, collapse_repeats
from ...llm.base import LLMProvider, LLMResult
from ...llm.prompts import build_alpaca_prompt, build_messages, neutralise_instructions, select_excerpt
from ...llm.legal_terms import find_terms, terms_context
from ...llm.precedent_kb import (
    ASKS_CONSTITUTION,
    ASKS_PRECEDENT,
    find_articles,
    find_judgments,
    mentioned_sources,
    precedent_context,
)
from ...llm.statute_kb import law_for, question_topics, statute_context
from .case_document_context import DocumentContext


async def generate_draft(
    case_details: dict,
    documents: list[DocumentContext],
    question: str,
    llm: LLMProvider,
) -> LLMResult:
    documents = [replace(d, text=neutralise_instructions(d.text)) for d in documents]
    excerpt = select_excerpt(documents, question)
    if excerpt and any(d.text_source == "ocr" for d in documents):
        # OCR can misread digits and letters. Tell the model so it flags
        # uncertain numbers/dates instead of stating them with confidence.
        excerpt = (
            "NOTE: sections marked 'scanned copy, read by OCR' may contain misread "
            "characters. If a number, date or section looks unclear, say it is unclear "
            "and ask the lawyer to check the original.\n\n" + excerpt
        )
    # RELEVANT LAW: short summaries from app/llm/statute_kb.py picked by
    # keyword match on the question ("" when nothing matches), so law
    # answers come from checked text instead of the model's memory.
    case_sections = _case_ipc_sections(case_details)
    law = statute_context(question, case_sections=case_sections) if settings.statute_kb_enabled else ""
    # Past Supreme Court judgments, Articles of the Constitution and the
    # meaning of legal words (app/llm/precedent_kb.py, legal_terms.py):
    # checked text the model can answer from with no file uploaded.
    judgments = find_judgments(question, case_sections) if settings.precedent_kb_enabled else []
    articles = find_articles(question) if settings.precedent_kb_enabled else []
    terms = find_terms(question) if settings.statute_kb_enabled else []
    precedents = precedent_context(judgments, articles)
    # Asked about past cases or the Constitution: put those first, so the
    # model does not credit a statute summary to the Supreme Court.
    first = (precedents, law) if (ASKS_PRECEDENT.search(question) or ASKS_CONSTITUTION.search(question)) else (law, precedents)
    law = "\n\n".join(p for p in (*first, terms_context(terms)) if p)
    asked = question
    if _DEVANAGARI.search(question):
        # The model reads Hindi/Marathi poorly; name the topic in English.
        topics = question_topics(question, case_sections) if settings.statute_kb_enabled else []
        topics += [t.title.split(" — ", 1)[0] for t in terms]
        if judgments and not topics:
            topics.append("what the Supreme Court has held in past cases")
        if topics:
            asked = f"{question} (in English: a question about {', '.join(topics)})"

    async def ask(repeat_penalty: float | None) -> LLMResult:
        if settings.llm_prompt_format == "alpaca":
            return await llm.complete(
                build_alpaca_prompt(case_details, excerpt, law, asked),
                max_tokens=settings.llm_max_tokens,
                temperature=settings.llm_temperature,
                stop=settings.llm_alpaca_stop,
                repeat_penalty=repeat_penalty,
            )
        return await llm.generate(
            build_messages(case_details, excerpt, law, asked),
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
        )

    result = await ask(settings.llm_repeat_penalty)
    if collapse_repeats(result.text)[1] >= 3:
        # Stuck in a loop (the same sentence 3+ times): what it says is not
        # reliable either. One more try, penalising repeated words.
        result = await ask(settings.llm_retry_repeat_penalty)
    text = drop_assumed_relation(strip_echoed_question(result.text, question))
    if settings.answer_checks_enabled:
        case_text = json.dumps(case_details, ensure_ascii=False, default=str) + "\n" + "\n".join(d.text for d in documents)
        offences, provisions = law_for(question, case_sections) if settings.statute_kb_enabled else ([], [])
        text = check_answer(text, question, offences, case_text, provisions, judgments, articles, law,
                            has_case=bool(case_details) or bool(documents))
    return replace(result, text=text, sources=tuple(mentioned_sources(text, judgments, articles)))


_DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _case_ipc_sections(case_details: dict) -> tuple[str, ...]:
    """IPC section numbers from the case's confirmed facts ("Section 379 IPC" -> "379")."""
    out = []
    for fact in case_details.get("confirmedFactsFromDocuments") or []:
        m = re.fullmatch(r"Section (\S+) IPC", str(fact.get("value", "")))
        if fact.get("fact") == "section" and m:
            out.append(m.group(1))
    return tuple(out)


def strip_echoed_question(text: str, question: str) -> str:
    """The fine-tuned model often starts its answer by repeating the
    question (and sometimes "Answer:"). Drop that so the family sees only
    the answer. Leaves the text alone if what remains would be empty."""
    q = question.strip()
    out = text.lstrip()
    if q and out.lower().startswith(q.lower()):
        out = out[len(q):].lstrip(" \t\r\n:-")
    if out.lower().startswith("answer:"):
        out = out[len("answer:"):].lstrip()
    return out or text


_RELATIONS = r"(?:husband|wife|son|daughter|brother|sister|father|mother|relative)"
_NAME = r"[A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*"


def drop_assumed_relation(text: str) -> str:
    """The model was trained on answers addressed to a wife ("your husband,
    Ramesh Kale, ...") and keeps assuming that relation even when told not
    to. The app does not know who is asking, so drop the guess:
    "your husband, Ramesh Kale," / "your husband Ramesh Kale" -> "Ramesh Kale",
    and a bare "your husband" -> "the accused"."""
    out = re.sub(rf"\b[Yy]our {_RELATIONS},? ({_NAME}),", r"\1", text)
    out = re.sub(rf"\b[Yy]our {_RELATIONS},? ({_NAME})", r"\1", out)
    out = re.sub(rf"\bYour {_RELATIONS}(?:'s)?\b", lambda m: "The accused" + ("'s" if m.group(0).endswith("'s") else ""), out)
    out = re.sub(rf"\byour {_RELATIONS}(?:'s)?\b", lambda m: "the accused" + ("'s" if m.group(0).endswith("'s") else ""), out)
    return out
