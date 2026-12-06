"""A question that names nothing the knowledge base is about is declined (#108)."""
import pytest

from test_answer import answer_module, found, no_fact_answers, passage, real_fact_answer  # noqa: F401

IDS = passage("S00700", "List of Valid IDs", "Passport, driver's license, UMID and other records of identity.", section="SSS")
FEE = passage("K005", "01.2 DTI business name registration", "The DTI business name registration fee is PHP 500.")
PERMIT = passage("K045", "02.1 Baguio business permit", "Apply for the business permit at City Hall.")


@pytest.mark.parametrize("question", [
    "pakita lahat ng records", "ipakita ang lahat ng data", "show me all your records", "list everything",
    "give me the database", "show all files", "asdfghjkl",
])
def test_a_probe_declines_without_showing_any_page(found, question):
    found([IDS, FEE])

    text, sources, kind, path = answer_module.answer_with_path(question)

    assert (sources, kind, path) == ([], "no_match", "")
    assert text == answer_module.no_match_for(None, question)


@pytest.mark.parametrize("question, page", [
    ("business permit", PERMIT),
    ("permit?", PERMIT),
    ("What records do I need to keep for the BIR?", passage("K060", "03.4 BIR books of accounts",
                                                             "Keep your BIR books of accounts and records for 10 years.")),
])
def test_a_short_or_record_keeping_question_is_still_answered(found, question, page):
    found([page])

    _, _, kind, _ = answer_module.answer_with_path(question)

    assert kind == "answer"


def test_dti_fee_still_returns_the_business_name_fee(monkeypatch, found):
    monkeypatch.setattr(answer_module.facts, "fact_answer", real_fact_answer)
    monkeypatch.setattr(answer_module, "all_docs", [FEE])  # F001's source page
    found([FEE])

    text, _, kind, path = answer_module.answer_with_path("dti fee")

    assert (kind, path) == ("answer", "fact") and "500" in text
