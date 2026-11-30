import re
import sys
import zlib
from types import ModuleType, SimpleNamespace

import pytest

# Importing the real retrieval module loads the embedding model and the index, so answer.py
# gets a stub here and each test sets the results it should see.
stub = ModuleType("retrieval")
stub.search = lambda query: []
stub.search_with_distance = lambda query: []
stub.all_docs = []


class FakeEmbeddings:
    """Word-overlap vectors, so the sentence scoring runs here without loading MiniLM."""

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        vector = [0.0] * 512
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vector[zlib.crc32(word.encode()) % 512] += 1.0
        return vector


stub.embeddings = FakeEmbeddings()
sys.modules["retrieval"] = stub

from clean import clean_context
import answer as answer_module
from answer import answer


def passage(id, title, text, status="VERIFIED", url="", section=""):
    return SimpleNamespace(page_content=title + "\n" + text, metadata={"id": id, "title": title, "status": status, "url": url, "section": section, "agency": ""})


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
    # The renewal passage had no sentence about the question, so it is not a source (#54).
    assert sources == [{"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": ""}]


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
           passage("K012b", "01.2 DTI business name registration", "Pay the DTI business name fee at any DTI office."),
           passage("K013", "01.3 Renewal", "Register again every five years.")])

    _, sources, _ = answer("How much is the DTI business name fee?")

    assert [source["title"] for source in sources] == ["01.2 DTI business name registration"]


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


def test_two_relevant_passages_give_units_from_both(found):
    found([passage("K012", "01.2 DTI registration", "Register your business name with DTI first."),
           passage("K013", "01.3 DTI fee", "The DTI registration fee is PHP 500.")])

    text, sources, kind = answer("How do I register with DTI and how much is the registration fee?")

    assert kind == "answer"
    assert "Register your business name with DTI first." in text
    assert "The DTI registration fee is PHP 500." in text


def test_a_duplicated_sentence_appears_once(found):
    found([passage("K012", "01.2 DTI registration", "The DTI registration fee is PHP 500."),
           passage("S00007", "BNRS FAQ", "The DTI registration fee is PHP 500.", status="VERIFIED, AUTO-EXTRACTED", url="https://bnrs.dti.gov.ph/faq")])

    text, _, _ = answer("How much is the DTI registration fee?")

    assert text.count("The DTI registration fee is PHP 500.") == 1


def test_a_bullet_list_stays_whole_with_its_lead_in(found):
    found([passage("K047", "04.7 Requirements", "Bring these for the permit:\n* Barangay clearance\n* Community tax certificate\n* Lease contract"),
           passage("K048", "04.8 Fees", "The permit fee depends on the business.")])

    text, _, _ = answer("What requirements do I bring for the permit?")

    assert "Bring these for the permit:\n* Barangay clearance\n* Community tax certificate\n* Lease contract" in text


def test_output_follows_passage_rank_then_position(found):
    found([passage("K012", "01.2 DTI registration", "Register your business name with DTI. Then pay the registration fee at DTI."),
           passage("K013", "01.3 Renewal", "Renew your DTI registration every five years.")])

    text, _, _ = answer("How do I register with DTI and pay the registration fee and renew?")

    first = text.index("Register your business name with DTI.")
    second = text.index("Then pay the registration fee at DTI.")
    third = text.index("Renew your DTI registration every five years.")
    assert first < second < third


def test_every_output_unit_is_word_for_word_from_a_passage(found):
    passages = [passage("K012", "01.2 DTI registration", "Register your business name with DTI. The fee is PHP 500."),
                passage("K013", "01.3 Renewal", "Renew your DTI registration every five years.")]
    found(passages)

    text, _, _ = answer("How do I register with DTI and what is the fee?")

    source_text = "\n".join(clean_context(doc.page_content) for doc in passages)
    for line in text.split("\n"):
        for unit in re.split(r"(?<=[.!?])\s+", line):
            assert unit in source_text


def test_sources_list_only_the_passages_used(found):
    found([passage("K012", "01.2 DTI registration", "The DTI registration fee is PHP 500."),
           passage("K013", "01.3 Renewal", "Renew every five years."),
           passage("K014", "01.4 Unrelated", "Zebras graze on savanna grass.")])

    _, sources, _ = answer("How much is the DTI registration fee?")

    titles = [source["title"] for source in sources]
    assert "01.2 DTI registration" in titles
    assert "01.4 Unrelated" not in titles


FEE_TABLE = passage("K005", "01.2 DTI Business Name Registration > How much it costs",
                    "How much DTI business name registration costs depends on the territorial scope chosen:\n"
                    "| Territorial scope | Registration fee | Plus documentary stamp tax |\n"
                    "|---|---|---|\n"
                    "| Barangay | PHP 200 | PHP 30 |\n"
                    "| City or municipality | PHP 500 | PHP 30 |\n"
                    "| Regional | PHP 1,000 | PHP 30 |\n"
                    "| National | PHP 2,000 | PHP 30 |")


