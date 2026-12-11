"""A small, hand-written reference of the procedural rights that matter
most to an undertrial's family, given to the model as RELEVANT LAW.

Why it exists: without any law text the model answers law questions from
memory, and nyaymitra-v2 got Section 436A CrPC wrong when tested that way
(demo/.state/compare.json). Grounding the answer in a short, checked
summary fixes that for the questions families ask most.

What it is NOT: the bare Act text, or a complete retrieval system. Each
entry is a plain-language summary of the CrPC 1973 section and the BNSS
2023 section that replaced it (BNSS applies to cases registered from
1 July 2024). Every entry must be checked against the official text by
the project guide or a lawyer before public use; KB_REVIEWED_BY records
who did that. Retrieval is keyword matching on the question, which keeps
the behaviour predictable and testable.
"""

import re
from dataclasses import dataclass

KB_VERSION = "2026-11-20"
KB_REVIEWED_BY = ""  # fill in name + date once a lawyer/guide has checked every entry


@dataclass(frozen=True)
class Provision:
    key: str
    title: str
    summary: str
    patterns: tuple[str, ...]  # regexes matched against the lower-cased question


PROVISIONS: tuple[Provision, ...] = (
    Provision(
        key="max_undertrial_detention",
        title="Section 436A CrPC / Section 479 BNSS — maximum time an undertrial can be kept in jail",
        summary=(
            "If an undertrial has spent up to half of the maximum jail term for the offence, "
            "the court shall release them on a personal bond, with or without sureties. "
            "Under Section 436A CrPC this does not cover offences punishable with death. "
            "Under Section 479 BNSS it also does not cover offences punishable with life imprisonment. "
            "Under Section 479 BNSS a first-time offender (never convicted before) is to be released "
            "after one-third of the maximum term. The court can order longer detention only after hearing "
            "the Public Prosecutor and giving written reasons. Time lost because of delay caused by the accused "
            "is not counted. No undertrial can be kept in jail longer than the maximum sentence for the offence. "
            "Under BNSS the jail superintendent must apply to the court once the period is completed."
        ),
        patterns=(r"436\s*-?\s*a", r"\b479\b", r"undertrial", r"under-trial", r"विचाराधीन", r"अंडरट्रायल",
                  r"(कितने|किती)\s+(दिन|दिवस|साल|वर्ष).*(जेल|कैद|तुरुंग|कारागृह)", r"how long.*(jail|prison|inside|without (a )?(verdict|trial|judgment))",
                  r"(half|one.third).*(sentence|punishment)", r"personal bond", r"(kept|keep|stay).*(jail|prison)"),
    ),
    Provision(
        key="default_bail",
        title="Section 167(2) CrPC / Section 187 BNSS — time limit for the charge sheet (default bail)",
        summary=(
            "Police custody can be at most 15 days in total; after that the person is in judicial custody (jail). "
            "If the police do not file the charge sheet within 90 days (offences punishable with death, life "
            "imprisonment or at least 10 years) or 60 days (all other offences), the accused gets a right to bail, "
            "called default bail, if they apply for it and are ready to give bail. The right must be claimed "
            "before the charge sheet is filed."
        ),
        patterns=(r"charge.?sheet", r"chargesheet", r"आरोप\s?पत्र", r"चार्जशीट", r"दोषारोपपत्र", r"\b167\b", r"\b187\b", r"default bail", r"डिफ़ॉल्ट", r"डिफॉल्ट", r"60 days", r"90 days",
                  r"police custody", r"judicial custody", r"remand"),
    ),
    Provision(
        key="production_24h",
        title="Section 57 CrPC / Section 58 BNSS and Article 22(2) of the Constitution — 24 hours to reach a magistrate",
        summary=(
            "A person arrested without a warrant must be produced before the nearest magistrate within 24 hours, "
            "not counting travel time. Police cannot keep them longer without the magistrate's order."
        ),
        patterns=(r"24 hours", r"twenty.four hours", r"(24|२४)\s*(घंटे|घंटों|तास)", r"मजिस्ट्रेट", r"दंडाधिकारी",
                  r"how many hours", r"\b57\b", r"\b58\b", r"magistrate", r"produce", r"article 22"),
    ),
    Provision(
        key="grounds_of_arrest",
        title="Section 50 CrPC / Section 47 BNSS — right to know why they were arrested",
        summary=(
            "Police must tell the arrested person the full reasons (grounds) for the arrest. If the offence is "
            "bailable, police must also tell them they have a right to bail. Under Section 50A CrPC / Section 48 BNSS "
            "police must inform a relative or friend about the arrest and where the person is held."
        ),
        # Not "why was he arrested?" — that asks about the case's facts, and
        # with this rule in view the model claimed police broke it.
        patterns=(r"grounds? of arrest", r"right to know", r"गिरफ्तारी\s+(का|के)\s+कारण", r"अटकेचे\s+कारण", r"(police|they) (did not|didn't|never) (tell|inform)",
                  r"\b50a?\b", r"\b47\b", r"\b48\b", r"(inform|tell).*(family|relative)"),
    ),
    Provision(
        key="bailable_bail",
        title="Section 436 CrPC / Section 478 BNSS — bail in bailable offences",
        summary=(
            "For a bailable offence, bail is a right: the police or the court must release the person once they give "
            "bail (with or without sureties). A poor person who cannot arrange sureties can be released on a personal bond."
        ),
        patterns=(r"bailable", r"\bbail\b", r"\b436\b(?!\s*-?\s*a)", r"\b478\b", r"surety", r"sureties", r"जमानत", r"जामीन"),
    ),
    Provision(
        key="non_bailable_bail",
        title="Sections 437 and 439 CrPC / Sections 480 and 483 BNSS — bail in non-bailable offences",
        summary=(
            "For a non-bailable offence, bail is not automatic; the court decides. A magistrate can grant bail under "
            "Section 437 CrPC / 480 BNSS, and the Sessions Court or High Court under Section 439 CrPC / 483 BNSS. "
            "The court looks at things like how serious the offence is, the evidence, and whether the person might "
            "run away or influence witnesses. The family's lawyer files the bail application."
        ),
        patterns=(r"\bbail\b", r"non.bailable", r"\b437\b", r"\b439\b", r"\b480\b", r"\b483\b", r"get out", r"release",
                  r"जमानत", r"जामीन", r"रिहा", r"सुटका"),
    ),
    Provision(
        key="legal_aid",
        title="Article 39A of the Constitution, Section 12 Legal Services Authorities Act 1987, Section 304 CrPC / Section 341 BNSS — free lawyer",
        summary=(
            "A person in custody is entitled to free legal services. The family can ask the District Legal Services "
            "Authority (DLSA) at the district court, or the court itself, for a free lawyer. In a trial, if the accused "
            "cannot afford a lawyer, the court must give one at the State's cost."
        ),
        patterns=(r"legal aid", r"free (lawyer|advocate|legal)", r"afford", r"no (lawyer|advocate)", r"\bdlsa\b",
                  r"वकील\s+नहीं", r"वकील\s+नाही", r"मुफ्त", r"मोफत", r"कानूनी\s+सहायता", r"विधी\s+सेवा",
                  r"पैसे\s+(भी\s+)?(नहीं|नाहीत|नाही)",
                  r"\b304\b", r"\b341\b", r"39a", r"(need|get|find).*(lawyer|advocate)"),
    ),
    Provision(
        key="case_duration",
        title="How long a criminal case can take — national figures and time limits",
        summary=(
            "No one can say exactly how long one case will take; it depends on the court, the number of witnesses "
            "and how often hearings are adjourned. How long people in jail have been waiting so far (NCRB Prison "
            "Statistics India 2024, all of India, on 31 December 2024): of 3,71,440 undertrials, about 70% had been in "
            "jail for less than a year, 14% for 1 to 2 years, 8% for 2 to 3 years, 6% for 3 to 5 years and 2% for more "
            "than 5 years. These figures are waiting time in jail, not how long cases take. "
            "Rules that limit the waiting: bail after 60 days — if a magistrate's trial for a non-bailable offence is "
            "not finished within 60 days of the first date fixed for evidence, an accused kept in custody all that "
            "time should get bail unless the magistrate records reasons (Section 437(6) CrPC / Section 480(6) BNSS). "
            "Under the BNSS the judgment should come within 30 days of the end of arguments (45 at most, Section 258 "
            "BNSS). No undertrial may stay in jail beyond half the maximum sentence without the court's written "
            "reasons (Section 436A CrPC / Section 479 BNSS)."
        ),
        patterns=(r"how long.*(case|trial|hearing|court).*(take|last|run|go on|continue|finish|end)",
                  r"how (long|many (years|months)).*(case|trial)", r"when will (the |this |his |her )?(case|trial) (end|finish|be over)",
                  r"(case|trial) (take|last|run)s?", r"(कितना|कितने)\s+(समय|साल|महीने).*(केस|मामला|मुकदमा|ट्रायल)",
                  r"(केस|मामला|मुकदमा).*(कब तक|कितना समय|कितने समय|कितने साल)", r"खटला.*(किती|कधी)", r"किती\s+(वेळ|वर्षे|महिने)"),
    ),
    Provision(
        key="sentencing",
        title="What punishment is possible — how sentencing works",
        summary=(
            "The law for each offence sets the most (and sometimes the least) punishment; the judge decides the actual "
            "sentence within it only if the accused is convicted, after hearing both sides on the sentence. Nobody can "
            "know the sentence in advance. Time already spent in jail as an undertrial is subtracted from any jail "
            "sentence (Section 428 CrPC / Section 468 BNSS). For offences not punishable with death or life "
            "imprisonment, the court may release a convicted person on probation of good conduct instead of sending "
            "them to jail, especially a first-time offender (Section 4 of the Probation of Offenders Act 1958)."
        ),
        patterns=(r"punish", r"sentence", r"how many years.*(jail|prison|inside)", r"(jail|prison) term", r"what (will|can) (happen|he get|she get)",
                  r"\bsaza\b", r"सजा", r"सज़ा", r"शिक्षा", r"कितने साल.*(जेल|सजा)", r"probation", r"first.time offender"),
    ),
    Provision(
        key="meet_lawyer",
        title="Section 41D CrPC / Section 38 BNSS — right to meet a lawyer",
        summary=(
            "An arrested person may meet a lawyer of their choice during interrogation, though not for the whole of it."
        ),
        patterns=(r"\b41d\b", r"\b38\b", r"meet.*(lawyer|advocate)", r"वकील\s+से\s+मिल", r"वकिलाला\s+भेट", r"talk to.*(lawyer|advocate)", r"interrogat"),
    ),
)

