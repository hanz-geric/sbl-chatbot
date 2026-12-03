"""Answer accuracy fixes found by testing 150 questions on 2026-12-03."""
import pytest

import facts
from assistant_voice import speak
from test_answer import answer_module, found, no_fact_answers, passage, real_fact_answer  # noqa: F401

INSURANCE = passage("S00600", "Mitigating Credit Risk: The Crucial Role of Insurance in the Agri-Lending",
                    "Weather events and typhoons affect farmers in Baguio and their loans.", section="ACPC")
AGRI_LOAN = passage("S00601", "WHAT IS AGRI-NEGOSYO LOAN PROGRAM?",
                    "2% interest rate for a business loan to farmers and fisherfolk.", section="ACPC")
START = passage("K120", "08.2 Common questions across topics > I want to start a small business",
                "In general: choose your business structure, register the name with DTI, get the barangay "
                "clearance, then apply for the Mayor's Permit.", section="08.2")


# 1. Weather is never a business question, however close a page about typhoons looks.
@pytest.mark.parametrize("question", ["What is the weather in Baguio tomorrow?", "Uulan ba bukas sa Baguio? weather"])
def test_a_weather_question_is_off_topic_even_when_a_passage_is_close(found, question):
    found([INSURANCE])

    _, _, kind, _ = answer_module.answer_with_path(question)

    assert kind == "off_topic"


def test_weather_proof_packaging_is_still_a_business_question(found):
    found([passage("K200", "Packaging", "Use weather-proof packaging for products sold in Baguio.")])

    _, _, kind, _ = answer_module.answer_with_path("Where can I buy weather-proof packaging for my products?")

    assert kind == "answer"


# 2. Tagalog words reach English pages: the search and the subject guard also get English words.
def test_a_tagalog_question_about_starting_a_business_is_answered(found):
    found([START])

    _, _, kind, path = answer_module.answer_with_path("ano ang kailangan para magtayo ng negosyo")

    assert (kind, path) == ("answer", "passages")


def test_the_search_receives_english_words_for_a_tagalog_question(monkeypatch):
    asked = []
    monkeypatch.setattr(answer_module, "search_with_distance", lambda query: asked.append(query) or [])

    answer_module.answer_with_path("Paano magbayad ng buwis sa Baguio?")

    assert "pay" in asked[0] and "tax" in asked[0] and asked[0].startswith("Paano magbayad ng buwis sa Baguio?")


def test_an_english_question_is_searched_exactly_as_typed(monkeypatch):
    asked = []
    monkeypatch.setattr(answer_module, "search_with_distance", lambda query: asked.append(query) or [])

    answer_module.answer_with_path("How do I pay business tax in Baguio?")

    assert asked == ["How do I pay business tax in Baguio?"]


def test_paano_asks_for_the_steps_in_the_facts():
    assert facts.attributes_asked(facts.normalize("Paano mag-register ng business name sa DTI?")) == ["how_to_apply"]


# 3. A question naming a body the answer never mentions is not answered from another body's page.
@pytest.mark.parametrize("question, page", [
    ("What is the interest rate of a BDO business loan?", AGRI_LOAN),
    ("How much is the BFP fire safety inspection fee?", passage("K010", "Agency responsibilities (initial)",
                                                                  "| Concern | Agency |\n| Business name | DTI |")),
])
def test_a_named_body_the_page_never_mentions_is_declined(found, question, page):
    found([page])

    _, _, kind, _ = answer_module.answer_with_path(question)

    assert kind == "no_match"


def test_a_named_body_the_page_mentions_is_answered(found):
    found([passage("K160", "Hiring employees > SSS employer registration", "Register with SSS as an employer.")])

    _, _, kind, _ = answer_module.answer_with_path("How do I register with SSS as an employer?")

    assert kind == "answer"


# 4. "When" and "deadline" are not the office, the fee and the requirements.
@pytest.mark.parametrize("question", ["When is the deadline for renewing a business permit in Baguio?",
                                      "Kailan ang deadline ng pag-renew ng business permit sa Baguio?"])
def test_a_when_question_with_no_fact_for_it_goes_to_the_passages(question):
    # Against the real facts.json: Mayor's Permit has office and requirements facts, which a
    # "when" question used to receive.
    # real_fact_answer: test_answer switches facts.fact_answer off for its passage tests.
    assert real_fact_answer(question, facts.load_facts(), lambda source_id: {"title": "x", "status": "", "url": ""}) is None


def test_the_minimum_wage_comes_from_the_wage_fact():
    result = real_fact_answer("What is the minimum wage in Baguio?", facts.load_facts(),
                               lambda source_id: {"title": "x", "status": "", "url": ""})

    assert result is not None and "505" in result[0]


def test_a_named_body_only_on_the_not_covered_page_gets_the_not_covered_reply(found):
    not_covered = passage("K197", "08.3 Topics not covered: refer to the office",
                          "Interest rates of private banks such as BDO are not covered. Ask the bank.", section="08.3")
    found([AGRI_LOAN, not_covered])

    _, _, kind, _ = answer_module.answer_with_path("What is the interest rate of a BDO business loan?")

    assert kind == "no_match"


# 5. The opening line says only what the question clearly asks, and names a readable subject.
SOURCES = [{"title": "17.2 Contact directory > Baguio City Hall offices for businesses", "status": "", "url": ""}]


@pytest.mark.parametrize("question, opening", [
    ("Kailangan ko pa bang magbayad ng 500 pesos sa BIR?", "Narito ang nakita ko"),
    ("Gaano katagal valid ang DTI business name?", "Narito kung gaano katagal ito valid"),
    ("What do I need for a permit?", "Here's what you need"),
])
def test_the_opening_line_is_only_specific_when_the_question_is(question, opening):
    assert speak(question, "Title\nBody.", SOURCES, "answer", "passages").startswith("**" + opening)


@pytest.mark.parametrize("title", ["Php 505.00", "2024", "UPDATED as of 23Jun2026_ANYO (Trifold Brochure (EU))",
                                   "08.2 Common questions across topics"])
def test_an_unreadable_page_title_is_left_out_of_the_opening_line(title):
    text = speak("Tell me about it", title + "\nBody.", [{"title": title, "status": "", "url": ""}],
                 "answer", "passages")

    assert text.startswith("**Here's what I found:**\n")


def test_a_page_naming_the_body_in_full_still_answers(found):
    found([passage("S00001", "BNRS FAQ > Do I have to register my Business Name?",
                   "Any Filipino at least 18 years old can register a business name with the Department of Trade "
                   "and Industry.", section="DTI")])

    _, _, kind, _ = answer_module.answer_with_path("What age do I need to be to register a business name with DTI?")

    assert kind == "answer"
