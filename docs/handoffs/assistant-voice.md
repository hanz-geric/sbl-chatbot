# Hand-off: Answers in the assistant's voice, and lists and tables that render

Round 5, follows #92 · PR #<pr> · 2026-12-03

## What changed
- **New `rag-service/assistant_voice.py`:** `speak(question, text, sources, kind, path)` puts an answer under one fixed opening line that fits the question.
  - English: "Here's the fee", "Here's what you need", "Here's where to go", "Here's who can apply", "Here's how long it takes", "Here's the penalty", "Here's how to apply", "Here's what I found".
  - Tagalog, when the question is Tagalog or Taglish: "Narito ang bayad", "Narito ang mga kailangan", "Narito kung saan pupunta", …
  - The line names the subject: the answer's own page ("Sari-sari store in Baguio City") or the fact's entity ("DTI business name registration").
  - It replaces the raw page title ("Business-type checklists > Sari-sari store in Baguio City") or the fact label ("Fee — DTI business name registration:").
  - **The answer under it is not changed.** Declines are returned as they are.
- **`app.py`:**
  - `/ask` calls `speak()` before showing and saving the reply.
  - `format_answer()` now renders numbered steps as an ordered list and markdown tables as HTML tables. Before, it handled only bold and bullets, so tables showed raw `|` (a known problem since #49).
- **`templates/index.html`:** styles for lists and tables.
- **Tests:** new `test_assistant_voice.py` (27 cases); one assertion in `test_app.py` updated, since the reply now starts with the opening line.
- **`SYSTEM_CONTEXT.md`:** §2 request flow (new step 11) and the decisions table.
- **Second commit, `facts.py`:** Tagalog question words in `ATTRIBUTE_WORDS`: "saan", "nasaan", "opisina", "tanggapan" (office); "sino ang puwede…" (eligibility); "gaano katagal … proseso", "ilang araw" (processing time). Before, "Saan ang opisina ng TESDA sa La Trinidad?" asked for no attribute and got the fee line and the office line together. Four tests in `test_tagalog_questions.py`. Over the 97 questions in the three sets, the fact path changes for exactly one, H05 (Tagalog), which now gives only the office, as its key expects. Noted as left for later in `docs/facts_growth_2026-12-03.md`.

## Values and decisions
- **No model rewords anything.** A chatbot that rephrases with a language model is how answers start to be made up, which #92 rules out. The only words that are ours are the opening line, chosen from a fixed list by what the question asks (the fee, the office, the steps…). Every fact is still copied from the data.
- **The data stays in its own language.** A Tagalog question gets a Tagalog opening line; the steps and fees under it stay as written in the knowledge base, because translating them would be rewording.
- **Nothing is added after the answer.** The answer card already shows the source and checked date ("From: …"), and the page footer asks the reader to confirm with the office, so a closing line repeated both. It was tried and removed after looking at the page.
- **A several-fact answer keeps its labels** ("Fee — …", "Office — …"), since one opening line cannot describe both.
- **It runs in `app.py`, not `answer.py`.** `evaluate.py` and the tests of `answer_with_path()` see the answer exactly as before. Every other open branch merges with it unchanged.

## Not done or known problems
- **Declines are still English only.** They are fixed lines; Tagalog versions would go in the same file if the team wants them.
- **Not checked against the real search here.** The page was driven in headless Chrome with all open branches merged and a keyword stand-in for the search, and looked right.

## How to check it
```
cd rag-service
.venv\Scripts\python.exe -m pytest -q
```
In the browser:
- "Paano magbukas ng sari-sari store sa Baguio?" starts with **Narito kung paano mag-apply — Sari-sari store in Baguio City:** and the steps show as a numbered list.
- "dti fee" starts with **Here's the fee — DTI business name registration:**.
- An answer with a table (for example, a question about the DTI fees by territorial scope that is answered from the passage) shows a real table.
