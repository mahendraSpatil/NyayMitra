"""Past Supreme Court judgments and Articles of the Constitution that
matter most to an undertrial's family, given to the model next to
RELEVANT LAW so it can answer "what has the Supreme Court said?" or "what
does the Constitution say?" even when no file is uploaded.

This is the "past cases" (Precedent RAG) feature from the registration
synopsis, sized for a free server: a small, checked collection searched
by keyword, not a vector index over every Indian judgment. That keeps
answers predictable and testable, needs no extra memory, and means the
model can only cite judgments a person has checked.

Every entry was checked on 12 Dec 2026 against public reports (Supreme
Court Reports, SCC citations in Indian Kanoon, SCC Online, Project 39A,
CHRI). Each holding is a plain-language summary, not the judgment's
words. Like statute_kb.py, a lawyer or the project guide should sign off
on every entry before public use (KB_REVIEWED_BY).
"""

import re
from dataclasses import dataclass
from urllib.parse import quote_plus

from .statute_kb import OFFENCES

KB_VERSION = "2026-12-12"
KB_REVIEWED_BY = ""  # fill in name + date once a lawyer/guide has checked every entry


@dataclass(frozen=True)
class Judgment:
    key: str
    name: str
    year: int
    citation: str
    holding: str
    # Words that identify the case when it is named in a question or an
    # answer ("arnesh", "basu"), lower-case.
    names: tuple[str, ...]
    patterns: tuple[str, ...]  # regexes matched against the lower-cased question

    @property
    def label(self) -> str:
        return f"{self.name} ({self.year})"

    @property
    def url(self) -> str:
        """A search for the judgment on Indian Kanoon (free, public): always
        a working link, unlike a guessed document address."""
        return "https://indiankanoon.org/search/?formInput=" + quote_plus(f"{self.name} {self.year}")


@dataclass(frozen=True)
class Article:
    number: str
    title: str
    summary: str
    patterns: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"Article {self.number} of the Constitution"

    @property
    def url(self) -> str:
        return "https://indiankanoon.org/search/?formInput=" + quote_plus(f"Article {self.number} Constitution of India")


