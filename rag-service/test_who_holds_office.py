"""A question about who holds a public office is off-topic (found in the browser, 2026-12-03).

"who is the president of the philippines" was answered from the TESDA board directory, because
"President" and "Philippines" are on that page. The knowledge base is about doing business, and
who holds an office changes with every election, so these get the off-topic line.
"""
import pytest

from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401

DIRECTORY = passage("S00900", "TESDA BOARD DIRECTORY", "Philippine Red Cross\nPresident\nPresident and Chairman",
                    section="TESDA")


@pytest.mark.parametrize("question", [
    "who is the president of the philippines", "Who is the current President of the Philippines?",
    "Sino ang presidente ng Pilipinas?", "sino ang pangulo ng pilipinas", "Who is the mayor of Baguio?",
    "who is the vice president", "Who is the DTI secretary?", "Sino ang mayor ng La Trinidad?",
    "sino yung secretary ng dti", "who is the punong barangay", "Who are the councilors of Baguio?",
    "who is the president of the cooperative",
])
def test_a_question_about_who_holds_an_office_is_off_topic(found, question):
    found([DIRECTORY])

    text, sources, kind, path = answer_module.answer_with_path(question)

    assert (text, sources, kind, path) == (answer_module.OFF_TOPIC_REPLY, [], "off_topic", "")


@pytest.mark.parametrize("question", [
    "Who can apply for a DTI business name?", "Who issues the barangay clearance?",
    "Who is eligible for SB Corp loans?", "Who signs the Mayor's Permit application?",
])
def test_other_who_questions_are_not_caught(question):
    assert not answer_module.is_off_topic(question, 0.5)