_BY_KEY = {p.key: p for p in PROVISIONS}

# Said before the summaries so the model does not read a duty ("police
# must tell...") as a statement about what happened in this case.
LAW_HEADER = (
    "General rules of law. They apply to everyone and do not say what happened in this case. "
    "Use them only to explain the law; never claim the police or the court did or did not follow them."
)


def find_provisions(question: str, limit: int = 2) -> list[Provision]:
    """Provisions whose patterns match the question, most matches first
    (ties keep the order above). Empty when nothing matches — the caller
    then sends no law text rather than an unrelated one."""
    q = re.sub(r"\s+", " ", question.lower())
    scored = []
    for order, p in enumerate(PROVISIONS):
        hits = sum(1 for pat in p.patterns if re.search(pat, q))
        if hits:
            scored.append((-hits, order, p))
    scored.sort()
    return [p for _, _, p in scored[:limit]]


@dataclass(frozen=True)
class Offence:
    ipc: str
    name: str
    bns: str
    punishment: str
    cognizable: bool | None
    bailable: bool | None
    note: str = ""


# Common IPC offences: punishment (IPC), classification in the First
# Schedule of the CrPC 1973, and the BNS 2023 section that replaced it.
# Same review rule as PROVISIONS above (KB_REVIEWED_BY). State amendments
# can change a classification; the summary says so.
OFFENCES: dict[str, Offence] = {o.ipc: o for o in (
    Offence("302", "murder", "103(1)", "death or imprisonment for life, and fine", True, False),
    Offence("304A", "causing death by negligence", "106(1)", "up to 2 years, or fine, or both", True, True,
            "Section 106(1) BNS raises the maximum to 5 years."),
    Offence("307", "attempt to murder", "109", "up to 10 years and fine; up to life imprisonment if hurt is caused", True, False),
    Offence("323", "voluntarily causing hurt", "115(2)", "up to 1 year, or fine up to Rs 1,000, or both", False, True),
    Offence("354", "assault or criminal force on a woman to outrage her modesty", "74", "1 to 5 years and fine", True, False),
    Offence("376", "rape", "64", "rigorous imprisonment of at least 10 years, up to life, and fine", True, False),
    Offence("379", "theft", "303(2)", "up to 3 years, or fine, or both", True, False),
    Offence("392", "robbery", "309(4)", "rigorous imprisonment up to 10 years and fine (up to 14 years on a highway at night)", True, False),
    Offence("406", "criminal breach of trust", "316(2)", "up to 3 years, or fine, or both", True, False),
    Offence("411", "dishonestly receiving stolen property", "317(2)", "up to 3 years, or fine, or both", True, False),
    Offence("420", "cheating", "318(4)", "up to 7 years and fine", True, False),
    Offence("498A", "cruelty to a woman by her husband or his relatives", "85", "up to 3 years and fine", True, False),
    Offence("506", "criminal intimidation", "351(2)", "up to 2 years, or fine, or both (up to 7 years for a threat to kill or cause grievous hurt)", False, True),
    Offence("34", "acts done by several persons with a common intention", "3(5)", "not an offence by itself: each person is liable as if he alone did the act", None, None),
)}

