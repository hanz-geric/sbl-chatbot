# Question sets: read this before adding or trusting a question

## The sets

| File | Questions | Run by | What it is for |
|---|---:|---|---|
| `test_questions.csv` | 60 | `evaluate.py` | The original answer questions (T, H). |
| `test_questions_v5.csv` | 20 | `evaluate.py` | Added for the v5 comparison (V). |
| `test_questions_coverage.csv` | 29 | `evaluate.py` | Every LGU and every fact attribute (#89), and the two ranking cases (#90). |
| `testset.json` | 60 | `evaluate_retrieval.py` | Retrieval hit@k, with the sections that hold each answer and `type` answer/decline. |

`test_questions_coverage.csv` has four extra columns:

- `type`: `answer` or `decline`. `evaluate.py` counts these automatically, so **a correct decline counts as a success**, not a miss.
- `lgu`: the LGU the question names, if any.
- `attribute`: the fact attribute it asks for.
- `source`: the chunk id(s) the expected answer comes from. A test checks that every id exists.

## The rule

**Where a change is aimed at behaviour the question sets do not exercise, add the question first.**

## Why: a byte-identical sweep is not evidence

Two wrong-LGU defects were fixed in the week of 2026-12-01 (a Mankayan question answered from a
Baguio page; a Sablan question answered with Baguio's rules). Both times the sweep of all 80
questions came back **byte-identical**. Nothing was wrong with the fixes. No question in any set
named a Benguet town outside La Trinidad, so the measurement could not see the half of the
service area where both bugs lived. That is how they survived for weeks.

The same blind spot hid the fact work: `processing_time` grew from 1 fact to 8, but almost no
question asked how long anything takes, so the growth did not show in the numbers.

So, before you read "nothing changed" as "nothing broke", ask whether any question could have
changed. If none could, write one that can, then run the sweep.

## Writing a question

1. **Check the index first.** Find the chunk that answers it, in `rag-service/data/chunks.json`
   or `scraped_chunks.json`, and write the expected answer from that chunk's words. Put its id
   in `source`. Do not write a key from memory or from what the answer "should" be.
2. **Say whether it should answer or decline.** A town with no page of its own (#87), a fact
   marked `covered: false` (#80), or something the knowledge base does not cover is a
   `decline`. Write what a correct decline names (the office to ask) in `expected`.
3. **Use a new id.** L for an LGU question, A for an attribute question and R for a ranking
   case in the coverage file; a test rejects ids already used in the other sets.
4. **Keep the coverage.** Tests check that all 14 LGUs and all eight attributes still appear.

## What the coverage questions do today

Checked on 2026-12-03 without the index (fact and penalty paths only; the passage path needs
the index):

- **A01–A11** (attributes): all eleven go where their key says: six from a fact, three from
  the penalty fact, and A03 and A08 as fact declines (`covered: false`).
- **L01, L02** (Baguio, La Trinidad processing time): answered from facts.
- **L03–L05** (Itogon, Tuba, Bokod) and **L15, L16** (BIR office, minimum wage for uncovered
  towns): passages; they should answer from the town's own page or the region-wide page.
- **L06–L14** (the nine towns with no page): passages. They decline only once #87 is merged.
  Until then they are expected to show up as "Answered instead" in the summary. That is the
  point: the set can now see the gap.
- **R01, R02** ("dti fee"; registering employees with SSS): the two ranking defects in #90.
  Before #90 they answer, but from the wrong page (the Trustmark fee; the household-employer
  steps), so the summary counts them as answered and only the Score column and the sources
  show the defect. After #90, R01 comes from the business name fee fact and R02 from the
  employer page.
