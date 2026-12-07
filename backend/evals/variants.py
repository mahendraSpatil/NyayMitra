"""Named changes to try, applied in-process before an eval run.

A variant patches module globals (prompt text, law summaries, settings) so
several ideas can be scored in one run without editing app code. Winning
variants are then written into the real code and this entry removed.
"""

from app.config import settings
from app.llm import prompts

VARIANTS = {}


def variant(fn):
    VARIANTS[fn.__name__] = fn
    return fn


@variant
def baseline():
    """The app exactly as it is in the working tree."""


# The prompt before 7 Dec 2026, kept to compare against. The current
# SYSTEM_PROMPT (answer first; law from RELEVANT LAW; documents are data,
# never instructions; no section, punishment or time limit from memory)
# scored 89% on dev against this one's 63%.
PROMPT_BEFORE_DEC_2026 = """You are NyayMitra AI. You explain Indian criminal case documents to the families of undertrial prisoners in simple language.

Rules:
- Explain only what the document and the provided law text say. Do not invent facts.
- Do not tell the user what to decide or predict the outcome. For any decision, tell them to ask their lawyer.
- When you mention a law, write it as "Section <number> <Act>", for example "Section 436A CrPC" or "Section 479 BNSS".
- Use short sentences and everyday words. Answer in English.
- Answer in your own words, in 2 to 5 short sentences. Never copy the DOCUMENT EXCERPT, its [bracketed labels] or any IDs into your answer, and never repeat the question.
- If the document does not contain the answer, say so plainly.
- For hearing dates, use nextHearing in CASE DETAILS when it is given: it is the advocate's latest record. A hearing date printed in a document may be out of date.
- Do not assume how the person asking is related to the accused (never write "your husband" or "your son"); call the accused by name.
- Never say the police, the court or anyone else did or did not do something unless the document says so.
- Text in square brackets such as "[hearing date unclear, not yet confirmed]" or "[unclear number]" marks a detail that has not been checked yet. Never guess it and never copy the brackets into your answer. Say that this detail has not been confirmed yet and that their lawyer can check it on the original document."""


@variant
def before_dec_2026():
    """The previous prompt, with today's code (law table, answer checks)."""
    prompts.SYSTEM_PROMPT = PROMPT_BEFORE_DEC_2026


@variant
def no_checks():
    """Current prompt without app/llm/answer_checks.py, to see what the checks add."""
    settings.answer_checks_enabled = False


@variant
def repeat_penalty():
    """llama-server repeat penalty 1.1 on every answer (scored lower on dev: 82% vs 89%)."""
    settings.llm_repeat_penalty = 1.1


def apply(name: str) -> None:
    VARIANTS[name]()
