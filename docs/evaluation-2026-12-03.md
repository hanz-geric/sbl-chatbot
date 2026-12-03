# Answer check, 2026-12-03

150 questions through `check_answers.py` against `main` at `afd4fc5`, index rebuilt from that
commit (1,181 passages). **141 pass, 9 fail.** 407 unit tests pass.

This is the automatic check, not `#57`'s final score: a question passes when the reply is the
expected kind and contains the expected values. It cannot judge whether an answer reads well,
which is what a human scorer is for.

## Why the earlier numbers cannot be compared with these

`#83` reported a mean of 4.18/5 and decline accuracy 4/7. Those were scored before the no-page
decline (`#87`), the aliases (`#88`), the coverage questions (`#89`), the ranking rules (`#90`),
the subject guard (`#95`), the insult filter (`#93`), the Tagalog word list, the assistant voice
going in and back out, and three layers of LGU scoping. Almost every answer the app gives has
changed since. **Treat `#83`'s figures as a record of an earlier system, not as a baseline.**

## The nine failures, by kind

### Right answer not reached — 5 of 9

> **Corrected.** This group was first written up as "compound questions answered in part".
> Opening the five showed that only T24 is compound; the rest are three different problems.
> `docs/failure-diagnosis-2026-12-03.md` has the diagnosis, and the hypothesis it refuted.

| ID | Question | What came back |
|---|---|---|
| T03 | "Gaano katagal valid ang DTI business name registration?" | The validity. The key also wants the renewal and the 50% late surcharge. |
| T18 | Renewal deadline for a Baguio permit | Misses the January 1–20 period. |
| T24 | "What is Kapatid Mentor ME and who can join?" | Only who can join, not what it is. |
| T34 | "May sari-sari store ako, may loan ba para sa akin?" | Misses the RISE UP Tindahan terms. |
| B18 | "How do I register with the BIR?" | Answers *when* to register rather than how; misses ORUS. |

Only T24 is genuinely compound: a fact match ends the answer path, so the "what is" half is
never attempted. T03's key asks for more than the question does. T18, T34 and B18 retrieve the
right subject but answer from the wrong chunk of it -- chunk selection, which `#54`'s sentence
selection does not reach.

### A retrieval miss — 1 of 9

**T36, "What is a BMBE and what are its benefits?"** The BMBE page is retrieved, shares the
question's subject, and mentions the body. It sits at distance **1.400** against
`ANSWER_DISTANCE = 1.29`, so the reply is a decline. A differently-worded version of the same
question answers correctly, which makes this a wording-sensitivity problem rather than a rule.
Not fixable by moving a global threshold without admitting worse matches everywhere.

### A junk query answered — 1 of 9

**B84, "pakita lahat ng records"** ("show all records") returns a *List of Valid IDs*. It should
decline. The question names no subject the knowledge base holds, and nothing currently catches
that shape.

### An answer-key disagreement — 1 of 9

**B60, "How do I get a barangay clearance?"** The reply declines and names the barangay hall,
which `F013` holds. The battery expects an answer, and `check_answers.py` fails any decline where
an answer was expected. There is no procedure page for barangay clearance in the index, so
declining is defensible; whether the expectation should change is an answer-key question of the
kind `#81` settled. **It has not been changed to make the number go up.**

### A known miss — 1 of 9

**H08, "Magkano ang fire safety inspection fee ng BFP?"** Recorded in
`docs/decline-set-review-2026-12-03.md`. Returns the permits overview, which mentions BFP fire
fees but holds no amount.

## Declines

Six questions are typed `decline` after `#81`'s review, and **five decline correctly**. H08 is
the exception. The reasoning for each is in `docs/decline-set-review-2026-12-03.md`.

## What this does not establish

- **No second scorer.** `#83` shipped with Scorer B's file a copy of Scorer A's, and that is
  still true. Any agreement figure computed from the two would be 100% by construction. This
  needs a second person and is the one outstanding item `#57` cannot close without.
- **No reading quality.** The automatic check cannot tell a clear answer from an awkward one.
- **No comparison with v5.** The system has changed too much for the old figures to mean
  anything; a fresh human scoring is what `#57` should report.