JUDGMENTS: tuple[Judgment, ...] = (
    Judgment(
        key="hussainara",
        name="Hussainara Khatoon v. Home Secretary, State of Bihar",
        year=1979,
        citation="(1980) 1 SCC 98",
        holding=(
            "A speedy trial is part of the right to life and personal liberty under Article 21. "
            "Thousands of undertrials in Bihar had been in jail for years, some longer than the maximum sentence "
            "for their offence, and the Court ordered their release. It also held that the State must give a free "
            "lawyer to an accused who cannot afford one."
        ),
        names=("hussainara",),
        patterns=(r"speedy", r"delay", r"(years|long).*(jail|prison|trial)", r"(jail|prison).*(years|long)",
                  r"undertrial", r"under-trial", r"विचाराधीन", r"(trial|case).*(slow|not start|pending)", r"no (trial|hearing)"),
    ),
    Judgment(
        key="bhim_singh",
        name="Bhim Singh v. Union of India",
        year=2014,
        citation="(2015) 13 SCC 605",
        holding=(
            "The Court ordered that undertrials who have spent half the maximum sentence for their offence "
            "(Section 436A CrPC, now Section 479 BNSS) be identified and released. Magistrates and judges were told "
            "to hold sittings in every jail for this, except in cases punishable with death."
        ),
        names=("bhim singh",),
        patterns=(r"436\s*-?\s*a", r"\b479\b", r"half", r"undertrial", r"under-trial",
                  r"विचाराधीन", r"(कितने|किती)\s+(दिन|दिवस|साल|वर्ष)"),
    ),
    Judgment(
        key="arnesh_kumar",
        name="Arnesh Kumar v. State of Bihar",
        year=2014,
        citation="(2014) 8 SCC 273",
        holding=(
            "For offences punishable with up to 7 years in jail, arrest should be the exception. Police must record "
            "why an arrest is necessary under Section 41 CrPC, and otherwise give a notice to appear (Section 41A CrPC). "
            "A magistrate must not order further detention without reading those reasons and being satisfied."
        ),
        names=("arnesh",),
        patterns=(r"arrest", r"गिरफ्तार", r"अटक", r"\b41a?\b", r"seven years", r"7 years", r"notice"),
    ),
    Judgment(
        key="dk_basu",
        name="D.K. Basu v. State of West Bengal",
        year=1996,
        citation="(1997) 1 SCC 416",
        holding=(
            "The Court laid down rules for every arrest: police must wear clear name tags, prepare an arrest memo signed "
            "by a witness and the arrested person, inform a relative or friend of the arrest and the place of custody, "
            "get a medical examination, and let the person meet a lawyer during interrogation, though not for all of it."
        ),
        names=("basu",),
        patterns=(r"arrest", r"गिरफ्तार", r"अटक", r"custody", r"torture", r"beat", r"(inform|tell).*(family|relative)",
                  r"memo", r"medical", r"interrogat"),
    ),
    Judgment(
        key="joginder_kumar",
        name="Joginder Kumar v. State of U.P.",
        year=1994,
        citation="(1994) 4 SCC 260",
        holding=(
            "Police having the power to arrest does not make every arrest justified. An arrest needs a reasonable belief "
            "that the person was involved and that arrest is necessary. The arrested person has a right to have a friend "
            "or relative told about the arrest and where they are held."
        ),
        names=("joginder",),
        patterns=(r"arrest", r"गिरफ्तार", r"अटक", r"(why|reason).*(arrest|picked up)", r"arrest.*(reason|why|without)", r"(inform|tell).*(family|relative|friend)"),
    ),
    Judgment(
        key="balchand",
        name="State of Rajasthan v. Balchand",
        year=1977,
        citation="(1977) 4 SCC 308",
        holding=(
            "The basic rule is bail, not jail, unless there are circumstances suggesting the accused may run away, "
            "repeat the offence or threaten witnesses."
        ),
        names=("balchand",),
        patterns=(r"\bbail\b", r"जमानत", r"जामीन", r"bail not jail", r"\bjail\b.*\bbail\b"),
    ),
    Judgment(
        key="satender_antil",
        name="Satender Kumar Antil v. Central Bureau of Investigation",
        year=2022,
        citation="(2022) 10 SCC 51",
        holding=(
            "The Court issued bail guidelines for the whole country. Bail applications should be decided within two weeks "
            "and anticipatory bail applications within six weeks. If police did not follow Sections 41 and 41A CrPC "
            "(the arrest rules), the accused is entitled to bail. Courts must help undertrials who stay in jail only "
            "because they cannot meet the bail conditions."
        ),
        names=("satender", "satendra", "antil"),
        patterns=(r"\bbail\b", r"जमानत", r"जामीन", r"(how long|when).*(bail|decide)", r"anticipatory",
                  r"(cannot|can't|unable).*(pay|afford|surety|sureties)", r"bail (amount|conditions?)"),
    ),
    Judgment(
        key="sanjay_chandra",
        name="Sanjay Chandra v. Central Bureau of Investigation",
        year=2011,
        citation="(2012) 1 SCC 40",
        holding=(
            "Bail is not meant to punish. Its purpose is to make sure the accused comes to the trial. Keeping a person "
            "in jail before conviction only because the charge is serious, or to teach a lesson, is wrong."
        ),
        names=("sanjay chandra",),
        patterns=(r"\bbail\b", r"जमानत", r"जामीन", r"serious", r"refus", r"denied", r"rejected"),
    ),
    Judgment(
        key="moti_ram",
        name="Moti Ram v. State of Madhya Pradesh",
        year=1978,
        citation="(1978) 4 SCC 47",
        holding=(
            "Bail amounts must take the accused person's means into account. A poor person must not be kept in jail "
            "because they cannot pay a large amount, and a court cannot refuse a surety only because the surety lives "
            "in another district. Release on a personal bond is allowed."
        ),
        names=("moti ram",),
        patterns=(r"(cannot|can't|unable|no money|poor).*(pay|afford|surety|sureties|bail)", r"bail amount", r"surety",
                  r"sureties", r"personal bond", r"पैसे", r"गरीब"),
    ),
    Judgment(
        key="rakesh_kumar_paul",
        name="Rakesh Kumar Paul v. State of Assam",
        year=2017,
        citation="(2017) 15 SCC 67",
        holding=(
            "For default bail, the 90-day limit applies only to offences with a minimum sentence of 10 years or more "
            "(or death or life imprisonment); for an offence punishable with up to 10 years the limit is 60 days. "
            "Once the limit passes without a charge sheet and the accused asks for bail, the right to default bail "
            "cannot be taken away."
        ),
        names=("rakesh kumar paul",),
        patterns=(r"default bail", r"डिफ़ॉल्ट", r"डिफॉल्ट", r"charge.?sheet", r"chargesheet", r"आरोप\s?पत्र", r"चार्जशीट", r"दोषारोपपत्र",
                  r"60 days", r"90 days", r"\b167\b", r"\b187\b"),
    ),
    Judgment(
        key="ravindran",
        name="M. Ravindran v. Intelligence Officer, Directorate of Revenue Intelligence",
        year=2020,
        citation="(2021) 2 SCC 485",
        holding=(
            "If the accused applies for default bail after the time limit and before the charge sheet is filed, the right "
            "is not lost because the police file the charge sheet later, or because the court delays deciding the "
            "application. The accused must be released once ready to give bail."
        ),
        names=("ravindran",),
        patterns=(r"default bail", r"charge.?sheet", r"chargesheet", r"आरोप\s?पत्र", r"चार्जशीट", r"दोषारोपपत्र",
                  r"\b167\b", r"\b187\b", r"filed (late|after)"),
    ),
    Judgment(
        key="khatri",
        name="Khatri v. State of Bihar",
        year=1980,
        citation="(1981) 1 SCC 627",
        holding=(
            "The right to a free lawyer starts when the accused is first brought before a magistrate, not only at the "
            "trial. The magistrate must tell the accused about this right, and the State cannot refuse because it lacks money."
        ),
        names=("khatri",),
        patterns=(r"legal aid", r"free (lawyer|advocate|legal)", r"afford", r"no (lawyer|advocate)", r"\bdlsa\b",
                  r"वकील\s+नहीं", r"वकील\s+नाही", r"मुफ्त", r"मोफत", r"(need|get|find).*(lawyer|advocate)"),
    ),
    Judgment(
        key="suk_das",
        name="Suk Das v. Union Territory of Arunachal Pradesh",
        year=1986,
        citation="(1986) 2 SCC 401",
        holding=(
            "A conviction was set aside because the poor accused was never told he could have a free lawyer. An accused "
            "does not lose the right to free legal aid just because they did not ask for it."
        ),
        names=("suk das",),
        patterns=(r"legal aid", r"free (lawyer|advocate|legal)", r"no (lawyer|advocate)", r"did ?n[o']t ask",
                  r"वकील\s+नहीं", r"वकील\s+नाही", r"without (a )?(lawyer|advocate)"),
    ),
    Judgment(
        key="nandini_satpathy",
        name="Nandini Satpathy v. P.L. Dani",
        year=1978,
        citation="(1978) 2 SCC 424",
        holding=(
            "Under Article 20(3) no one can be forced to give answers that may show they are guilty, and this protection "
            "applies during police questioning too. The person may have a lawyer present when questioned."
        ),
        names=("nandini satpathy", "satpathy"),
        patterns=(r"interrogat", r"question(ed|ing)", r"confess", r"forced", r"silent", r"self.incriminat", r"20\s*\(3\)",
                  r"statement"),
    ),
    Judgment(
        key="maneka_gandhi",
        name="Maneka Gandhi v. Union of India",
        year=1978,
        citation="(1978) 1 SCC 248",
        holding=(
            "Article 21 means more than following some law: any procedure that takes away a person's liberty must be "
            "fair, just and reasonable, not arbitrary."
        ),
        names=("maneka",),
        patterns=(r"article 21", r"personal liberty", r"fair (procedure|trial)", r"arbitrar", r"right to life"),
    ),
    Judgment(
        key="prisons_1382",
        name="Re: Inhuman Conditions in 1382 Prisons",
        year=2016,
        citation="(2016) 3 SCC 700",
        holding=(
            "The Court ordered an Undertrial Review Committee in every district, which meets regularly to find undertrials "
            "who should be released, such as those eligible under Section 436A CrPC or those still in jail after being "
            "granted bail because they cannot meet its conditions."
        ),
        names=("1382 prisons", "inhuman conditions"),
        patterns=(r"review committee", r"\burc\b", r"still (in )?(jail|prison)", r"prison condition", r"jail condition", r"(granted|got) bail.*(still|but).*(jail|inside)",
                  r"undertrial", r"under-trial"),
    ),
)

