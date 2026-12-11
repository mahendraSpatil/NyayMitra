"""Past cases (Supreme Court judgments), Articles of the Constitution and
legal words: which checked entries a question picks, and the checks that
keep the model from citing anything else."""

import re

import pytest

from app.llm.answer_checks import check_answer, drop_unknown_articles, drop_unknown_judgments, ensure_precedent
from app.llm.legal_terms import TERMS, find_terms
from app.llm.precedent_kb import ARTICLES, JUDGMENTS, find_articles, find_judgments, mentioned_sources, precedent_context


def keys(found):
    return [j.key for j in found]


@pytest.mark.parametrize("question, expected", [
    ("What has the Supreme Court said about undertrials kept in jail for years?", "hussainara"),
    ("He has been in jail for half the maximum sentence. Is there a judgment?", "bhim_singh"),
    ("Police arrested him without any reason for a small offence", "joginder_kumar"),
    ("Police did not file the charge sheet in 60 days. Any judgment on default bail?", "rakesh_kumar_paul"),
    ("We applied for default bail but the police filed the charge sheet after that", "ravindran"),
    ("He was beaten in police custody and nobody told us", "dk_basu"),
    ("We are poor and cannot pay the bail amount or find a surety", "moti_ram"),
    ("Is there any case law on free legal aid?", "khatri"),
    ("Can he be forced to confess during interrogation?", "nandini_satpathy"),
    ("He got bail but is still in jail", "prisons_1382"),
    ("Tell me about the Arnesh Kumar judgment", "arnesh_kumar"),
    ("What did Satender Kumar Antil say about bail?", "satender_antil"),
    ("सुप्रीम कोर्ट ने जमानत के बारे में क्या कहा है?", "satender_antil"),
])
def test_question_finds_the_right_judgment(question, expected):
    assert expected in keys(find_judgments(question, limit=3))


def test_asking_for_past_cases_with_no_topic_uses_the_case_charges():
    # Theft (up to 3 years): the arrest rules for offences up to 7 years apply.
    assert keys(find_judgments("Are there past cases like this?", ("379",))) == ["arnesh_kumar", "satender_antil"]
    # Murder (death or life): the general undertrial judgments instead.
    assert keys(find_judgments("Any similar cases?", ("302",))) == ["hussainara", "satender_antil"]
    assert keys(find_judgments("Any precedents?")) == ["hussainara", "satender_antil"]


def test_one_judgment_unless_past_cases_are_asked_for():
    assert len(find_judgments("Can police arrest him without any reason?")) == 1
    assert find_judgments("Can police arrest him?") == []  # one weak match is not enough
    assert len(find_judgments("What judgments are there on arrest?")) == 2
    assert find_judgments("When is the next hearing?") == []


@pytest.mark.parametrize("question, expected", [
    ("What does the Constitution say about arrest?", "22"),
    ("What is Article 21?", "21"),
    ("Explain article 39A", "39A"),
    ("What are his fundamental rights?", "21"),
    ("संविधान में गिरफ्तारी के बारे में क्या लिखा है?", "22"),
])
def test_constitution_questions_find_articles(question, expected):
    assert expected in [a.number for a in find_articles(question)]


def test_articles_only_when_the_constitution_is_asked_about():
    assert find_articles("Can police arrest him?") == []


@pytest.mark.parametrize("question, expected", [
    ("What is an FIR?", "fir"), ("What is a zero FIR?", "fir"), ("What does remand mean?", "remand"),
    ("What is anticipatory bail?", "anticipatory_bail"), ("Can the case be settled with the victim?", "compounding"),
    ("What happens next in the trial?", "trial_stages"), ("What is plea bargaining?", "plea_bargaining"),
    ("What does acquittal mean?", "acquittal_conviction"), ("Can we appeal against the judgment?", "appeal"),
    ("What is habeas corpus?", "pil_habeas"), ("Can the High Court quash the FIR?", "quashing"),
    ("What is a surety?", "bail_bond"), ("What is interim bail?", "interim_bail"), ("Can he get parole?", "parole_furlough"),
    ("What is a non-bailable warrant?", "summons_warrant"), ("What is a cognizable offence?", "cognizable"),
    ("रिमांड क्या होता है?", "remand"), ("अग्रिम जमानत क्या है?", "anticipatory_bail"),
])
def test_legal_words_are_found(question, expected):
    assert expected in [t.key for t in find_terms(question)]


def test_every_entry_is_complete():
    for j in JUDGMENTS:
        assert j.name and j.citation and j.holding and j.names and j.patterns and 1950 < j.year < 2027
        assert all(n == n.lower() for n in j.names) and j.names[0] in j.name.lower(), j.key
        assert re.fullmatch(r"\(\d{4}\) \d+ SCC \d+", j.citation), j.key
        for pat in j.patterns:
            re.compile(pat)
    for a in ARTICLES:
        assert a.summary and a.patterns
    for t in TERMS:
        assert t.meaning and t.patterns


