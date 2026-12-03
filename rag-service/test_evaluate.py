import evaluate


def test_load_questions_combines_both_csv_files(tmp_path):
    first = tmp_path / "questions.csv"
    second = tmp_path / "questions_v5.csv"

    first.write_text(
        "id,question,expected\nT01,Question one,Expected one\n",
        encoding="utf-8",
    )
    second.write_text(
        "id,question,expected\nV01,Question two,Expected two\n",
        encoding="utf-8",
    )

    questions = evaluate.load_questions([first, second])

    assert [q["id"] for q in questions] == ["T01", "V01"]


def test_build_report_includes_answer_path_and_details(monkeypatch):
    question = {
        "id": "T01",
        "question": "Test question?",
        "expected": "Expected answer",
    }

    monkeypatch.setattr(evaluate.time, "time", iter([1.0, 2.5]).__next__)

    def fake_answer(question):
        return (
            "Actual answer",
            [{"title": "DTI Guide"}],
            "answer",
            "fact",
        )

    report = evaluate.build_report([question], fake_answer)

    assert "| T01 | answer | fact |" in report
    assert "Actual answer" in report
    assert "Expected answer" in report
    assert "DTI Guide" in report
    assert "| Score |" in report


def test_build_report_leaves_path_blank_for_non_answers(monkeypatch):
    question = {
        "id": "T02",
        "question": "Unanswered question?",
        "expected": "Expected answer",
    }

    monkeypatch.setattr(evaluate.time, "time", iter([1.0, 2.0]).__next__)

    def fake_answer(question):
        return ("No match", [], "no_match", "")

    report = evaluate.build_report([question], fake_answer)

    assert "| T02 | no_match |  |" in report
