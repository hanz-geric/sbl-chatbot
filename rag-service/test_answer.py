import sys
from types import ModuleType, SimpleNamespace

import pytest

# Importing the real retrieval module loads the embedding model and the index, so answer.py
# gets a stub here and each test sets the results it should see.
stub = ModuleType("retrieval")
stub.search = lambda query: []
stub.search_with_distance = lambda query: []
stub.all_docs = []
sys.modules["retrieval"] = stub

import answer as answer_module
from answer import answer


def passage(id, title, text, status="VERIFIED", url=""):
    return SimpleNamespace(page_content=title + "\n" + text, metadata={"id": id, "title": title, "status": status, "url": url, "section": "", "agency": ""})


real_fact_answer = answer_module.facts.fact_answer


@pytest.fixture(autouse=True)
def no_fact_answers(monkeypatch):
    # These tests are about passages; the real facts.json would answer many of their questions.
    monkeypatch.setattr(answer_module.facts, "fact_answer", lambda *args, **kwargs: None)


@pytest.fixture
def facts_on(monkeypatch):
    monkeypatch.setattr(answer_module.facts, "fact_answer", real_fact_answer)


@pytest.fixture
def found(monkeypatch):
    def set_results(results):
        monkeypatch.setattr(answer_module, "search", lambda question: results)
        monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 0.5) for doc in results])
    return set_results


def test_nothing_found_gives_no_match_without_sources(found):
    found([])

    text, sources, kind = answer("hello")

    assert kind == "no_match"
    assert "DTI, DOLE or DSWD Cordillera (CAR)" in text
    assert sources == []


def test_baguio_business_tax_penalty_uses_the_matching_fact_and_source(monkeypatch):
    source = passage(
        "K044",
        "02.1A Official eBPLS portal (checked November 17, 2026) [VERIFIED]",
        "Late business tax payments incur a surcharge.",
    )
    source.metadata["status"] = ""
    monkeypatch.setattr(answer_module, "all_docs", [source])

    text, sources, kind = answer(
        "What is the penalty for paying business tax late in Baguio?"
    )

    assert kind == "answer"
    assert text == "Late business tax payment can incur a surcharge of up to 25% plus 2% interest per month."
    assert sources == [
        {
            "title": "02.1A Official eBPLS portal (checked November 17, 2026) [VERIFIED]",
            "status": "",
            "url": "",
        }
    ]


def test_baguio_penalty_fact_requires_the_local_scope(monkeypatch):
    source = passage(
        "K044",
        "02.1A Official eBPLS portal",
        "Late business tax payments incur a surcharge.",
    )
    monkeypatch.setattr(answer_module, "all_docs", [source])

    text, sources, kind = answer(
        "What is the penalty for paying business tax late?"
    )

    assert kind == "no_match"
    assert sources == []


def test_business_tax_fact_does_not_match_late_permit_renewal(monkeypatch):
    source = passage(
        "K044",
        "02.1A Official eBPLS portal",
        "Late business tax payments incur a surcharge.",
    )
    monkeypatch.setattr(answer_module, "all_docs", [source])

    text, sources, kind = answer(
        "What is the penalty for late business permit renewal in Baguio?"
    )

    assert kind == "no_match"
    assert sources == []


def test_bmbe_question_still_declines_at_the_answer_cutoff(monkeypatch):
    doc = passage(
        "K090",
        "04.2 Barangay Micro Business Enterprise (BMBE)",
        "A BMBE is a barangay micro business enterprise.",
    )
    doc.metadata["section"] = "04.2"
    monkeypatch.setattr(
        answer_module,
        "search_with_distance",
        lambda question: [(doc, 1.3729)],
    )

    text, sources, kind = answer("What is a BMBE and what are its benefits?")

    assert kind == "no_match"
    assert "SB Corporation" in text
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


def test_passage_inside_answer_distance_gives_answer(monkeypatch):
    doc = passage("K012", "01.2 DTI business name registration", "The fee is PHP 500.")
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 1.20)])

    text, sources, kind = answer("How much is DTI registration?")

    assert kind == "answer"
    assert "PHP 500" in text
    assert sources


def test_passage_outside_answer_distance_names_agency(monkeypatch):
    doc = passage("S00042", "Food program", "Nearby program information.")
    doc.metadata["agency"] = "FDA"
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 1.50)])

    text, sources, kind = answer("How much is a special FDA fee?")

    assert kind == "no_match"
    assert "FDA" in text
    assert sources == []


def test_no_passage_names_default_offices(monkeypatch):
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [])

    text, sources, kind = answer("How much is a liquor license in La Trinidad?")

    assert kind == "no_match"
    assert "DTI, DOLE or DSWD Cordillera (CAR)" in text
    assert sources == []


def test_weather_question_is_off_topic(monkeypatch):
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [])

    text, sources, kind = answer("What's the weather in Baguio?")

    assert kind == "off_topic"
    assert text == answer_module.OFF_TOPIC_REPLY
    assert sources == []


def test_weather_proof_packaging_question_is_not_off_topic(monkeypatch):
    doc = passage("K012", "Packaging", "Use weather-proof packaging for products.")
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 1.10)])

    text, _, kind = answer("How do I start a weather-proof packaging business?")

    assert kind == "answer"


def test_not_covered_passage_names_office(monkeypatch):
    doc = passage("K132", "08.3 Topics not covered", "The item is not covered.")
    doc.metadata["section"] = "08.3"
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 0.50)])

    text, sources, kind = answer("How much is this covered fee?")

    assert kind == "no_match"
    assert "DTI, DOLE or DSWD Cordillera (CAR)" in text
    assert sources == []