def test_context_names_judgments_with_year_and_citation():
    text = precedent_context(find_judgments("Tell me about the Arnesh Kumar judgment"), find_articles("article 22"))
    assert "Arnesh Kumar v. State of Bihar (2014), Supreme Court of India, (2014) 8 SCC 273" in text
    assert "Article 22 of the Constitution" in text
    assert "Never name any other judgment" in text


def test_invented_judgment_is_dropped_and_known_one_kept():
    given = find_judgments("Tell me about the Arnesh Kumar judgment")
    answer = ("In Arnesh Kumar v. State of Bihar (2014), the Supreme Court said arrest should be the exception. "
              "In Ramesh Patil v. State of Maharashtra (2019), the court released the accused.")
    out = drop_unknown_judgments(answer, given)
    assert "Arnesh Kumar" in out and "Ramesh Patil" not in out


def test_only_invented_judgments_leaves_a_safe_reply():
    out = drop_unknown_judgments("See Sharma vs Union of India (2001).", [])
    assert "Sharma" not in out and "lawyer" in out


def test_article_not_in_the_given_law_is_dropped():
    out = drop_unknown_articles("Article 21 protects liberty. Article 19 gives free speech.", "Article 21 of the Constitution")
    assert out == "Article 21 protects liberty."


def test_answer_that_ignores_the_judgments_gets_one_added():
    given = find_judgments("What has the Supreme Court said about bail?")
    out = ensure_precedent("Bail depends on the court.", "What has the Supreme Court said about bail?", given, [])
    assert given[0].label in out and given[0].holding in out


def test_answer_that_names_a_judgment_is_left_alone():
    given = find_judgments("Tell me about the Arnesh Kumar judgment")
    answer = "In the Arnesh Kumar case the court said arrest should be the exception."
    assert ensure_precedent(answer, "Tell me about the Arnesh Kumar judgment", given, []) == answer


def test_sources_are_what_the_answer_names():
    js = find_judgments("Any judgment on default bail and the charge sheet?")
    arts = find_articles("What does Article 21 say?")
    text = f"In {js[0].label}, the court held this. Article 21 protects liberty."
    assert mentioned_sources(text, js, arts) == [js[0], arts[0]]


def test_full_check_keeps_a_good_precedent_answer_unchanged():
    question = "What has the Supreme Court said about arrest for small offences?"
    js, arts = find_judgments(question), find_articles(question)
    law = precedent_context(js, arts)
    answer = f"In {js[0].label}, the Supreme Court held that arrest should be the exception for offences up to 7 years."
    assert check_answer(answer, question, [], "", [], js, arts, law) == answer


@pytest.mark.parametrize("question, sections, key", [
    ("How long will the case take?", (), "case_duration"),
    ("When will the trial end?", (), "case_duration"),
    ("केस कितने साल चलेगा?", (), "case_duration"),
    ("What punishment can he get?", ("379",), "sentencing"),
    ("कितने साल की सजा हो सकती है?", (), "sentencing"),
])
def test_duration_and_punishment_questions_get_the_figures(question, sections, key):
    from app.llm.statute_kb import law_for
    offences, provisions = law_for(question, sections)
    assert key in [p.key for p in provisions]
    if sections:
        assert [o.ipc for o in offences] == list(sections)  # the charge's own punishment range


def test_duration_answer_without_figures_gets_them():
    from app.llm.answer_checks import ensure_law_numbers
    from app.llm.statute_kb import law_for
    _, provisions = law_for("How long will the case take?")
    out = ensure_law_numbers("It depends on the court.", "How long will the case take?", provisions)
    assert "NCRB" in out and "70%" in out


def test_with_no_case_an_invented_case_is_dropped():
    from app.llm.answer_checks import drop_invented_case_facts
    answer = ("The accused was involved in a robbery and has been convicted. "
              "The court may release a first-time offender on probation.")
    assert drop_invented_case_facts(answer, has_case=False) == "The court may release a first-time offender on probation."
    assert drop_invented_case_facts(answer, has_case=True) == answer


def test_jail_figures_are_not_read_as_case_length():
    from app.llm.answer_checks import drop_invented_case_facts
    out = drop_invented_case_facts("Most cases are resolved within a year. It depends on the court.", has_case=True)
    assert out == "It depends on the court."


def test_spent_in_jail_does_not_pull_in_an_unrelated_judgment():
    assert find_judgments("If he is convicted, will the time already spent in jail count?") == []
