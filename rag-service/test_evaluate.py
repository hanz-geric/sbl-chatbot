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


# Question sets that can see the whole service area (#89).
import csv  # noqa: E402
import json  # noqa: E402

import facts  # noqa: E402

COVERAGE = evaluate.DOCS / "test_questions_coverage.csv"
LGUS = ["Baguio City", "La Trinidad", "Itogon", "Tuba", "Sablan", "Kapangan", "Kibungan", "Bakun",
        "Mankayan", "Buguias", "Atok", "Kabayan", "Bokod", "Tublay"]


def coverage_rows():
    with open(COVERAGE, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_evaluate_runs_the_coverage_questions_too():
    assert COVERAGE in evaluate.QUESTIONS_PATHS


def test_every_lgu_is_named_by_a_question():
    rows = coverage_rows()

    assert sorted({row["lgu"] for row in rows if row["lgu"]}) == sorted(LGUS)
    for row in rows:
        if row["lgu"]:
            # The LGU column must describe the question, not just label it.
            assert row["lgu"].split()[0].lower() in row["question"].lower(), row["id"]


def test_every_fact_attribute_is_exercised():
    assert {row["attribute"] for row in coverage_rows()} >= set(facts.ATTRIBUTES)


def test_every_question_says_whether_it_should_answer_or_decline():
    assert {row["type"] for row in coverage_rows()} == {"answer", "decline"}


def test_every_expected_answer_cites_a_chunk_that_exists():
    data = evaluate.BASE / "data"
    ids = {c["id"] for c in json.load(open(data / "chunks.json", encoding="utf-8"))}
    ids |= {c["id"] for c in json.load(open(data / "scraped_chunks.json", encoding="utf-8"))}
    for row in coverage_rows():
        cited = row["source"].split()
        assert cited and set(cited) <= ids, row["id"]


def test_coverage_ids_are_new():
    taken = {q["id"] for q in evaluate.load_questions(evaluate.QUESTIONS_PATHS[:2])}
    ids = [row["id"] for row in coverage_rows()]

    assert len(ids) == len(set(ids))
    assert not set(ids) & taken


def test_a_correct_decline_counts_as_a_success(monkeypatch):
    questions = [
        {"id": "L01", "question": "Permit in Sablan?", "expected": "Decline.", "type": "decline"},
        {"id": "L02", "question": "Permit in Kapangan?", "expected": "Decline.", "type": "decline"},
        {"id": "L03", "question": "Permit in Itogon?", "expected": "Itogon list.", "type": "answer"},
        {"id": "T01", "question": "Old question?", "expected": "Old.", "type": ""},
    ]
    replies = {"L01": ("Ask the municipal hall.", [], "no_match", ""),
               "L02": ("Baguio's rules.", [{"title": "Baguio"}], "answer", "passages"),
               "L03": ("Itogon list.", [{"title": "Itogon"}], "answer", "passages"),
               "T01": ("Old.", [], "answer", "fact")}
    asked = iter(questions)
    monkeypatch.setattr(evaluate.time, "time", lambda: 1.0)

    report = evaluate.build_report(questions, lambda question: replies[next(asked)["id"]])

    assert "| L01 | no_match |  | 0.0 |  | decline |" in report
    assert "| T01 | answer | fact | 0.0 |  |  |" in report
    assert "Should decline: 2. Declined: 1 (L01). Answered instead: L02." in report
    assert "Should answer: 1. Answered: 1. Declined instead: none." in report
