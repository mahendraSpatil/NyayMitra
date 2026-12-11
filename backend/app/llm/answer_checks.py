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
- drop_unknown_judgments / drop_unknown_articles: a sentence naming a
  court judgment or an Article of the Constitution that was not in
  RELEVANT LAW is removed (the model invents case names).
- ensure_precedent: "what has the Supreme Court said?" answered without
  naming any of the judgments it was given gets the first one added.

Each check only touches sentences that match a narrow pattern; a correct
answer passes through unchanged.
"""

import re

from .precedent_kb import Article, Judgment
from .statute_kb import Offence, Provision

_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+(?=[A-Z\"'(\u0900-\u097F])")
# Abbreviations, the "v." of a case name, and initials ("D.K. Basu", "U.P.").
_ABBREVIATION = re.compile(
    r"\b(?:Rs|No|Sec|Dr|Mr|Mrs|Ms|Smt|Shri|vs|v|St|Hon|i\.e|e\.g)\.$|(?:^|[\s.(])[A-Z]\.$", re.IGNORECASE
)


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


def drop_unsupported_bail_claims(text: str, case_text: str, has_case: bool = True) -> str:
    if _BAIL_GRANTED.search(case_text) or re.search(r"released on bail|bail order", case_text, re.IGNORECASE):
        return text
    parts = sentences(text)
    if not any(_BAIL_GRANTED.search(s) for s in parts):
        return text
    if not has_case:
        # A general question with no case: just drop the made-up claim.
        return " ".join(s for s in parts if not _BAIL_GRANTED.search(s)) or text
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
    if not provisions:
        return text
    top = provisions[0]
    # "How long will the case take?" / "what punishment?": the national
    # figures and the rules are the answer, however the question is put.
    if not _ASKS_WHAT_LAW_SAYS.search(question) and top.key not in ("case_duration", "sentencing"):
        return text
    if top.key == "sentencing" and re.search(r"\d", text):
        return text  # the answer already gives the range for the charge
    numbers = set(re.findall(r"\d+", top.summary))
    if not numbers or numbers & set(re.findall(r"\d+", text)):
        return text
    return f"{text} The law says: {top.summary}"


# "Arnesh Kumar v. State of Bihar", "Hussainara Khatoon vs State of Bihar":
# the first party's capitalised words, then v./vs./versus.
_CASE_NAME = re.compile(
    r"\b((?:[A-Z][\w.'&-]*\s+){0,4}[A-Z][\w.'&-]*)\s+(?:v\.|vs\.?|versus)\s+[A-Z]"
)
_STOP = {"the", "state", "of", "and", "in", "union", "india", "re", "court", "supreme", "high", "case"}


def _known_case(first_party: str, judgments: list[Judgment]) -> bool:
    words = {w.lower().strip(".,'") for w in first_party.split()} - _STOP
    if not words:
        return True  # "State v. ..." alone tells us nothing; leave it
    for j in judgments:
        if words & ({w.lower().strip(".,'") for w in j.name.split()} - _STOP):
            return True
    return False


def drop_unknown_judgments(text: str, judgments: list[Judgment]) -> str:
    out, changed = [], False
    for s in sentences(text):
        names = [m.group(1) for m in _CASE_NAME.finditer(s)]
        if names and not all(_known_case(n, judgments) for n in names):
            changed = True
            continue
        out.append(s)
    if not changed:
        return text
    return " ".join(out) if out else (
        "I can only refer to court judgments I have checked, and none of them answers this. Please ask the lawyer."
    )


_ARTICLE = re.compile(r"\barticles?\s+(\d{1,3}[A-Z]?)(?:\s*\(\d+\))?", re.IGNORECASE)


def drop_unknown_articles(text: str, law_text: str) -> str:
    """An Article number is kept only if RELEVANT LAW mentions it."""
    allowed = {m.group(1).upper() for m in _ARTICLE.finditer(law_text)}
    out, changed = [], False
    for s in sentences(text):
        numbers = {m.group(1).upper() for m in _ARTICLE.finditer(s)}
        if numbers - allowed:
            changed = True
            continue
        out.append(s)
    if not changed:
        return text
    return " ".join(out) if out else "Please ask the lawyer which part of the Constitution applies here."


_ASKS_PRECEDENT = re.compile(
    r"past (case|judg)|previous (case|judg)|similar case|other cases|case ?law|precedent|judg(e)?ments?|ruling|landmark|"
    r"supreme court|high court (said|held)|पिछले|पुराने|फैसले|निर्णय|निकाल|सुप्रीम कोर्ट|सर्वोच्च न्यायालय|पूर्वीचे|खटले",
    re.IGNORECASE,
)
_ASKS_CONSTITUTION = re.compile(r"constitution|fundamental right|\barticles?\s+\d|संविधान|मौलिक|मूलभूत|राज्यघटना", re.IGNORECASE)


def ensure_precedent(text: str, question: str, judgments: list[Judgment], articles: list[Article]) -> str:
    """The family asked what the courts or the Constitution say, the
    checked material was in front of the model, and the answer names
    none of it: add the first judgment / Article in plain words."""
    low = text.lower()
    if judgments and _ASKS_PRECEDENT.search(question) and not any(n in low for j in judgments for n in j.names):
        j = judgments[0]
        text = f"{text} In {j.label}, the Supreme Court held: {j.holding}".strip()
    if articles and _ASKS_CONSTITUTION.search(question):
        numbers = {m.group(1).upper() for m in _ARTICLE.finditer(text)}
        if not any(a.number in numbers for a in articles):
            a = articles[0]
            text = f"{text} {a.label} ({a.title}) says: {a.summary}".strip()
    return text


# With no case open, the model sometimes invents one ("The accused was
# involved in a robbery and has been convicted", "The court found the
# accused not guilty"). There is no case to describe: drop such sentences.
_INVENTED_CASE = re.compile(
    r"^(?:the accused|he|she|your relative)\s+(?:was|has been|had been|is)\s+"
    r"(?:involved|convicted|arrested|charged|accused|found|sentenced|acquitted|released|granted)\b|"
    r"^(?:the\s+)?court\s+(?:has\s+)?(?:also\s+)?(?:found|directed|ordered|passed|decided|sentenced|acquitted|convicted)\b",
    re.IGNORECASE,
)
# The NCRB figures are waiting time in jail, not how long cases take.
_MISREAD_STATS = re.compile(
    r"\bmost (?:cases|trials)\b[^.]*\b(?:resolved|decided|finished|completed|over|end|disposed)\b", re.IGNORECASE
)


def drop_invented_case_facts(text: str, has_case: bool) -> str:
    parts = sentences(text)
    kept = [s for s in parts if not _MISREAD_STATS.search(s) and (has_case or not _INVENTED_CASE.search(s))]
    if len(kept) == len(parts):
        return text
    return " ".join(kept) if kept else text


def check_answer(
    text: str,
    question: str,
    offences: list[Offence],
    case_text: str,
    provisions: list[Provision] | None = None,
    judgments: list[Judgment] | None = None,
    articles: list[Article] | None = None,
    law_text: str | None = None,
    has_case: bool = True,
) -> str:
    text, _ = collapse_repeats(text)
    text = drop_invented_case_facts(text, has_case)
    text = drop_unknown_judgments(text, judgments or [])
    if law_text is not None:  # the full RELEVANT LAW text the model saw
        text = drop_unknown_articles(text, law_text)
    text = fix_bail_class(text, offences)
    text = ensure_bns(text, question, offences)
    text = drop_unsupported_bail_claims(text, case_text, has_case)
    text = drop_unsupported_court_findings(text, case_text)
    text = ensure_law_numbers(text, question, provisions or [])
    text = ensure_precedent(text, question, judgments or [], articles or [])
    return text
