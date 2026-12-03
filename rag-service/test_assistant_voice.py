"""The assistant's own voice around an answer: a fixed opening line.

Only that line is ours. Everything under it is the answer as the knowledge base gives it,
so nothing is reworded and nothing can be made up.
"""
import pytest

import test_answer  # noqa: F401  (installs the stand-in retrieval module before app is imported)
import app
from assistant_voice import is_tagalog, speak

SARI_SARI = [{"title": "18.1 Business-type checklists > Sari-sari store in Baguio City", "status": "VERIFIED",
              "url": "", "checked": "2026-11-23"}]
PASSAGE_TEXT = ("Business-type checklists > Sari-sari store in Baguio City\n"
                "1. Register the store name with DTI.\n2. Get the barangay business clearance.")
FEE_SOURCE = [{"title": "01.2 DTI Business Name Registration (Sole Proprietorship) > How much it costs",
               "status": "VERIFIED", "url": "", "checked": "2026-11-29"}]
FEE_FACT = "Fee — DTI business name registration:\nPHP 500 (city/municipality scope) plus PHP 30"


def test_a_passage_answer_gets_an_opening_line_in_place_of_the_raw_title():
    text = speak("How do I open a sari-sari store in Baguio?", PASSAGE_TEXT, SARI_SARI, "answer", "passages")

    assert text.split("\n")[0] == "**Here's how to apply — Sari-sari store in Baguio City:**"
    assert "Business-type checklists >" not in text


def test_the_answer_itself_is_unchanged_word_for_word():
    text = speak("How do I open a sari-sari store in Baguio?", PASSAGE_TEXT, SARI_SARI, "answer", "passages")

    assert text.endswith("\n1. Register the store name with DTI.\n2. Get the barangay business clearance.")


def test_a_tagalog_question_gets_a_tagalog_opening_and_the_data_stays_as_written():
    text = speak("Paano magbukas ng sari-sari store sa Baguio?", PASSAGE_TEXT, SARI_SARI, "answer", "passages")

    assert text.startswith("**Narito kung paano mag-apply — Sari-sari store in Baguio City:**")
    assert "1. Register the store name with DTI." in text


@pytest.mark.parametrize("question, opening", [
    ("How much is the DTI fee?", "Here's the fee"),
    ("What are the requirements for a business permit?", "Here's what you need"),
    ("Where is the BIR office?", "Here's where to go"),
    ("Who can join Kapatid Mentor ME?", "Here's who can apply"),
    ("How long does the BMBE certificate take to process?", "Here's how long it takes"),
    ("What is the penalty for late SSS contributions?", "Here's the penalty"),
    ("Tell me about OTOP Next Gen", "Here's what I found"),
    ("Magkano ang DTI?", "Narito ang bayad"),
    ("Saan ang opisina ng TESDA?", "Narito kung saan pupunta"),
    ("Ano ang mga kailangan para sa permit?", "Narito ang mga kailangan"),
    ("Sino ang puwedeng mag-apply sa SLP?", "Narito kung sino ang puwedeng mag-apply"),
])
def test_the_opening_line_fits_the_question(question, opening):
    text = speak(question, PASSAGE_TEXT, SARI_SARI, "answer", "passages")

    assert text.startswith("**" + opening + " — ")


def test_a_one_fact_answer_gets_the_opening_line_in_place_of_its_label():
    text = speak("How much is DTI?", FEE_FACT, FEE_SOURCE, "answer", "fact")

    assert text == "**Here's the fee — DTI business name registration:**\nPHP 500 (city/municipality scope) plus PHP 30"


def test_a_tagalog_fact_question_gets_the_tagalog_opening():
    text = speak("Magkano ang DTI?", FEE_FACT, FEE_SOURCE, "answer", "fact")

    assert text.startswith("**Narito ang bayad — DTI business name registration:**\nPHP 500")


def test_several_facts_keep_their_own_labels():
    several = FEE_FACT + "\nValidity — DTI business name registration:\nValid for 5 years"

    assert speak("DTI fee and validity?", several, FEE_SOURCE, "answer", "fact") == several


def test_the_subject_comes_from_the_answers_own_source_not_a_related_one():
    sources = [{"title": "Extra page", "status": "", "url": "", "related": True}] + SARI_SARI

    text = speak("How do I open a sari-sari store?", PASSAGE_TEXT, sources, "answer", "passages")

    assert "Sari-sari store in Baguio City:**" in text and "Extra page" not in text


def test_nothing_is_added_after_the_answer():
    # The card already shows the source and checked date, and the footer asks the reader to
    # confirm with the office, so neither is repeated after the answer.
    text = speak("How do I open a sari-sari store in Baguio?", PASSAGE_TEXT, SARI_SARI, "answer", "passages")

    assert text.endswith("2. Get the barangay business clearance.")


@pytest.mark.parametrize("kind", ["no_match", "off_topic"])
def test_a_decline_is_left_exactly_as_it_is(kind):
    line = "The information is not in the knowledge base. Please ask DTI, DOLE or DSWD Cordillera (CAR)."

    assert speak("anything", line, [], kind, "") == line


@pytest.mark.parametrize("question, tagalog", [
    ("Paano mag-apply ng loan sa SB Corp?", True),
    ("Magkano ang business permit?", True),
    ("Kailangan ko ba ng DTI?", True),
    ("How do I apply for an SB Corp loan?", False),
    ("What is OTOP?", False),
])
def test_tagalog_is_recognised_from_the_question(question, tagalog):
    assert is_tagalog(question) is tagalog


def test_the_ask_route_shows_the_assistant_voice(monkeypatch):
    monkeypatch.setattr(app, "answer_with_path", lambda question: (PASSAGE_TEXT, SARI_SARI, "answer", "passages"))
    client = app.app.test_client()

    reply = client.post("/ask", data={"question": "How do I open a sari-sari store?"}).get_data(as_text=True)

    assert reply.startswith("**Here's how to apply — Sari-sari store in Baguio City:**")


def test_a_numbered_list_becomes_an_ordered_list():
    html = str(app.format_answer("Steps:\n1. Register with DTI.\n2. Get a clearance."))

    assert "<ol><li>Register with DTI.</li><li>Get a clearance.</li></ol>" in html


def test_a_table_becomes_an_html_table():
    html = str(app.format_answer("| Scope | Fee |\n|---|---|\n| City | ₱500 |\n| National | ₱2,000 |"))

    assert "<table>" in html and "<th>Scope</th>" in html and "<td>₱500</td>" in html
    assert "|" not in html