@pytest.mark.parametrize("question", [
    "so how long does it take",
    "when will i receive notice",
    "so when",
    "tell me",
])
def test_vague_follow_up_does_not_retrieve_an_unrelated_passage(question, monkeypatch):
    monkeypatch.setattr(
        answer_module,
        "search_with_distance",
        lambda current: [("wrong passage", 0.30)],
    )

    text, sources, kind = answer(question)

    assert kind == "no_match"
    assert "DTI, DOLE or DSWD Cordillera (CAR)" in text
    assert sources == []


def test_tourist_spots_question_is_off_topic_even_with_a_close_passage(monkeypatch):
    # On the real index this question matches the eBPLS "Where to apply" passage at 0.63,
    # so the distance alone cannot decide it (#53, with the index from #50 and #51).
    doc = passage("K045", "Where to apply", "Apply online through eBPLS at ebpls.baguio.gov.ph.")
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 0.63)])

    for question in ["tourist spots in Baguio", "places to visit in Baguio"]:
        text, sources, kind = answer(question)

        assert kind == "off_topic", question
        assert text == answer_module.OFF_TOPIC_REPLY
        assert sources == []


def test_a_permit_question_that_mentions_tourist_spots_is_still_answered(monkeypatch):
    doc = passage("K047", "Documentary requirements", "A new business permit needs a barangay clearance.")
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 0.70)])

    _, _, kind = answer("What permits do tourist spots need?")

    assert kind == "answer"


def test_a_question_about_cooking_food_to_sell_is_still_answered(monkeypatch):
    doc = passage("K300", "Food businesses", "A food business needs an FDA licence to operate.")
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(doc, 0.80)])

    _, _, kind = answer("Do I need a permit to cook and sell food at home?")

    assert kind == "answer"


def fact_record(**changes):
    record = {"id": "F001", "entity": "DTI business name registration", "aliases": ["DTI business name"], "attribute": "fee",
              "value": "PHP 500 for a city scope", "scope": "nationwide", "source_id": "K012", "checked": "2026-11-29"}
    record.update(changes)
    return record


def test_a_fee_question_gets_the_fact_answer_with_its_source_and_date(monkeypatch, facts_on):
    source = passage("K012", "01.2 DTI business name registration", "The fee is PHP 500 for a city scope.")
    monkeypatch.setattr(answer_module, "all_docs", [source])
    monkeypatch.setattr(answer_module, "FACT_RECORDS", [fact_record()])
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(passage("K013", "01.3 Renewal", "Register again every five years."), 0.6)])

    text, sources, kind = answer("How much is DTI business name registration?")

    assert kind == "answer"
    assert text == "Fee for DTI business name registration: PHP 500 for a city scope."
    assert sources == [{"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": "", "checked": "2026-11-29"}]


def test_a_question_the_facts_do_not_cover_gets_the_passage_answer(monkeypatch, facts_on):
    monkeypatch.setattr(answer_module, "all_docs", [passage("K012", "01.2 DTI", "x")])
    monkeypatch.setattr(answer_module, "FACT_RECORDS", [fact_record()])
    monkeypatch.setattr(answer_module, "search_with_distance",
                        lambda question: [(passage("K013", "01.3 Renewal", "Register again every five years."), 0.6)])

    text, sources, kind = answer("How often do I renew a liquor licence?")

    assert kind == "answer"
    assert text == "Renewal\nRegister again every five years."
    assert [source["title"] for source in sources] == ["01.3 Renewal"]


def test_an_off_topic_question_never_gets_a_fact_answer(monkeypatch, facts_on):
    monkeypatch.setattr(answer_module, "all_docs", [passage("K012", "01.2 NBA", "x")])
    monkeypatch.setattr(answer_module, "FACT_RECORDS", [fact_record(entity="NBA", aliases=["NBA"], attribute="office", value="New York")])
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(passage("K013", "01.3 Renewal", "x"), 0.9)])

    text, sources, kind = answer("Where is the NBA office?")

    assert kind == "off_topic"
    assert text == answer_module.OFF_TOPIC_REPLY
    assert sources == []


def test_a_fact_whose_source_is_not_in_the_index_falls_back_to_the_passage(monkeypatch, facts_on):
    # A fresh clone has no chroma_db, so all_docs is empty until build_index.py runs. The facts
    # path must not raise there: /ask has no error handling and the user would get a 500.
    monkeypatch.setattr(answer_module, "all_docs", [])
    monkeypatch.setattr(answer_module, "FACT_RECORDS", [fact_record()])
    monkeypatch.setattr(answer_module, "search_with_distance",
                        lambda question: [(passage("K013", "01.3 Renewal", "Register again every five years."), 0.6)])

    text, sources, kind = answer("How much is DTI business name registration?")

    assert kind == "answer"
    assert text == "Renewal\nRegister again every five years."


def test_the_real_facts_do_not_take_over_a_yes_no_question(monkeypatch, facts_on):
    # The other tests in this file stub the facts path out, so nothing here exercised answer()
    # against the real data/facts.json. This question is answered by a passage, and the facts
    # must not preempt it with a list of requirements (#60 review).
    import facts as facts_module

    online = passage("K058", "02.8 Common questions - business permits",
                     "**I only sell online from home. Do I still need a business permit in Baguio?**\nYes.")
    monkeypatch.setattr(answer_module, "all_docs", [online])
    monkeypatch.setattr(answer_module, "FACT_RECORDS", facts_module.load_facts())
    monkeypatch.setattr(answer_module, "search_with_distance", lambda question: [(online, 0.6)])

    text, _, kind = answer("Do I need a business permit for an online store?")

    assert kind == "answer"
    assert "I only sell online from home" in text
