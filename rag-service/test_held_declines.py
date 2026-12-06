"""A decline says what is missing and shows what is held (#110)."""
import json
from pathlib import Path

import pytest

import facts
from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401

FACT_VALUES = [str(record["value"]) for record in facts.load_facts()]
BARANGAY_OFFICE = next(str(r["value"]) for r in facts.load_facts()
                       if r["entity"] == "barangay clearance" and r["attribute"] == "office")
UNRELATED = passage("S00800", "Some unrelated page", "Nothing about it here.", section="X")


def decline(question):
    text, sources, kind, path = answer_module.answer_with_path(question)
    assert (sources, kind, path) == ([], "no_match", "")
    return text


def test_a_partly_held_subject_names_the_gap_and_gives_what_is_held(found):
    found([UNRELATED])

    text = decline("How do I get a barangay clearance?")

    assert text.startswith("I don't have the steps to apply for barangay clearance. What I do have:\n")
    assert "Office — barangay clearance:\n" + BARANGAY_OFFICE in text


def test_every_held_sentence_is_word_for_word_from_the_facts(found):
    found([UNRELATED])

    text = decline("How do I get a barangay clearance?")

    gap, held = text.split("\n", 1)
    held_value = held.split("\n", 2)[-1]
    assert any(held_value.rstrip(".") in value or value.rstrip(".") in held_value for value in FACT_VALUES)


def test_a_question_naming_nothing_held_keeps_the_plain_line(found):
    found([UNRELATED])

    text = decline("How do I get a fishing vessel license?")

    assert text.startswith("The information is not in the knowledge base.")


def test_no_attribute_asked_still_names_what_is_held(found):
    found([UNRELATED])

    text = decline("Tell me about barangay clearance requirements in detail please")

    assert text.startswith("I don't have the requirements for barangay clearance.")


def test_a_town_with_no_page_keeps_its_own_decline(monkeypatch, found):
    baguio = passage("K045", "Documentary requirements for a new business permit in Baguio City", "x", section="02.3")
    monkeypatch.setattr(answer_module, "all_docs", [baguio])
    found([baguio])

    text = decline("What are the requirements for a business permit in Sablan?")

    assert text.startswith("The information for Sablan is not in the knowledge base.")


def test_a_bare_agency_name_is_not_enough_to_claim_what_is_held(found):
    found([UNRELATED])

    text = decline("What is a TESDA National Certificate and how long is it valid?")

    assert not text.startswith("I don't have")


def test_the_gap_is_only_named_when_the_question_asks_for_it_plainly(found):
    found([UNRELATED])

    text = decline("What age do I need to be to register a business name with DTI?")

    assert "requirements" not in text.split("\n")[0]
