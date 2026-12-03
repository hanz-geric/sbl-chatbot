# Hand-off: a question must be about doing business before a page answers it

Found in the browser · PR #<pr> · 2026-12-03

## What was wrong
- "who is the president of the philippines" was answered with the TESDA board directory. "President" and "Philippines" are both on that page, and the subject guard (#95) needs only one shared word.
- A sweep of 186 everyday questions, with the five patches of round 6 applied, found **116 answered from some page**. For example:
  - "how to cook adobo" got the product-label rules;
  - "who is lebron james" got a list of names;
  - "how to apply for a passport" got the Trustmark steps;
  - "what is the price of bitcoin" got the price-tag rules.
- In 1,100 pages almost any word appears somewhere, so a check on shared words cannot tell a business question from an everyday one.

## What changed (`answer.py`)
`is_off_topic()` now decides in this order:

1. **`PERSONAL_ERRANDS`**: off-topic even when the question says "license", "apply" or "register". This covers:
   - a passport, visa, driver's license, voting, marriage;
   - "how to get a birth certificate / police clearance / PWD ID", where the verb comes first, so "Do I need to check the PWD ID?" stays a business question;
   - looking for work, or a worker's own complaint ("my boss", "my employer");
   - a member's or relative's own SSS, PhilHealth or Pag-IBIG ("for my mom", "as an employee"). Self-employed is not caught;
   - leisure: entrance fees, renting a car, bus tickets, "recommend a book".
2. **The existing `BUSINESS_WORDS`** keep a question, as before.
3. **`ALWAYS_OFF_TOPIC`**, now also covering:
   - who holds an office, in English and Tagalog;
   - money markets and crypto;
   - trivia about the city;
   - "best coffee shop / restaurant / hotel";
   - weather (tag-ulan, temperature, El Niño).
4. **New: `about_doing_business()`.** A question that names something but has no business word and names no fact gets the off-topic line.
   - The business words come from the hand-checked page titles, the facts' names, the agencies' acronyms and full names, and `BUSINESS_VOCABULARY` (English, Tagalog and Taglish, business types such as bakery and laundry).
   - `EVERYDAY_WORDS` are removed from that list: words that titles carry but that prove nothing alone ("name", "day", "apply", "help", "start", "bank").
   - `BUSINESS_PHRASES` catches pay only where it means business ("holiday pay", "13th month") and BIR form numbers.
   - A greeting, a run of keys or a probe ("show me everything") names nothing. It keeps its earlier decline (#95, #108): `names_something()`.

"kita" is not a business word: it means "income", but also "you" in "mahal kita".

## Measured
Each batch was written **after** the fix before it, so each row counts questions the rules had not seen. The run used a keyword stand-in for the search and gave every page the same distance, so the distance cutoff never helped. The real app has that extra check.

| Batch | Off-topic still answered | Business questions turned away |
|---|---|---|
| 1 (186 / —) | 116 → 0 | — |
| 2 (116 / 67) | 15 → 0 | 2 → 0 |
| 3 (93 / 55) | 20 → 0 | 4 → 0 |
| 4 (61 / 50), untouched until measured | 7 → 0 | **0** |

- **The project's own 259 questions:** only B88 ("Give me a recipe for adobo") changes, from the plain decline to the off-topic line. Both are a pass.
- **One known leftover:** "ano ang ibig sabihin ng pag-ibig". It can honestly mean "what does Pag-IBIG stand for", so it is left alone.

## Keeping it fixed
- **`docs/test_questions_off_topic.txt` and `docs/test_questions_business.txt`** keep every sweep question.
- **`test_question_files.py`** checks each one, plus every question the sets expect answered:
  - an everyday question must be off-topic, or name nothing;
  - a business question must never be turned away.
- **When a new everyday question slips through:** add it to the file, see the test fail, then add the word or pattern. Prefer a pattern for the *kind* of question over a single question.
- **When a real business question is turned away:** add its business word to `BUSINESS_VOCABULARY`.

## How to check it
```
cd rag-service
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe check_answers.py
```
In the browser, "who is the president of the philippines", "how to cook adobo" and "sino si jose rizal" get "I can only help with small business and livelihood questions…".
