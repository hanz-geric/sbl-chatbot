import json
from datetime import date
from pathlib import Path

import answer as answer_module
import retrieval

BASE = Path(__file__).parent
TESTSET_PATH = BASE.parent / "docs" / "testset.json"
RESULTS_PATH = BASE.parent / "docs" / "evaluation_retrieval_results.md"
SNIPPET = 300


def in_sections(section, expected):
    """An expected section also covers its subsections: 03.5 covers 03.5.1, not 03.50."""
    return any(section == e or section.startswith(e + ".") for e in expected)


def hit_at(found, expected, k):
    return any(in_sections(doc.metadata["section"], expected) for doc in found[:k])


def needs_check(found):
    return bool(found) and not found[0].metadata["id"].startswith("K")


def bm25_only(question):
    return retrieval.keyword_search(retrieval.clean_query(question))[:retrieval.TOP_K]


def vector_only(question):
    return retrieval.rank(retrieval.vector_candidates(question))[:retrieval.TOP_K]


def hybrid(question):
    return retrieval.search(question)


def hybrid_no_bonus(question):
    results = retrieval.vector_candidates(question)
    if not results:
        return []
    meaning = [doc for doc, _ in sorted(results, key=lambda result: result[1])]
    return retrieval.fuse([meaning, retrieval.keyword_search(retrieval.clean_query(question))])[:retrieval.TOP_K]


def hybrid_sentences(question):
    """The passages that give the answer's sentences (#54), top passage first."""
    found = retrieval.search(question)[:answer_module.MAX_PASSAGES]
    return answer_module.combine_best_units(question, found)[1] if found else []


def label(doc):
    return f"{doc.metadata['section']} ({doc.metadata['id']})"


def top_three(found):
    return "; ".join(label(doc) for doc in found[:3]) or "nothing"


if __name__ == "__main__":
    setups = [("BM25 only", bm25_only), ("vector only", vector_only), ("hybrid", hybrid), ("hybrid, no hand-checked preference", hybrid_no_bonus), ("hybrid + sentence selection", hybrid_sentences)]

    with open(TESTSET_PATH, encoding="utf-8") as f:
        questions = json.load(f)
    print(f"Loaded {len(questions)} questions")

    results = {}
    for name, run in setups:
        results[name] = {}
        for question in questions:
            results[name][question["id"]] = run(question["q"])
        print(f"{name}: done", flush=True)

    answered = [q for q in questions if q["type"] == "answer"]
    declines = [q for q in questions if q["type"] != "answer"]

    summary = [
        f"| Setup | hit@1 (strict) | hit@3 | top passage needs a check | declined ({len(declines)} questions) | \"Not covered\" on top |",
        "|---|---|---|---|---|---|",
    ]
    for name, _ in setups:
        found = results[name]
        at_1 = sum(1 for q in answered if hit_at(found[q["id"]], q["sections"], 1))
        at_3 = sum(1 for q in answered if hit_at(found[q["id"]], q["sections"], 3))
        checks = [q["id"] for q in answered if needs_check(found[q["id"]])]
        declined = sum(1 for q in declines if not found[q["id"]])
        not_covered = sum(1 for q in declines if found[q["id"]] and found[q["id"]][0].metadata["section"] == "08.3")
        summary.append(
            f"| {name} | {at_1}/{len(answered)} ({round(100 * at_1 / len(answered))}%) | {at_3}/{len(answered)} "
            f"({round(100 * at_3 / len(answered))}%) | {len(checks)} | {declined}/{len(declines)} | {not_covered}/{len(declines)} |"
        )

    per_question = ["| ID | Question | Type | Expected sections | " + " | ".join(name for name, _ in setups) + " |", "|---|---|---|---|" + "---|" * len(setups)]
    for question in questions:
        row = [question["id"], question["q"], question["type"], ", ".join(question["sections"]) or "none"]
        row += [top_three(results[name][question["id"]]) for name, _ in setups]
        per_question.append("| " + " | ".join(row) + " |")

    missed = []
    for question in answered:
        if not any(hit_at(results[name][question["id"]], question["sections"], 3) for name, _ in setups):
            missed.append(f"- **{question['id']}** {question['q']} (expected {', '.join(question['sections'])}); hybrid found {top_three(results['hybrid'][question['id']])}")

    to_check = []
    for name, _ in setups:
        for question in answered:
            found = results[name][question["id"]]
            if needs_check(found):
                top = found[0]
                to_check.append(f"- **{question['id']}** ({name}) {top.metadata['id']} *{top.metadata['title']}*: {' '.join(top.page_content[:SNIPPET].split())}")

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(
            ["# Retrieval evaluation results", "", f"Run {date.today().isoformat()} on {len(questions)} questions from `docs/testset.json`.", "",
             f"hit@1 and hit@3 are over the {len(answered)} `answer` questions; the last two columns are over the {len(declines)} `decline` and `off_topic` questions.", ""]
            + summary
            + ["", "## Per question", ""] + per_question
            + ["", "## Missed by every setup (hit@3)", ""] + (missed or ["- none"])
            + ["", "## Top passage needs a person to check (extracted passage on top)", ""] + (to_check or ["- none"])
            + [""]
        ))
    print(f"Saved {RESULTS_PATH.name}")
