"""Checks on the model's answer against facts the app already knows.

The local model is small. Measured with evals/chat_eval.py, even with the
right law in RELEVANT LAW it sometimes says the opposite ("The offence is
bailable" for theft), answers "is not a section of the BNS" when the BNS
number is in front of it, says bail was granted when no paper says so, or
gets stuck repeating one sentence. A prompt cannot fully stop that, so
these checks fix the answer in code, using only facts the app has checked:

- fix_bail_class: a sentence that gives the wrong bail class for an
  offence in the statute table is replaced with the right one.
- ensure_bns: a question about the new law whose answer lacks the BNS
  section gets the mapping from the table instead.
- drop_unsupported_bail_claims: "bail has been granted" (and what the
  answer adds about that bail) is removed unless the case details or
  documents say so.
- drop_unsupported_court_findings: "The court has found that ..." loses
  the made-up ruling unless the papers record one.
- ensure_law_numbers: "what is default bail?" answered without the 60
  and 90 days that are the answer gets the checked summary added.
- collapse_repeats: a sentence repeated is kept once.

Each check only touches sentences that match a narrow pattern; a correct
answer passes through unchanged.
"""

import re

from .statute_kb import Offence, Provision

_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+(?=[A-Z\"'(\u0900-\u097F])")
_ABBREVIATION = re.compile(r"\b(?:Rs|No|Sec|Dr|Mr|Mrs|Ms|Smt|Shri|vs|St|Hon|i\.e|e\.g)\.$", re.IGNORECASE)


def sentences(text: str) -> list[str]:
    out: list[str] = []
    for piece in _SENTENCE_END.split(text.strip()):
        if out and _ABBREVIATION.search(out[-1]):
            out[-1] += " " + piece  # "Mr. Kale" is one sentence
        elif piece:
            out.append(piece)
    return out


def _norm(sentence: str) -> str:
    return re.sub(r"\W+", " ", sentence.lower()).strip()


def collapse_repeats(text: str) -> tuple[str, int]:
    """(text with each sentence kept once, the most times any sentence
    appeared). A count of 3 or more means the model got stuck in a loop."""
    seen: dict[str, int] = {}
    kept = []
    for s in sentences(text):
        key = _norm(s)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] == 1:
            kept.append(s)
    worst = max(seen.values(), default=0)
    if worst < 2:
        return text, worst
    # A loop that ran out of tokens ends mid-sentence: drop that tail.
    if kept and not re.search(r"[.!?।)\"']$", kept[-1]):
        kept.pop()
    return " ".join(kept), worst


def _bail_sentence(o: Offence) -> str:
    if o.bailable:
        return f"Section {o.ipc} IPC ({o.name}) is a bailable offence, so bail is a right."
    return f"Section {o.ipc} IPC ({o.name}) is a non-bailable offence, so bail is not automatic: the court decides."


# Only direct statements of an offence's class ("X is bailable", "it is a
# non-bailable offence"); a general contrast like "for a non-bailable
# offence, the court decides" is left alone.
_SAYS_BAILABLE = re.compile(r"\b(?:is|are)\s+(?:a\s+)?bailable\b", re.IGNORECASE)
_SAYS_NOT_BAILABLE = re.compile(
    r"\b(?:is|are)\s+(?:(?:a\s+)?non-?\s?bailable|not\s+(?:a\s+)?bailable)\b", re.IGNORECASE
)


def fix_bail_class(text: str, offences: list[Offence]) -> str:
    known = [o for o in offences if o.bailable is not None]
    if not known or len({o.bailable for o in known}) > 1:
        return text
    wrong = _SAYS_NOT_BAILABLE if known[0].bailable else _SAYS_BAILABLE
    out, fixed = [], False
    for s in sentences(text):
        if wrong.search(s):
            if not fixed:
                out.extend(_bail_sentence(o) for o in known)
                fixed = True
            continue
        out.append(s)
    return " ".join(out) if fixed else text


