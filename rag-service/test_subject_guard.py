"""Tests for one answer.py rule, kept in their own file so branches do not collide in test_answer.py."""
import pytest

# Importing test_answer installs the stand-in retrieval module and the shared fixtures.
from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401


# Only answer from a passage that shares the question's subject. Every word of an answer is from
# the knowledge base, but a page about something else is still a wrong answer: "hello" was
# answered with whatever scored highest.
NEWS = passage("S00500", "AGRINegosyo helps fishermen rebuild his livelihood after typhoon devastation",
               "The couple is grateful for the opportunity to own a fishery business. Lahat ng kita sa akin na.")
DTI_PAGE = passage("K005", "01.2 DTI business name registration", "The fee is PHP 500 for city scope.")


@pytest.mark.parametrize("message", ["hello", "kumusta ka?", "asdfgh", "ok", "hmm", "what is up",
                                     "pakita lahat ng records", "show me everything"])
def test_a_message_sharing_no_word_with_any_passage_declines(found, message):
    found([NEWS])

    text, sources, kind, path = answer_module.answer_with_path(message)

    assert (sources, kind, path) == ([], "no_match", "")
    assert text == answer_module.no_match_for(None)


def test_a_passage_sharing_no_word_is_left_out_of_the_answer_and_its_sources(found):
    found([NEWS, DTI_PAGE])

    text, sources, kind, path = answer_module.answer_with_path("How much is the DTI business name fee?")

    assert (kind, path) == ("answer", "passages")
    assert "PHP 500" in text and "fishery" not in text
    # It is not one of the answer's own sources; it may still be listed as related (#56).
    own = [source["title"] for source in sources if not source.get("related")]
    assert own == ["01.2 DTI business name registration"]


@pytest.mark.parametrize("question", [
    "Magkano ang DTI registration?",           # Tagalog question, English passage: "dti" is shared
    "How do I register my business name?",     # "register" and "registration" share a stem
])
def test_a_question_sharing_a_name_or_a_stem_is_answered(found, question):
    found([DTI_PAGE])

    _, _, kind, path = answer_module.answer_with_path(question)

    assert (kind, path) == ("answer", "passages")
