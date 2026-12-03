"""Ask the assistant every question in docs/test_questions_battery.tsv and docs/testset.json, grade
each answer, and write check_answers.html showing every answer as the chatbot shows it.

    cd rag-service
    .venv\\Scripts\\python.exe check_answers.py

It uses the real search and index, so build the index first. The grading is a quick check, not the
final score (#57): an answer passes when it is the expected kind (an answer, a decline or the
off-topic line) and contains every expected word. Read the failures in the HTML page.
"""
import csv
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).parent
DOCS = BASE.parent / "docs"
BATTERY = DOCS / "test_questions_battery.tsv"
TESTSET = DOCS / "testset.json"
REPORT = BASE / "check_answers.html"
DECLINES = {"no_match", "off_topic"}


def load_questions():
    """(id, question, expected, must_not) for every question: the battery, then the testset."""
    questions = []
    with open(BATTERY, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            questions.append((row["id"], row["question"], row["expect"], row.get("must_not", "")))
    for item in json.load(open(TESTSET, encoding="utf-8")):
        lang = "" if item["lang"] == "EN" else "-" + item["lang"]
        expected = "DECLINE" if item["type"] == "decline" else ";".join(re.findall(r"\d[\d,./%]*\d|\d", item["key"]))
        questions.append((item["id"] + lang, item["q"], expected or "ANSWER", ""))
    return questions


def grade(expected, must_not, shown, kind):
    """True when the reply is the expected kind and holds every expected word."""
    if expected == "DECLINE":
        return kind in DECLINES
    if expected == "OFFTOPIC":
        return kind == "off_topic"
    if kind != "answer":
        return False
    text = shown.lower()
    if must_not and must_not.lower() in text:
        return False
    return expected == "ANSWER" or all(word.strip().lower() in text for word in expected.split(";"))


def run(ask, render):
    """Ask every question. `ask(question)` gives (shown text, sources, kind, path)."""
    rows = []
    for qid, question, expected, must_not in load_questions():
        shown, sources, kind, path = ask(question)
        rows.append({"id": qid, "question": question, "expected": expected, "kind": kind, "path": path,
                     "ok": grade(expected, must_not, shown, kind), "html": render(shown),
                     "source": next((s["title"] for s in sources if not s.get("related")), "")})
    return rows


def report(rows):
    passed = sum(row["ok"] for row in rows)
    parts = [f"<h1>Answer check: {passed} of {len(rows)} pass</h1>",
             "<p>Failures first. Each answer is shown as the chatbot shows it.</p>"]
    for row in sorted(rows, key=lambda row: row["ok"]):
        mark = "PASS" if row["ok"] else "FAIL"
        parts.append(
            f'<div class="q {mark.lower()}"><b>{mark} {html.escape(row["id"])}</b> '
            f'{html.escape(row["question"])}<br><small>expected: {html.escape(row["expected"])} · '
            f'kind: {row["kind"]} · path: {row["path"] or "none"} · source: {html.escape(row["source"])}</small>'
            f'<div class="a">{row["html"]}</div></div>')
    style = ("<style>body{font-family:sans-serif;max-width:900px;margin:auto}.q{border:1px solid #ccc;"
             "padding:8px;margin:8px 0}.fail{border-left:6px solid #c0392b}.pass{border-left:6px solid #1f6f50}"
             ".a{white-space:pre-line;background:#f3f5f4;padding:8px;margin-top:6px}table{border-collapse:collapse}"
             "td,th{border:1px solid #ccc;padding:2px 6px}</style>")
    return "<!doctype html><meta charset='utf-8'>" + style + "\n".join(parts)


def main():
    from answer import answer_with_path
    import app
    import assistant_voice

    def ask(question):
        text, sources, kind, path = answer_with_path(question)
        return assistant_voice.speak(question, text, sources, kind, path), sources, kind, path

    rows = run(ask, lambda text: str(app.format_answer(text)))
    REPORT.write_text(report(rows), encoding="utf-8")
    passed = sum(row["ok"] for row in rows)
    print(f"{passed} of {len(rows)} pass. Open {REPORT.name} to read every answer.")
    for row in rows:
        if not row["ok"]:
            print(f"  FAIL {row['id']}: {row['question']}")


if __name__ == "__main__":
    main()