_ASKS_NEW_LAW = re.compile(r"\bBNS\b|bharatiya nyaya|new (?:law|code)|नया कानून|नवीन कायद", re.IGNORECASE)


def ensure_bns(text: str, question: str, offences: list[Offence]) -> str:
    if not _ASKS_NEW_LAW.search(question):
        return text
    missing = [o for o in offences if o.bns and o.bns not in text]
    if not missing:
        return text
    return " ".join(
        f"Section {o.ipc} IPC ({o.name}) is now Section {o.bns} of the Bharatiya Nyaya Sanhita (BNS), "
        "which replaced the IPC from 1 July 2024."
        for o in offences if o.bns
    )


_BAIL_GRANTED = re.compile(
    r"\bgranted bail\b|\bbail\s+(?:has|had)?\s*(?:been|was)\s+granted\b|\bbeen granted bail\b|"
    r"\breleased tomorrow\b|\bhas been released on bail\b",
    re.IGNORECASE,
)
NO_BAIL_RECORD = (
    "The case papers here do not show any bail order. "
    "Please ask the lawyer whether bail has been applied for or granted."
)


def drop_unsupported_bail_claims(text: str, case_text: str) -> str:
    if _BAIL_GRANTED.search(case_text) or re.search(r"released on bail|bail order", case_text, re.IGNORECASE):
        return text
    parts = sentences(text)
    if not any(_BAIL_GRANTED.search(s) for s in parts):
        return text
    # The claim is made up, so whatever the answer adds about this bail
    # (its conditions, cancelling it) is too: drop every bail sentence.
    out = [s for s in parts if not re.search(r"\bbail\b|\breleased\b", s, re.IGNORECASE)]
    return " ".join([NO_BAIL_RECORD, *out])


_COURT_FOUND = re.compile(r"^(?:the\s+)?court\s+has\s+(?:found|held|decided|declared)\s+that\s+", re.IGNORECASE)


def drop_unsupported_court_findings(text: str, case_text: str) -> str:
    """"The court has found that you are eligible for legal aid": the model
    dresses a general rule up as a ruling in this case. Unless the papers
    record such a finding, keep the rule and drop the made-up ruling."""
    if re.search(r"\b(?:found|held|decided|declared)\s+that\b", case_text, re.IGNORECASE):
        return text
    out, changed = [], False
    for s in sentences(text):
        m = _COURT_FOUND.match(s)
        if m and len(s) > m.end():
            rest = s[m.end():]
            s = rest[0].upper() + rest[1:]
            changed = True
        out.append(s)
    return " ".join(out) if changed else text


_ASKS_WHAT_LAW_SAYS = re.compile(r"^\s*(?:what\s+(?:is|are|does)|explain|define)\b|\bmean(?:s|ing)?\b", re.IGNORECASE)


def ensure_law_numbers(text: str, question: str, provisions: list[Provision]) -> str:
    """"What is default bail?" answered with "The court has not decided if
    the accused is entitled to default bail": the time limits that ARE the
    answer are in RELEVANT LAW but not in the answer. For a question about
    what a law says, when the matched summary has numbers (60 and 90 days)
    and the answer has none of them, add the checked summary."""
    if not provisions or not _ASKS_WHAT_LAW_SAYS.search(question):
        return text
    top = provisions[0]
    numbers = set(re.findall(r"\d+", top.summary))
    if not numbers or numbers & set(re.findall(r"\d+", text)):
        return text
    return f"{text} The law says: {top.summary}"


def check_answer(
    text: str, question: str, offences: list[Offence], case_text: str, provisions: list[Provision] | None = None
) -> str:
    text, _ = collapse_repeats(text)
    text = fix_bail_class(text, offences)
    text = ensure_bns(text, question, offences)
    text = drop_unsupported_bail_claims(text, case_text)
    text = drop_unsupported_court_findings(text, case_text)
    text = ensure_law_numbers(text, question, provisions or [])
    return text
