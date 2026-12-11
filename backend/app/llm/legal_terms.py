"""Plain-language meanings of the legal words families most often ask
about ("what is remand?", "what does acquittal mean?"), given to the model
as part of RELEVANT LAW so it explains them from checked text, not memory.

Same rules as statute_kb.py: short summaries, CrPC 1973 section with the
BNSS 2023 section that replaced it (cases registered from 1 July 2024),
keyword matching on the question, and a lawyer or the project guide must
sign off before public use (KB_REVIEWED_BY).
"""

import re
from dataclasses import dataclass

KB_VERSION = "2026-12-12"
KB_REVIEWED_BY = ""


@dataclass(frozen=True)
class Term:
    key: str
    title: str
    meaning: str
    patterns: tuple[str, ...]


TERMS: tuple[Term, ...] = (
    Term(
        "fir", "FIR (First Information Report) — Section 154 CrPC / Section 173 BNSS",
        "The first written report of a cognizable offence, recorded by the police. It starts the police investigation. "
        "It is not proof that the accused is guilty. The person who gave the information is entitled to a free copy. "
        "Under the BNSS it can also be given electronically, and a 'zero FIR' can be filed at any police station, "
        "which then sends it to the right one.",
        (r"\bfir\b", r"first information", r"एफ\.?आई\.?आर", r"एफआयआर", r"zero fir", r"प्राथमिकी"),
    ),
    Term(
        "charge_sheet", "Charge sheet (final police report) — Section 173 CrPC / Section 193 BNSS",
        "The report police file in court when the investigation is over. It lists the evidence, witnesses and the "
        "offences the police say were committed. After it is filed, the court decides whether to frame charges and "
        "start the trial. If the police find no evidence, they file a closure report instead.",
        (r"what is (a |the )?charge.?sheet", r"charge.?sheet (mean|means)", r"closure report", r"final report"),
    ),
    Term(
        "remand", "Remand (police custody and judicial custody) — Section 167 CrPC / Section 187 BNSS",
        "Remand is a magistrate's order to keep an arrested person in custody while the police investigate. In police "
        "custody the person is held at the police station and can be questioned; in judicial custody they are held in "
        "jail under the court's control. Police custody can be at most 15 days in total; after that the person stays in "
        "judicial custody (jail) until they get bail or the case ends.",
        (r"\bremand", r"police custody", r"judicial custody", r"रिमांड", r"पुलिस हिरासत", r"न्यायिक हिरासत", r"पोलीस कोठडी", r"न्यायालयीन कोठडी"),
    ),
    Term(
        "anticipatory_bail", "Anticipatory bail — Section 438 CrPC / Section 482 BNSS",
        "Bail asked for before an arrest, by a person who fears being arrested for a non-bailable offence. Only the "
        "Sessions Court or the High Court can grant it. If granted, the person is released on bail if they are arrested.",
        (r"anticipatory", r"pre.?arrest bail", r"अग्रिम जमानत", r"अटकपूर्व जामीन", r"\b438\b"),
    ),
    Term(
        "interim_bail", "Interim bail",
        "Temporary bail for a short period, given while the court decides the regular bail application, or for a "
        "reason such as a family emergency or medical treatment. The person must return to custody when it ends "
        "unless it is extended.",
        (r"interim bail", r"temporary (bail|release)", r"अंतरिम जमानत", r"अंतरिम जामीन"),
    ),
    Term(
        "bail_bond", "Bail bond, surety and personal bond",
        "A bail bond is a written promise to come to court on every date, with an amount that is lost if the promise is "
        "broken. A surety is a person who guarantees this and signs for the accused. A personal bond has no surety. "
        "The amount must not be too high for the person's means.",
        (r"bail bond", r"\bsurety", r"sureties", r"personal bond", r"जमानतदार", r"जामीनदार", r"मुचलका"),
    ),
    Term(
        "bail_cancel", "Cancelling bail",
        "A court can cancel bail and send the person back to custody if they break its conditions, for example by "
        "threatening witnesses, tampering with evidence, missing court dates or committing another offence.",
        (r"cancel(led|lation)? (of )?(the )?bail", r"bail (cancel|revok)", r"jumped bail", r"miss(ed)? (a |the )?(court )?date",
         r"जमानत रद्द", r"जामीन रद्द"),
    ),
    Term(
        "cognizable", "Cognizable and non-cognizable offences",
        "In a cognizable offence the police can register an FIR and arrest without a warrant (for example theft or "
        "murder). In a non-cognizable offence the police need the magistrate's permission to investigate and a "
        "warrant to arrest. The First Schedule of the CrPC (and of the BNSS) says which offences are which.",
        (r"cognizable", r"cognisable", r"संज्ञेय", r"दखलपात्र"),
    ),
    Term(
        "summons_warrant", "Summons and warrant",
        "A summons is a court order to appear on a date; not going can lead to a warrant. A warrant is a court order to "
        "the police to arrest a person and bring them to court. A bailable warrant lets the person be released on "
        "giving bail; a non-bailable warrant does not.",
        (r"summons", r"\bwarrant", r"समन", r"वारंट", r"नोटीस"),
    ),
    Term(
        "framing_charges", "Framing of charges and discharge",
        "After the charge sheet, the judge hears both sides and decides if there is enough material to try the accused. "
        "If yes, the judge frames charges, reads them to the accused and asks whether they plead guilty. If not, the "
        "accused is discharged, which ends the case at that stage.",
        (r"fram(e|ing) (of )?charges?", r"discharg", r"charges? (framed|frame)", r"आरोप तय", r"दोषमुक्त"),
    ),
    Term(
        "trial_stages", "Stages of a criminal trial",
        "Usually: FIR and investigation, charge sheet, framing of charges, prosecution evidence (witnesses are examined "
        "and cross-examined), the accused's statement, defence evidence, final arguments, and the judgment. If "
        "convicted, the court hears both sides on the sentence before deciding it.",
        (r"stages? of (a |the )?(trial|case)", r"what (happens|will happen)", r"आगे क्या होगा", r"पुढे काय", r"how does (a |the )?trial",
         r"next (stage|step)", r"process of (the )?(trial|case)", r"cross.?exam", r"evidence stage", r"final arguments?"),
    ),
    Term(
        "acquittal_conviction", "Acquittal and conviction",
        "Acquittal means the court found the accused not guilty, and they are set free in that case. Conviction means "
        "the court found them guilty; the court then decides the sentence. The prosecution must prove guilt beyond "
        "reasonable doubt.",
        (r"acquit", r"not guilty", r"what (is|does) (a )?conviction", r"बरी", r"निर्दोष"),
    ),
    Term(
        "appeal", "Appeal",
        "A person who is convicted can appeal to a higher court (for example from a magistrate's court to the Sessions "
        "Court, or from the Sessions Court to the High Court). "
        "The State or the victim can appeal against an acquittal in some cases. Time limits apply, so the lawyer "
        "should be asked quickly after the judgment.",
        (r"\bappeal", r"higher court", r"challenge (the )?(order|judgment|verdict)", r"अपील"),
    ),
    Term(
        "plea_bargaining", "Plea bargaining — Chapter XXIA CrPC / Chapter XXIII BNSS",
        "The accused can choose to plead guilty in return for a lighter sentence, for offences punishable with up to "
        "7 years. It is not allowed for offences against women or children below 14, or offences affecting the "
        "country's socio-economic condition. The court checks that the accused chose it freely.",
        (r"plea bargain", r"plead guilty", r"lighter sentence", r"admit (the )?(crime|guilt)"),
    ),
    Term(
        "parole_furlough", "Parole and furlough",
        "Parole and furlough are temporary releases for convicted prisoners, under each state's prison rules (parole "
        "for a reason such as a family emergency; furlough as a periodic break). An undertrial usually asks the court "
        "for interim bail instead.",
        (r"parole", r"furlough", r"पैरोल", r"संचित रजा"),
    ),
    Term(
        "quashing", "Quashing of an FIR — Section 482 CrPC / Section 528 BNSS",
        "The High Court has power to cancel (quash) an FIR or a criminal case if, for example, it shows no offence even "
        "if everything in it is true, or if continuing would be an abuse of the court's process.",
        (r"quash", r"cancel (the )?fir", r"\b528\b", r"fir (cancel|withdraw)"),
    ),
    Term(
        "compounding", "Compounding (settling) an offence — Section 320 CrPC / Section 359 BNSS",
        "Some less serious offences can be settled (compounded) between the victim and the accused, which ends the case "
        "and has the effect of an acquittal. Some need the court's permission. Serious offences cannot be compounded.",
        (r"compound", r"compromise", r"settle", r"take back (the )?(case|complaint)", r"withdraw (the )?(case|complaint)", r"समझौता", r"तडजोड", r"\b320\b", r"\b359\b"),
    ),
    Term(
        "victim_rights", "Rights of the victim",
        "The victim can get a free copy of the FIR, be told about the progress of the investigation, engage a lawyer to "
        "help the prosecution, appeal against an acquittal in some cases, and apply for compensation under the state's "
        "victim compensation scheme.",
        (r"victim", r"compensation", r"पीड़ित", r"पीडित", r"मुआवजा", r"नुकसान भरपाई"),
    ),
    Term(
        "prisoner_rights", "Rights of a person in jail",
        "A person in jail keeps their fundamental rights except those limited by custody. They can meet family and "
        "their lawyer under jail rules, get medical care, and must not be tortured or treated cruelly. Jails have a "
        "legal aid clinic, and the District Legal Services Authority (DLSA) can be asked for help.",
        (r"(rights?|treatment|facilities) (of |for |in )(a )?(prisoner|jail|prison)", r"meet (him|her|them) in (jail|prison)",
         r"(jail|prison) (visit|mulaqat|meeting)", r"मुलाकात", r"medical (care|treatment)", r"tortur"),
    ),
    Term(
        "pil_habeas", "Habeas corpus",
        "A petition to the High Court (Article 226) or the Supreme Court (Article 32) asking the court to have a detained "
        "person produced and freed if the detention is illegal.",
        (r"habeas", r"illegal(ly)? (detain|detention|custody)", r"missing (in|from) (police )?custody"),
    ),
    Term(
        "lok_adalat", "Lok Adalat",
        "A people's court run by the Legal Services Authorities where cases that can be settled (compoundable offences, "
        "many civil disputes) are resolved by agreement, free of cost. Its award is final.",
        (r"lok adalat", r"लोक अदालत"),
    ),
    Term(
        "witness", "Witness protection and hostile witness",
        "A witness who is threatened can ask the court or police for protection under the Witness Protection Scheme. "
        "A 'hostile' witness is one who goes back on what they told the police; the court decides how much to believe "
        "their evidence.",
        (r"witness", r"hostile", r"गवाह", r"साक्षीदार"),
    ),
)


def find_terms(question: str, limit: int = 2) -> list[Term]:
    q = re.sub(r"\s+", " ", question.lower())
    scored = []
    for order, t in enumerate(TERMS):
        hits = sum(1 for pat in t.patterns if re.search(pat, q))
        if hits:
            scored.append((-hits, order, t))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [t for _, _, t in scored[:limit]]


def terms_context(terms: list[Term]) -> str:
    if not terms:
        return ""
    return "Meanings of legal words:\n\n" + "\n\n".join(f"{t.title}:\n{t.meaning}" for t in terms)
