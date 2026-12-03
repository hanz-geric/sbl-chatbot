# Hand-off: Accuracy fixes found by testing 150 questions

Round 5, follows #92 · PR #<pr> · 2026-12-03

**Built on all of these:** #87 (with its follow-up), #88, #89, #90, #93, #94, #95 and `assistant-voice`. Merge it last.

## How it was tested
150 questions were run through `answer_with_path()` and `assistant_voice.speak()`, exactly as `/ask` does:
- **90 new questions:** written the way people type, in English, Tagalog and Taglish, covering every topic, all 14 towns, insults and gibberish. Each one's expected words were taken from `facts.json` or the page text.
- **The 60 in `docs/testset.json`.**

The real search (MiniLM + Chroma) cannot run in the sandbox, so a keyword stand-in over the same 1,247 indexed pages was used. **Re-run on a laptop with `check_answers.py`** (see How to check it).

Result with the stand-in:

| | Before | After |
|---|---|---|
| New questions answered correctly | 75 / 90 | 81 / 90 |
| `testset.json` | 36 / 60 | 40 / 60 |

12 questions went from wrong to right; none went from right to wrong.

## What changed
- **Weather is always off-topic** (`ALWAYS_OFF_TOPIC`). "What is the weather in Baguio tomorrow?" was answered with an agri-insurance article about typhoons. "weather-proof packaging" is still a business question.
- **Tagalog words reach English pages** (`TAGALOG_TO_ENGLISH`, `search_query()`).
  - A fixed word list gives English meanings to common Tagalog words (magtayo → start, bayad → fee, buwis → tax, pautang → loan…).
  - They are added to what is searched and to what the subject guard compares. The question itself is not changed and an English question is searched exactly as typed.
  - Fixed: "ano ang kailangan para magtayo ng negosyo", "Paano ako magbabayad ng business tax online?", T05, T11.
- **`facts.py`: "paano" asks for the steps.** "Paano mag-register ng business name sa DTI?" now gives the BNRS steps, not the fee.
- **A named body must be in the answer** (`names_another_body()`).
  - Words in capitals that name a body ("BDO", "BFP", "DBP") must appear in the passage that answers, by acronym, full name or publisher.
  - "What is the interest rate of a BDO business loan?" was answered with the DA's Agri-Negosyo 2% rate. It now gets the "not covered" reply.
- **The "not covered" page is a decline** even when it is the only page that names the body.
- **`facts.py`: "when" and "deadline"** go to the passages when no attribute is asked. "When is the deadline for renewing…" used to get the office and requirements facts.
- **`facts.py`: "minimum wage"** asks for the wage fact (PHP 505).
- **`assistant_voice.py`: the opening line is careful.**
  - Yes/no questions ("Kailangan ko pa bang magbayad…?") get "Here's what I found", not "Here's what you need".
  - Unreadable page titles ("Php 505.00", "2024", "UPDATED as of 23Jun2026_ANYO…", "Common questions across topics") are left out of it.
- **Second commit: `check_answers.py` and `docs/test_questions_battery.tsv`.** The 90 new questions are kept, with the words each answer must contain. `check_answers.py` asks them and the 60 `testset.json` questions through the real search, grades each one, and writes `check_answers.html`, showing every answer as the chatbot shows it, with lists and tables, failures first. `test_check_answers.py` pins the grading.
- **Tests:** new `test_answer_accuracy.py` (25 cases). One older test in `test_answer.py` now puts "DTI" in its made-up page, since it asks a DTI question.

## Not done or known problems
- **News stories still answer some Tagalog questions** (T18, T40 in `testset.json`), because Tagalog press releases share words with Tagalog questions. Removing them from the index is #71.
- **Generic pages win some English questions with the stand-in search** ("How do I register with the BIR?" gets "Common questions across topics"). The real hybrid search ranks differently; check with `check_answers.py`.
- **The Tagalog word list is short on purpose.** Add a word only with its plain dictionary meaning.

## How to check it
```
cd rag-service
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe check_answers.py
```
Then open `check_answers.html`.