# Questions about the charge itself, where the case's own sections help.
_CHARGE_WORDS = re.compile(
    r"bail|punish|sentence|jail term|years|offen[cs]e|charge|section|crime|accused of|serious|cognizable|"
    r"जमानत|जामीन|सजा|शिक्षा|अपराध|गुन्हा|धारा|कलम", re.IGNORECASE)
_SECTION_IN_TEXT = re.compile(r"(?<![\d(])(\d{2,3}[A-Za-z]?)(?![\d)])")


def _offence_text(o: Offence) -> str:
    """Bail class first: a small model weighs the opening words most, and
    calling a non-bailable offence bailable is the costliest mistake."""
    head = f"Section {o.ipc} IPC ({o.name})"
    if o.bailable is None:
        kind = ""
    elif o.bailable:
        kind = (f": BAILABLE and {'cognizable' if o.cognizable else 'non-cognizable'} under the First Schedule of the CrPC, "
                "so bail is a right.")
    else:
        kind = (f": NON-BAILABLE and {'cognizable' if o.cognizable else 'non-cognizable'} under the First Schedule of the CrPC, "
                "so bail is not automatic: the court decides.")
    text = (f"{head}{kind or '.'} Punishment under the IPC: {o.punishment}. It is now Section {o.bns} BNS."
            f"{' ' + o.note if o.note else ''}")
    if kind:
        text += " A state amendment can change the classification; the lawyer can confirm."
    return text


