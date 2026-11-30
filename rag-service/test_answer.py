import sys
from types import ModuleType, SimpleNamespace

import pytest

# Importing the real retrieval module loads the embedding model and the index, so answer.py
# gets a stub here and each test sets the results it should see.
stub = ModuleType("retrieval")
stub.search = lambda query: []
sys.modules["retrieval"] = stub

import answer as answer_module
from answer import answer


def passage(id, title, text, status="VERIFIED", url=""):
    return SimpleNamespace(page_content=title + "\n" + text, metadata={"id": id, "title": title, "status": status, "url": url})


@pytest.fixture
def found(monkeypatch):
    return lambda results: monkeypatch.setattr(answer_module, "search", lambda question: results)


def test_nothing_found_gives_no_match_without_sources(found):
    found([])

    text, sources, kind = answer("hello")

    assert kind == "no_match"
    assert text == answer_module.NO_RESULTS_REPLY
    assert sources == []


def test_the_first_passage_is_the_answer(found):
    found([passage("K012", "01.2 DTI business name registration", "The fee is PHP 500 for a city scope."),
           passage("K013", "01.3 Renewal", "Register again every five years.")])

    text, sources, kind = answer("How much is the DTI business name fee?")

    assert kind == "answer"
    assert text == "DTI business name registration\nThe fee is PHP 500 for a city scope."
    assert sources == [{"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": ""},
                       {"title": "01.3 Renewal", "status": "VERIFIED", "url": ""}]


def test_an_extracted_passage_can_be_the_answer_and_its_source_carries_the_url(found):
    found([passage("S00042", "BNRS FAQ", "Business name registration is valid for five years.",
                   status="VERIFIED, AUTO-EXTRACTED", url="https://bnrs.dti.gov.ph/faq")])

    text, sources, kind = answer("How long is a business name valid?")

    assert kind == "answer"
    assert text == "BNRS FAQ\nBusiness name registration is valid for five years."
    assert sources == [{"title": "BNRS FAQ", "status": "VERIFIED, AUTO-EXTRACTED", "url": "https://bnrs.dti.gov.ph/faq"}]


def test_the_answer_has_no_status_tags_or_section_number(found):
    found([passage("K012", "01.2 DTI business name registration",
                   "The fee is PHP 500 for a city scope.\n(Status: VERIFIED, checked November 24, 2026)")])

    text, _, _ = answer("How much is the DTI business name fee?")

    assert text == "DTI business name registration\nThe fee is PHP 500 for a city scope."


def test_a_title_with_several_passages_is_listed_once(found):
    found([passage("K012", "01.2 DTI business name registration", "The fee is PHP 500 for a city scope."),
           passage("K012b", "01.2 DTI business name registration", "Pay at any DTI office."),
           passage("K013", "01.3 Renewal", "Register again every five years.")])

    _, sources, _ = answer("How much is the DTI business name fee?")

    assert [source["title"] for source in sources] == ["01.2 DTI business name registration", "01.3 Renewal"]