def test_a_table_keeps_all_of_its_rows(found):
    found([FEE_TABLE, passage("K006", "01.3 Renewal", "A registration is valid for five years.")])

    text, _, _ = answer("How much is the DTI business name registration fee?")

    for amount in ["PHP 200", "PHP 500", "PHP 1,000", "PHP 2,000"]:
        assert amount in text, amount


def test_a_question_heading_keeps_the_answer_under_it(found):
    faq = passage("K058", "01.9 Common Questions", section="01.9", text=
                  "**Do I still pay the PHP 500 annual BIR registration fee?**\n"
                  "No. BIR stopped collecting it effective January 22, 2024 (RMC No. 14-2024).")
    story = passage("S00543", "DA story", "Mabilis rin ang pagproseso at pumasok kaagad sa aming IMC ang loan.", section="DA")
    found([faq, story])

    text, _, _ = answer("Do I still have to pay the PHP 500 annual BIR registration fee?")

    assert "No. BIR stopped collecting it" in text
    assert "IMC ang loan" not in text


def test_an_empty_top_passage_does_not_raise(found):
    found([passage("K999", "01.4 Cross-reference", ""), passage("K006", "01.3 Renewal", "Valid for five years.")])

    text, _, kind = answer("What happens after five years?")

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


# Question-type cues (#55). The fake embeddings above score by word overlap, so they cannot
# stand in for MiniLM's margins; the detection and the marker matching are checked directly,
# and one test proves answer() applies the bonus at all.


def test_a_question_asks_for_the_kinds_of_answer_its_words_name():
    assert answer_module.question_cues("How much is a DTI business name?") == ["fee"]
    assert answer_module.question_cues("Magkano ang business permit?") == ["fee"]
    assert answer_module.question_cues("What documents do I need?") == ["requirements"]
    assert answer_module.question_cues("Where do I apply?") == ["office"]
    assert answer_module.question_cues("Who can register a business name?") == ["eligibility"]
    assert answer_module.question_cues("Tell me about BMBE") == []
    assert sorted(answer_module.question_cues("What are the requirements and how much is the fee?")) == ["fee", "requirements"]


def test_a_unit_earns_the_bonus_when_it_looks_like_the_kind_asked_for():
    bonus = answer_module.CUE_BONUS
    assert answer_module.cue_bonus("The fee is PHP 500.", ["fee"]) == bonus
    assert answer_module.cue_bonus("Registration is free of charge for BMBE.", ["fee"]) == 0
    assert answer_module.cue_bonus("Bring these:\n* Barangay clearance", ["requirements"]) == bonus
    assert answer_module.cue_bonus("Apply at the Business Permits and Licensing Office.", ["office"]) == bonus
    assert answer_module.cue_bonus("Applicants must be at least 18 years old.", ["eligibility"]) == bonus
    # One bonus per kind asked for, counted once each.
    assert answer_module.cue_bonus("The fee is PHP 500 at the City Hall office.", ["fee", "office"]) == 2 * bonus
    assert answer_module.cue_bonus("The fee is PHP 500.", []) == 0


def test_answer_applies_the_cue_bonus_when_choosing_units(found, monkeypatch):
    # Only five units are kept, so the cue decides which survive the cut. The sentence with
    # the amount is the least similar one here, so without the bonus it is dropped.
    found([passage("K005", "01.2 DTI business name registration",
                   "Business name registration in Baguio is for a sole proprietorship.\n"
                   "Business name registration in Baguio is done at the provincial office.\n"
                   "Business name registration in Baguio is valid for five years.\n"
                   "Business name registration in Baguio can be renewed online.\n"
                   "Business name registration in Baguio is required before a permit.\n"
                   "A city scope costs PHP 500.")])

    monkeypatch.setattr(answer_module, "CUE_BONUS", 0.0)
    without_cues, _, _ = answer("How much is business name registration in Baguio?")
    monkeypatch.setattr(answer_module, "CUE_BONUS", 5.0)
    with_cues, _, _ = answer("How much is business name registration in Baguio?")

    assert "A city scope costs PHP 500." not in without_cues
    assert "A city scope costs PHP 500." in with_cues


def test_a_question_with_no_cue_is_unchanged(found, monkeypatch):
    passages = [passage("K005", "01.2 DTI business name registration",
                        "Business name registration in Baguio is done at the provincial office.\n"
                        "Business name registration in Baguio costs PHP 500 for a city scope.")]

    found(passages)
    with_cues, _, _ = answer("Tell me about business name registration in Baguio")
    monkeypatch.setattr(answer_module, "CUE_BONUS", 0.0)
    found(passages)
    without_cues, _, _ = answer("Tell me about business name registration in Baguio")

    assert with_cues == without_cues
