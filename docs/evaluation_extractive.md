# Extractive answer evaluation — Issue #57

Run: 2026-12-03
Questions: 80 (T01–T50, H01–H10, V01–V20)
Scorer: A only; see scoring limitation below.

## Results

| Group | Questions | Mean score | Average response time |
|---|---:|---:|---:|
| T | 50 | 4.18/5 | 1.04 s |
| H | 10 | 4.60/5 | 1.09 s |
| V | 20 | 3.95/5 | 1.14 s |
| **Overall** | **80** | **4.18/5** | **1.07 s** |

Raw Scorer A total: 334/400; exact mean: 4.175/5. All 80 questions have scores. All Scorer A `made_up` flags are `no`.

## Scores by answer path

| Path | Questions | Mean score | Average response time |
|---|---:|---:|---:|
| fact | 12 | 3.83/5 | 0.13 s |
| passages | 62 | 4.29/5 | 1.34 s |
| penalty_fact | 1 | 5.00/5 | 0.00 s |

These statistics cover the 75 answer responses with a path. The other five responses were no-match/off-topic and have no answer path.

## Decline behavior

Seven questions were expected to be declined. Four were correctly classified as declines: T47, T50, H08 and H10. Decline accuracy is **4/7 (57.1%)**.

Read that figure with the reclassification below in mind: the decline set went from ten questions to seven this run, because T46, H07 and T49 were retyped from `decline` to `answer`. The same four successes are **4/10 (40%)** against the previous testset, so the change from the earlier run is in how the questions are classified, not in how the system behaves. T46 and H07 are retyped on the evidence that the knowledge base now covers them (sections 01.10 Trademarks (IPOPHL) and 10.5 Minimum wage in Baguio City and Benguet); T49 is retyped because the loan requirements are covered, and its key still requires that the answer not promise approval.

- H06 says the fee is not covered, but its kind is `answer` rather than a decline.
- H09 discusses a CDA name-reservation fee although the question asks for the registration fee.
- T48 supplies SEC fee information although the expected answer says to decline. The answer-evaluation question is in English, while the retrieval testset version is in Tagalog; confirm the intended expected-answer policy.

Issues #80 and #81 separately track decline/fact handling and review of the decline set. This evaluation records behavior; it does not fix those issues.

## Retrieval evaluation

The retrieval evaluation used 60 questions from `docs/testset.json`. Hit@1 and hit@3 use the 53 answer questions; decline metrics use seven decline/off-topic questions.

| Setup | hit@1 | hit@3 | Top passage needs check | Declined |
|---|---:|---:|---:|---:|
| BM25 only | 29/53 (55%) | 41/53 (77%) | 16 | 0/7 |
| Vector only | 39/53 (74%) | 45/53 (85%) | 6 | 0/7 |
| Hybrid | 38/53 (72%) | 44/53 (83%) | 9 | 0/7 |
| Hybrid, no hand-checked preference | 36/53 (68%) | 43/53 (81%) | 12 | 0/7 |

Hand-checked preference improves hybrid hit@1 by four percentage points (72% vs 68%) on this updated testset. Vector-only has the highest hit@1 and hit@3 in this run.

**Sentence selection:** A separate hit@1/hit@3 value is not reported. Handoff #54 explains that sentence selection retains the hybrid top passage, so passage ranking does not change; hit@1 cannot differ and hit@3 could only decrease. Sentence selection changes answer text, so answer scoring is the appropriate evaluation.

The testset was reclassified on 2026-12-02: T46, H07 and T49 changed from decline to answer. The updated 53-answer/7-decline results are not strictly comparable with the earlier 50-answer/10-decline run.

## Comparison with v5

| Group | v5 mean | Current mean | v5 average time | Current average time |
|---|---:|---:|---:|---:|
| T | 4.38/5 | 4.18/5 | 20.07 s | 1.04 s |
| H | 4.50/5 | 4.60/5 | 16.95 s | 1.09 s |
| V | 4.40/5 | 3.95/5 | 37.41 s | 1.14 s |
| T + H combined | 4.40/5 | 4.25/5 | 19.55 s | 1.05 s |

Current overall mean: 4.18/5. Historical v5 overall mean: 4.40/5. Current recorded response times are substantially lower.

Treat score comparisons cautiously: v5 was scored by an AI rater, while current scores are Scorer A's human ratings. The system and evaluation environment also differ. Scorer A marked no answers as made-up; do not assume both evaluations used identical raters or conditions.

## Questions with lower current scores than v5

| ID | v5 | Current | Change |
|---|---:|---:|---:|
| T02 | 5 | 4 | -1 |
| T12 | 5 | 4 | -1 |
| T14 | 5 | 3 | -2 |
| T15 | 5 | 3 | -2 |
| T18 | 3 | 2 | -1 |
| T22 | 5 | 4 | -1 |
| T24 | 5 | 3 | -2 |
| T26 | 5 | 4 | -1 |
| T29 | 5 | 4 | -1 |
| T32 | 4 | 1 | -3 |
| T34 | 5 | 2 | -3 |
| T36 | 5 | 1 | -4 |
| T41 | 5 | 3 | -2 |
| T47 | 5 | 3 | -2 |
| T48 | 5 | 2 | -3 |
| T49 | 4 | 3 | -1 |
| H08 | 5 | 3 | -2 |
| H10 | 5 | 3 | -2 |
| V03 | 5 | 4 | -1 |
| V05 | 4 | 3 | -1 |
| V06 | 3 | 2 | -1 |
| V08 | 5 | 2 | -3 |
| V12 | 5 | 3 | -2 |
| V15 | 5 | 3 | -2 |
| V16 | 5 | 2 | -3 |

Examples reviewed:
- T32: lists loan products but omits the requested loan amount, interest, term and processing fee.
- T34: gives business-registration information instead of the sari-sari store loan.
- T36: gives an unrelated cooperative story instead of explaining BMBE.
- T48: provides SEC fee amounts despite the expected decline instruction.
- V08: discusses DTI/BIR online-seller registration instead of DOLE Rule 1020.
- V12: declines the unsupported fee but gives a generic referral.
- V16: gives scholarship application instructions instead of explaining TESDA STEP.

The complete question-by-question answers, sources, expected answers, paths and response times are in `rag-service/evaluation_results.md`. The 25 IDs above are the full score-difference list.

## Scoring limitation and interpretation

`docs/scores_extractive_a.csv` contains 80 completed scores. `docs/scores_extractive_b.csv` is currently an exact copy of Scorer A, not an independent evaluation. This report presents Scorer A only. No combined two-scorer average or inter-scorer agreement is claimed. A second independent scorer is still needed to satisfy the two-scorer requirement.

Issue #57 is an evaluation task. Regressions are documented here rather than fixed; fixes should be handled in separate issues.
