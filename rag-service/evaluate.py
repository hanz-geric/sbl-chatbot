import csv
import time
from pathlib import Path

from answer import answer_with_path

BASE = Path(__file__).parent
DOCS = BASE.parent / "docs"
QUESTIONS_PATHS = [
    DOCS / "test_questions.csv",
    DOCS / "test_questions_v5.csv",
    # Every LGU and every fact attribute (#89). Its rows say whether they should answer or decline.
    DOCS / "test_questions_coverage.csv",
]
# A decline is any reply that is not an answer: the assistant said it could not answer.
DECLINE_KINDS = {"no_match", "off_topic"}
RESULTS_PATH = BASE / "evaluation_results.md"


def load_questions(paths):
    questions = []

    for path in paths:
        with open(path, encoding="utf-8", newline="") as f:
            questions.extend(csv.DictReader(f))

    return questions


def typed_summary(outcomes):
    """Lines that count a correct decline as a success, for the questions that say what they expect."""
    lines = []
    for expected, label, wrong_label in [("decline", "Should decline", "Answered instead"),
                                         ("answer", "Should answer", "Declined instead")]:
        ids = [qid for qid, kind_expected, _ in outcomes if kind_expected == expected]
        if not ids:
            continue
        declined = [qid for qid, kind_expected, kind in outcomes
                    if kind_expected == expected and kind in DECLINE_KINDS]
        right = declined if expected == "decline" else [qid for qid in ids if qid not in declined]
        wrong = [qid for qid in ids if qid not in right]
        done = "Declined" if expected == "decline" else "Answered"
        shown = f" ({', '.join(right)})" if expected == "decline" and right else ""
        lines.append(f"{label}: {len(ids)}. {done}: {len(right)}{shown}. {wrong_label}: {', '.join(wrong) or 'none'}.")
    return lines


def build_report(questions, answer_fn):
    table = [
        "| ID | Kind | Path | Seconds | Score | Type |",
        "|---|---|---|---|---|---|",
    ]
    details = []
    outcomes = []

    for q in questions:
        print(f"{q['id']}: {q['question']}", flush=True)

        start = time.time()
        text, sources, kind, path = answer_fn(q["question"])
        seconds = round(time.time() - start, 1)

        expected_type = q.get("type") or ""
        table.append(
            f"| {q['id']} | {kind} | {path} | {seconds} |  | {expected_type} |"
        )
        if expected_type:
            outcomes.append((q["id"], expected_type, kind))

        details += [
            f"## {q['id']}: {q['question']}",
            "",
            f"**Expected answer:** {q['expected']}",
            "",
            *([f"**Should:** {expected_type}", ""] if expected_type else []),
            f"**Kind:** {kind}",
            "",
            f"**Path:** {path or 'none'}",
            "",
            f"**Response time:** {seconds} seconds",
            "",
            "**Actual answer:**",
            "",
            text,
            "",
            "**Sources:** "
            + ("; ".join(s["title"] for s in sources) or "none"),
            "",
        ]

    summary = typed_summary(outcomes)
    return "\n".join(
        ["# Evaluation results", "", *table, "", *summary, *([""] if summary else []), *details]
    )


def main():
    questions = load_questions(QUESTIONS_PATHS)
    print(f"Loaded {len(questions)} questions")

    report = build_report(questions, answer_with_path)

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"Saved {RESULTS_PATH.name}")


if __name__ == "__main__":
    main()
