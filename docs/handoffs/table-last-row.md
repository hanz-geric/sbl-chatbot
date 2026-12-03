# Hand-off: a table's last row stays in the table

Found in the browser · PR #<pr> · 2026-12-03

## What was wrong
- "Where to go for help" showed its last row (Baguio City PLD) below the table, as plain text with `|` bars.
- **Cause:** `clean_context()` ends by trimming leftover punctuation (`[\s\-:;|]+$`). That trim took the closing `|` of a table's last row.
- `app.py` treats a line as a table row only when it starts **and** ends with `|`, so the row fell out of the table.
- **16 passages in the index** had this, among them:
  - the Mayor's Permit documentary requirements;
  - SB Corp RISE UP loans;
  - TESDA scholarships;
  - the DTI programs overview;
  - "Where to go for help".

## What changed
- **`clean.py`:** when the last line is a table row, only whitespace is trimmed and the closing bar is kept (added back if missing). Other text is trimmed as before.
- **`app.py`:** a table row is a line that starts with `|` and has one more `|`. A row missing its closing bar is still drawn in the table, so an index built before this fix shows correctly too.
- **Tests:**
  - `test_clean.py`: the bar is kept, and ordinary trailing punctuation is still trimmed;
  - `test_app.py`: a row without its closing bar stays in the table.

## How to check it
```
cd rag-service
.venv\Scripts\python.exe build_index.py
.venv\Scripts\python.exe -m pytest -q
```
In the browser, ask "Where can I get help with my business permit?". Every row of "Where to go for help", the PLD included, is inside the table.
