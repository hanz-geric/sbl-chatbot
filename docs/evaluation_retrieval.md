# Retrieval evaluation (#52)

Run 2026-11-29 with `rag-service/evaluate_retrieval.py` on the 60 questions in `docs/testset.json`: 50 `answer` questions and 10 `decline` questions. The index is 306 hand-checked + 1,114 extracted passages. #50's clean-up isn't merged yet, so the off-scope stories are still in the index. The per-question tables are in `evaluation_retrieval_results.md`.

Without an answer model, **the top passage is the answer**, so hit@1 is the number that matters.

## Results

| Setup | hit@1 (strict) | hit@1 (after check) | hit@3 | declined |
|---|---|---|---|---|
| BM25 only | 28/50 (56%) | 29/50 (58%) | 36/50 (72%) | 0/10 |
| vector only | **38/50 (76%)** | **38/50 (76%)** | 41/50 (82%) | 0/10 |
| hybrid (current `search`) | 35/50 (70%) | 36/50 (72%) | 41/50 (82%) | 0/10 |
| hybrid, no hand-checked preference | 31/50 (62%) | 33/50 (66%) | 40/50 (80%) | 0/10 |

- **hit@1 (strict):** the top passage's section is one of the expected sections, or a subsection of one (03.5 covers 03.5.1).
- **hit@1 (after check):** the test set lists only hand-checked sections, so I read every extracted passage that came first (33 question/passage pairs, listed in the results file). Two answer their question and count as hits:
  - **H02:** S00001, the BNRS FAQ, states "at least 18 years of age". This counts for BM25 only and for the hybrid without the preference.
  - **T32:** S00077, SB Corp RISE UP, gives up to PHP 300,000 at 12% for up to 3 years. This counts for both hybrids.
  - The other 31 are off-scope (mostly ACPC farm stories) or don't answer the question.
- **declined:** retrieval returned nothing within `MAX_DISTANCE`. **No setup declines any of the 10.** In the hybrid, T47, H06 and H10 get a "Not covered" passage (08.3). T46, T49 and H07–H09 get a related passage on the same subject. T48 (SEC fee) gets an ACPC loan brochure, and T50 (weather) gets the contact directory.

## Does the hand-checked preference still help?

**Yes, for now. Keep `HAND_CHECKED_BONUS = 0.1`.** Without it, the hybrid's hit@1 after the check drops from 36 to 33, and 15 questions instead of 10 get an extracted passage first. Most of those are off-scope stories.

**This is provisional.** The issue asks for this call on a run after #50. #50 leaves the stories out of the index, which removes most of what the bonus protects against. **Re-run `python evaluate_retrieval.py` after #50 is merged and check this again.**

**Vector only beats the hybrid on hit@1 (38 vs 36).** For T29, T33 and T44 the vector search puts the right section first, but the hybrid doesn't. For T29 and T33 (Tagalog), BM25 lifts Tagalog ACPC stories, which share common Tagalog words with the question. `search` isn't changed here, since fixing misses is out of scope. It's worth a look in #53, and after #50.

## Misses by cause

The hybrid gets 14 of the 50 answer questions wrong at hit@1, after the check:

- **An off-scope extracted passage on top (9):** T14, T18, T29, T33, T34, T36, T38, T40, H05. Each gets an ACPC/DA farm-credit or cooperative story, the content #50 leaves out. All except T36 (BMBE) are Tagalog questions.
- **A wrong but nearby section (4):** T17 and T20 (02.2 *Where to apply* instead of 02.1A/02.5), T22 (02.12 instead of 02.7), and T44 (08.2 instead of 07.5).
- **A "Not covered" entry on top (1):** T19 (late business-tax penalty) gets K132 (08.3), but the expected sections are 02.1A/02.5.
- **Off-topic leaking in (decline questions):** all 10 decline questions return passages. #53's answer cutoff has to handle these.

**Seven questions are missed by every setup, even at hit@3:** T14, T18, T20, T34, T38, T40 and H05. All seven are Tagalog, which the English embedding model handles poorly. #50 should help with them by leaving out the stories.

## How to re-run

```
cd rag-service
.venv\Scripts\python.exe evaluate_retrieval.py
```

It needs the built `chroma_db/`. The run takes about a minute and rewrites `docs/evaluation_retrieval_results.md`. Update the tables above by hand and re-check the extracted passages listed there.
