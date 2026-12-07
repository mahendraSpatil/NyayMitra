"""app/llm/answer_checks.py: wrong answers the local model really gave
(evals/chat_eval.py, prompt p2) are fixed; correct ones pass unchanged."""

from app.llm.answer_checks import NO_BAIL_RECORD, check_answer, collapse_repeats, sentences
from app.llm.statute_kb import OFFENCES, offences_for, question_topics


def test_wrong_bail_class_is_replaced():
    out = check_answer("The offence is bailable. The court will decide if bail is granted.",
                       "Is his offence bailable?", offences_for("Is his offence bailable?", ("379",)), "")
    assert "non-bailable" in out
    assert "The offence is bailable" not in out


def test_right_bail_class_is_untouched():
    for answer, number in [
        ("Theft under Section 379 IPC is not a bailable offence. The court decides.", "379"),
        ("Section 323 IPC is a bailable offence. For a non-bailable offence the court decides.", "323"),
    ]:
        assert check_answer(answer, "Is it bailable?", [OFFENCES[number]], "") == answer


def test_missing_bns_section_is_given():
    q = "Section 379 IPC is which section of the BNS?"
    out = check_answer("Section 379 IPC is not a section of the BNS.", q, offences_for(q), "")
    assert "303(2)" in out and "not a section" not in out


def test_made_up_bail_order_is_removed():
    answer = ("The court has granted bail to Vijay Shinde. The bail conditions are that he must pay Rs. 10,000. "
              "He was arrested on 2 March 2026.")
    out = check_answer(answer, "Has bail been granted?", [], "FIR No. 99/2026. Arrested on 2 March 2026.")
    assert out.startswith(NO_BAIL_RECORD)
    assert "granted bail to" not in out and "10,000" not in out
    assert "2 March 2026" in out


def test_real_bail_order_is_kept():
    answer = "The court has granted bail to Vijay Shinde on a bond of Rs. 10,000."
    assert check_answer(answer, "Has bail been granted?", [], "ORDER: The accused is granted bail.") == answer


def test_loop_is_collapsed_and_cut_tail_dropped():
    text, worst = collapse_repeats("He is in custody. " * 5 + "He is in")
    assert text == "He is in custody."
    assert worst == 5
    assert collapse_repeats("One. Two.") == ("One. Two.", 1)


def test_abbreviations_do_not_split_sentences():
    assert sentences("He paid Rs. 10,000. Mr. Kale met the lawyer.") == ["He paid Rs. 10,000.", "Mr. Kale met the lawyer."]


def test_hindi_question_topics_in_english():
    assert question_topics("हमें वकील नहीं मिल रहा, पैसे भी नहीं हैं। क्या करें?") == ["free lawyer"]
    assert question_topics("त्याला जामीन मिळेल का?", ("379",)) == [
        "Section 379 IPC (theft)", "bail in non-bailable offences"]


def test_made_up_court_finding_is_dropped_but_the_rule_kept():
    answer = ("The Court has found that you are eligible for free legal aid under Article 39A. "
              "Contact the DLSA at the district court.")
    out = check_answer(answer, "We have no money for a lawyer", [], "")
    assert out.startswith("You are eligible for free legal aid")
    assert "found" not in out
    real = "ORDER: The court has found that the accused was not produced within 24 hours."
    assert check_answer("The court has found that he was not produced in time.", "q", [], real).startswith("The court has found")


def test_law_question_answered_without_its_time_limits_gets_the_summary():
    from app.llm.statute_kb import find_provisions
    q = "What is default bail?"
    out = check_answer("The court has not decided if the accused is entitled to default bail.", q, [], "",
                       find_provisions(q))
    assert "90 days" in out and "60 days" in out
    good = "Default bail is the right to bail if the charge sheet is not filed within 60 or 90 days."
    assert check_answer(good, q, [], "", find_provisions(q)) == good
    # a question about this case's dates is not a question about what the law says
    q2 = "Till when is he in judicial custody?"
    assert check_answer("Till 30 November 2026.", q2, [], "", find_provisions(q2)) == "Till 30 November 2026."