ARTICLES: tuple[Article, ...] = (
    Article(
        number="14",
        title="Equality before law",
        summary="The State shall not deny any person equality before the law or the equal protection of the laws.",
        patterns=(r"article 14\b", r"equal(ity)? (before|under) (the )?law", r"discriminat", r"same (rules|treatment)"),
    ),
    Article(
        number="20",
        title="Protection in respect of conviction for offences",
        summary=(
            "No one can be punished under a law made after the act, or more heavily than the law allowed at the time; "
            "no one can be prosecuted and punished twice for the same offence; and no accused can be forced to be a "
            "witness against themselves."
        ),
        patterns=(r"article 20\b", r"fundamental right", r"20\s*\(3\)", r"double jeopardy", r"(punished|tried) twice", r"self.incriminat",
                  r"forced (to )?(confess|speak|answer)", r"confess"),
    ),
    Article(
        number="21",
        title="Protection of life and personal liberty",
        summary=(
            "No person shall be deprived of life or personal liberty except according to procedure established by law. "
            "The Supreme Court has read this to include a fair procedure, a speedy trial and free legal aid."
        ),
        patterns=(r"article 21\b", r"personal liberty", r"right to life", r"fundamental right", r"मौलिक अधिकार",
                  r"मूलभूत हक्क", r"speedy", r"liberty"),
    ),
    Article(
        number="22",
        title="Protection against arrest and detention",
        summary=(
            "A person who is arrested must be told the grounds of arrest as soon as possible, has the right to consult "
            "and be defended by a lawyer of their choice, and must be produced before the nearest magistrate within "
            "24 hours (not counting travel time). These protections do not apply to preventive detention laws, which "
            "have their own safeguards."
        ),
        patterns=(r"article 22\b", r"fundamental right", r"arrest", r"गिरफ्तार", r"अटक", r"grounds", r"24 hours", r"magistrate"),
    ),
    Article(
        number="32",
        title="Right to move the Supreme Court",
        summary=(
            "A person can go directly to the Supreme Court to enforce a fundamental right, for example through a writ of "
            "habeas corpus against illegal detention."
        ),
        patterns=(r"article 32\b", r"habeas corpus", r"illegal(ly)? (detain|detention|custody)", r"supreme court directly"),
    ),
    Article(
        number="226",
        title="Power of High Courts to issue writs",
        summary=(
            "Every High Court can issue writs, including habeas corpus, to enforce fundamental rights and for other "
            "purposes within its territory."
        ),
        patterns=(r"article 226\b", r"habeas corpus", r"writ", r"high court"),
    ),
    Article(
        number="39A",
        title="Equal justice and free legal aid",
        summary=(
            "The State shall make sure the legal system promotes justice on equal terms and shall provide free legal aid, "
            "so that no citizen is denied justice because of lack of money or other disability. This is a Directive "
            "Principle; the Legal Services Authorities Act 1987 puts it into practice."
        ),
        patterns=(r"article 39\s*-?\s*a\b", r"39a", r"legal aid", r"free (lawyer|advocate|legal)", r"afford",
                  r"मुफ्त", r"मोफत", r"कानूनी\s+सहायता"),
    ),
)

