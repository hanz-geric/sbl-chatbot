"""Every question in the sweep files keeps its verdict (2026-12-03).

docs/test_questions_off_topic.txt holds everyday questions that must never be answered from a page,
as "who is the president of the philippines" was answered from the TESDA board directory.
docs/test_questions_business.txt, and every question the project's own sets expect answered, must
never be turned away as off-topic. These checks need no search, so they run with the other tests.
"""
import csv
import json
from pathlib import Path

import pytest

from test_answer import answer_module  # noqa: F401

DOCS = Path(__file__).resolve().parent.parent / "docs"


def lines(name):
    return [line.strip() for line in (DOCS / name).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def expected_answered():
    questions = [row["question"] for name in ["test_questions.csv", "test_questions_v5.csv", "test_questions_coverage.csv"]
                 for row in csv.DictReader((DOCS / name).open(encoding="utf-8"))
                 if row.get("type", "answer") == "answer" and "decline" not in row["expected"].lower()]
    questions += [row["question"] for row in csv.DictReader((DOCS / "test_questions_battery.tsv").open(encoding="utf-8"),
                                                             delimiter="\t") if row["expect"] not in ("DECLINE", "OFFTOPIC")]
    questions += [t["q"] for t in json.loads((DOCS / "testset.json").read_text(encoding="utf-8")) if t["type"] == "answer"]
    return questions


@pytest.mark.parametrize("question", lines("test_questions_off_topic.txt"))
def test_an_everyday_question_is_never_taken_for_a_business_one(question):
    assert answer_module.is_off_topic(question, 0.5) or not answer_module.names_something(question)


@pytest.mark.parametrize("question", lines("test_questions_business.txt") + expected_answered())
def test_a_business_question_is_never_turned_away(question):
    assert not answer_module.is_off_topic(question, 0.5)
