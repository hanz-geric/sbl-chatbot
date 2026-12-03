import csv
import time
from pathlib import Path

from answer import answer_with_path

BASE = Path(__file__).parent
DOCS = BASE.parent / "docs"
QUESTIONS_PATHS = [
    DOCS / "test_questions.csv",
    DOCS / "test_questions_v5.csv",
]
RESULTS_PATH = BASE / "evaluation_results.md"


def load_questions(paths):
    questions = []

    for path in paths:
        with open(path, encoding="utf-8", newline="") as f:
            questions.extend(csv.DictReader(f))

    return questions


def build_report(questions, answer_fn):
    table = [
        "| ID | Kind | Path | Seconds | Score |",
        "|---|---|---|---|---|",
    ]
    details = []

    for q in questions:
        print(f"{q['id']}: {q['question']}", flush=True)

        start = time.time()
        text, sources, kind, path = answer_fn(q["question"])
        seconds = round(time.time() - start, 1)

        table.append(
            f"| {q['id']} | {kind} | {path} | {seconds} |  |"
        )

        details += [
            f"## {q['id']}: {q['question']}",
            "",
            f"**Expected answer:** {q['expected']}",
            "",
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

    return "\n".join(
        ["# Evaluation results", "", *table, "", *details]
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