_BY_NUMBER = {a.number: a for a in ARTICLES}

# A question that asks for past judgments or the Constitution as such.
ASKS_PRECEDENT = re.compile(
    r"past (case|judg)|previous (case|judg)|similar case|other cases|case ?law|precedent|judg(e)?ments?|ruling|landmark|"
    r"supreme court (said|says|held|decided|order)|what (has|did) the supreme court|high court (said|held)|"
    r"पिछले\s+(मामले|केस|फैसले)|पुराने\s+(मामले|फैसले)|फैसले|निर्णय|निकाल|न्यायनिर्णय|सुप्रीम कोर्ट|सर्वोच्च न्यायालय|पूर्वीचे|खटले",
    re.IGNORECASE,
)
ASKS_CONSTITUTION = re.compile(
    r"constitution|fundamental right|\barticles?\s+\d|संविधान|मौलिक अधिकार|मूलभूत हक्क|राज्यघटन", re.IGNORECASE
)
_ARTICLE_IN_TEXT = re.compile(r"\barticles?\s+(\d{1,3}[A-Z]?)", re.IGNORECASE)

HEADER = (
    "Past Supreme Court judgments and Articles of the Constitution. They state the general law and are not about "
    "this case. When you use one, name it exactly as written here, for example \"In Arnesh Kumar v. State of Bihar "
    "(2014), the Supreme Court held that ...\". Never name any other judgment."
)


