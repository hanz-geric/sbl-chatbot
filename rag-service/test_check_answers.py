import check_answers


def test_grading_accepts_the_expected_kind_and_words():
    assert check_answers.grade("500", "", "The fee is PHP 500.", "answer")
    assert not check_answers.grade("500", "", "The fee is PHP 130.", "answer")
    assert not check_answers.grade("500", "Trustmark", "Trustmark fee: PHP 500.", "answer")
    assert check_answers.grade("DECLINE", "", "Not in the knowledge base.", "no_match")
    assert check_answers.grade("OFFTOPIC", "", "I can only help…", "off_topic")
    assert not check_answers.grade("OFFTOPIC", "", "Not in the knowledge base.", "no_match")


def test_every_question_is_asked_and_failures_come_first_in_the_report():
    rows = check_answers.run(lambda question: ("Answer", [{"title": "Page"}], "answer", "passages"), str)

    assert len(rows) == len(check_answers.load_questions()) >= 150
    html = check_answers.report(rows)
    assert html.index("FAIL") < html.index("PASS")
