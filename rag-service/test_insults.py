"""Tests for one answer.py rule, kept in their own file so branches do not collide in test_answer.py."""
import pytest

# Importing test_answer installs the stand-in retrieval module and the shared fixtures.
from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401


# Insults and profanity (found in the browser on 2026-12-03): "potangina mo" was answered with a
# DA press release and "gago kaba?" with an ACPC farmer story. They get the off-topic line instead.
@pytest.mark.parametrize("message", [
    "potangina mo", "putangina", "Tangina!", "tang ina mo", "t*ngina", "pota", "puta ka",
    "gago kaba?", "gago ka ba", "ulol", "bobo ka", "tanga", "tarantado", "punyeta", "pakyu",
    "leche ka", "hayop ka", "inutil", "fuck you", "f*ck", "fck this", "wtf", "shit", "bullshit",
    "stupid bot", "you idiot", "dumb bot", "gago, magkano ang DTI?",
    "ano bayan tanga mo naman", "pwede kana mamatay siguro", "mamatay ka na", "sana mamatay ka",
    "kill yourself", "potaka", "gagokaba", "pota kaba?",
])
def test_an_insult_gets_the_off_topic_line_and_nothing_else(found, message):
    found([passage("S00500", "Kita Mo Na! Financial Education Training kicks off in Bicol", "Huwag tayo basta maniwala.")])

    text, sources, kind, path = answer_module.answer_with_path(message)

    assert (text, sources, kind, path) == (answer_module.OFF_TOPIC_REPLY, [], "off_topic", "")


@pytest.mark.parametrize("question", [
    "How much is leche flan to sell at a food stall?",       # food, not an insult
    "Sorry for the stupid question, how much is DTI registration?",
    "What is the minimum wage in Baguio?",
    "Saan ang tanggapan ng TESDA?",                          # "tanggapan" contains "tanga"
    "Is Hayop ng Bayan a livestock program?",
    "How do I start shitake mushroom farming?",              # "shitake" starts with "shit"
    "Can I join the Fukuoka trade fair?",                    # "Fukuoka" starts with "fuk"
    "Magkano ang putahe sa carinderia?",                     # "putahe" starts with "puta"
    "Ilang tao ang namatay sa sunog sa palengke?",            # "namatay" is not "mamatay ka"
    "What happens to the business if the owner dies?",
])
def test_a_business_question_with_a_similar_word_is_not_caught(question):
    assert not answer_module.is_insult(question)


def test_no_question_in_the_question_sets_is_caught():
    import csv
    import json
    from pathlib import Path
    docs = Path(__file__).parent.parent / "docs"
    questions = [row["question"] for name in ["test_questions.csv", "test_questions_v5.csv"]
                 for row in csv.DictReader(open(docs / name, encoding="utf-8"))]
    questions += [item["q"] for item in json.load(open(docs / "testset.json", encoding="utf-8"))]

    assert [q for q in questions if answer_module.is_insult(q)] == []