def _hits(patterns: tuple[str, ...], q: str) -> int:
    return sum(1 for pat in patterns if re.search(pat, q))


def _named_in(text: str, judgment: Judgment) -> bool:
    low = text.lower()
    return any(n in low for n in judgment.names)


def _max_years(punishment: str) -> int | None:
    """Longest jail term in an offence's punishment text; None if death or life."""
    if re.search(r"death|life", punishment, re.IGNORECASE):
        return None
    years = [int(n) for n in re.findall(r"(\d+)\s+years?", punishment)]
    return max(years) if years else None


def find_judgments(question: str, case_sections: tuple[str, ...] = (), limit: int | None = None) -> list[Judgment]:
    """Judgments for the question: those it names first, then pattern
    matches (most matches first). One by default; two when the question
    asks for past cases. When it asks for past cases but nothing matches,
    the general ones for an undertrial: speedy trial, bail and, if every
    charged offence carries 7 years or less, the arrest rules."""
    q = re.sub(r"\s+", " ", question.lower())
    asks = bool(ASKS_PRECEDENT.search(question))
    limit = limit if limit is not None else (2 if asks else 1)

    named = [j for j in JUDGMENTS if _named_in(q, j)]
    # Not asked for past cases: only a judgment that clearly fits (two or
    # more matches), so an unrelated one is not dragged into the answer.
    need = 1 if asks else 2
    scored = sorted(
        ((-_hits(j.patterns, q), order, j) for order, j in enumerate(JUDGMENTS)
         if j not in named and _hits(j.patterns, q) >= need),
        key=lambda t: (t[0], t[1]),
    )
    found = named + [j for _, _, j in scored]

    if asks and not found:
        by_key = {j.key: j for j in JUDGMENTS}
        offences = [OFFENCES[s.upper()] for s in case_sections if s.upper() in OFFENCES]
        terms = [_max_years(o.punishment) for o in offences]
        if offences and all(t is not None and t <= 7 for t in terms):
            found = [by_key["arnesh_kumar"], by_key["satender_antil"]]
        else:
            found = [by_key["hussainara"], by_key["satender_antil"]]
    return found[:limit]


def find_articles(question: str, limit: int = 1) -> list[Article]:
    """Articles the question names, then pattern matches. Only when the
    question is about the Constitution, past cases, or names an Article;
    otherwise the law summaries already cover it."""
    q = re.sub(r"\s+", " ", question.lower())
    asks_constitution = bool(ASKS_CONSTITUTION.search(question))
    if not asks_constitution and not ASKS_PRECEDENT.search(question):
        return []
    named = list(dict.fromkeys(
        _BY_NUMBER[m.group(1).upper()] for m in _ARTICLE_IN_TEXT.finditer(question) if m.group(1).upper() in _BY_NUMBER
    ))
    scored = sorted(
        ((-_hits(a.patterns, q), order, a) for order, a in enumerate(ARTICLES) if a not in named and _hits(a.patterns, q)),
        key=lambda t: (t[0], t[1]),
    )
    found = named + [a for _, _, a in scored]
    if not found and asks_constitution:
        found = [_BY_NUMBER["21"], _BY_NUMBER["22"]]
    cap = 2 if asks_constitution else limit
    return found[: max(cap, len(named))]


def precedent_context(judgments: list[Judgment], articles: list[Article]) -> str:
    """The block appended to RELEVANT LAW ("" when there is nothing)."""
    if not judgments and not articles:
        return ""
    parts = [f"{a.label} ({a.title}):\n{a.summary}" for a in articles]
    parts += [f"{j.label}, Supreme Court of India, {j.citation}:\n{j.holding}" for j in judgments]
    return HEADER + "\n\n" + "\n\n".join(parts)


def mentioned_sources(text: str, judgments: list[Judgment], articles: list[Article]) -> list[Judgment | Article]:
    """The given judgments and Articles the answer actually names — what the
    app shows under the answer as its sources."""
    out: list[Judgment | Article] = [j for j in judgments if _named_in(text, j)]
    numbers = {m.group(1).upper() for m in _ARTICLE_IN_TEXT.finditer(text)}
    out += [a for a in articles if a.number in numbers]
    return out