def offences_for(question: str, case_sections: tuple[str, ...] = ()) -> list[Offence]:
    """Offences the question names by section number, plus the case's own
    charged sections when the question is about the charge or bail."""
    wanted: list[str] = [m.group(1).upper() for m in _SECTION_IN_TEXT.finditer(question)]
    if _CHARGE_WORDS.search(question):
        wanted += [c.upper() for c in case_sections]
    seen, out = set(), []
    for number in wanted:
        if number in OFFENCES and number not in seen:
            seen.add(number)
            out.append(OFFENCES[number])
    return out


def _matches(question: str, limit: int, case_sections: tuple[str, ...]) -> tuple[list[Offence], list[Provision]]:
    offences = offences_for(question, case_sections)
    found = find_provisions(question, limit + 1 if offences else limit)
    # When the offence's bail class is known, the summary for the other
    # class only invites a wrong mix-up ("theft is bailable").
    kinds = {o.bailable for o in offences if o.bailable is not None}
    if kinds == {False}:
        found = [p for p in found if p.key != "bailable_bail"]
    elif kinds == {True}:
        found = [p for p in found if p.key != "non_bailable_bail"]
    return offences, found[:limit]


def law_for(question: str, case_sections: tuple[str, ...] = (), limit: int = 2) -> tuple[list[Offence], list[Provision]]:
    """The offences and provisions statute_context() puts in RELEVANT LAW."""
    return _matches(question, limit, case_sections)


def statute_context(question: str, limit: int = 2, case_sections: tuple[str, ...] = ()) -> str:
    """RELEVANT LAW block for the prompt ("" when nothing matches).
    case_sections: IPC section numbers the case is charged under ("379")."""
    offences, found = _matches(question, limit, case_sections)
    if not found and not offences:
        return ""
    parts = [_offence_text(o) for o in offences]  # the most specific first
    parts += [f"{p.title}:\n{p.summary}" for p in found]
    return LAW_HEADER + "\n\n" + "\n\n".join(parts)


def question_topics(question: str, case_sections: tuple[str, ...] = ()) -> list[str]:
    """Short English names of what the question is about, from the same
    matches statute_context() uses ("free lawyer", "theft"). Given to the
    model next to a Hindi or Marathi question so it knows what is asked."""
    offences, found = _matches(question, 2, case_sections)
    out = [f"Section {o.ipc} IPC ({o.name})" for o in offences]
    out += [p.title.split(" — ", 1)[-1] for p in found]
    return out
