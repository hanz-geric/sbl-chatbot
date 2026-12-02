# Test run findings, 2026-12-02

32 questions written fresh (not from `docs/testset.json`) and run against the finished app on
`finish-app-check`: 23 good, 6 partial, 3 wrong, all under half a second, nothing invented.
Declines were 6 of 6 and no answer mixed one LGU's facts into another's question.

The full transcript and the graded report are not in the repository; this file records what
the run found and what was done about it, so the branch carries its own evidence.

## Fixed

### 1. A numbered procedure lost a step
"Paano mag-register ng business name sa DTI?" returned steps 1, 2, 4, 5. Step 3 — "Write down
the Reference Code; it is used for all BNRS transactions" — is in the passage and was missing
from the answer: the passage splits into six units and `MAX_UNITS = 5` keeps five, so the
scorer dropped a middle step. A user following the answer would skip the code BNRS needs for
every later transaction.

`NUMBERED_RUN` in `answer.py` now keeps a line holding both "1." and "2." whole, the same way
a table and a question with its answer are kept whole. Ordinary prose still splits.

### 2. An existing SEC fee fact could not be reached
"Magkano ang SEC registration fee para sa corporation?" returned a DA agriculture brochure,
and **the English phrasing failed too**. `facts.json` has the fee ("1/5 of 1% of authorized
capital stock"), but the aliases for `SEC stock corporation` were `SEC corporation`, `stock
corporation` and `corporation registration`, so "SEC registration" matched nothing. Added
`SEC registration` as an alias; both phrasings now answer from the fact.

**Worth a wider pass:** aliases were written from the entity's name outward, not from how
people ask. Other entities may have the same gap.

### 3. The yes/no guard was English only
"Kailangan ko ba ng business permit sa Baguio?" is a yes/no question and was answered with the
office and requirements facts instead of the passage that says yes. Tagalog marks a yes/no
question with the particle "ba", but uses it in content questions too ("Magkano **ba** ang
fee?"), so `TAGALOG_PARTICLE` only sends a question to the passages when no Tagalog question
word (`magkano`, `saan`, `kailan`, `paano`, `ano`, `sino`, `bakit`, `ilan`) is present.

## Left alone, with reasons

### 4. An SSS employer question returns household-employer instructions
"Do I have to register my employees with SSS?" answers with "Register to My.SSS as a Household
Employer" — the wrong category for a business with staff. This is passage quality, not a rule:
the household-employer page scores well because it is about employer registration. Fixing it
means either a better SSS employer passage in the knowledge base or question-type cues that
know "employees" is not "household". Both are judgement calls for the team rather than a
one-line change.

### 5. "dti fee" returns the DTI Trustmark fee
A two-word query gets the Trustmark fee (₱130) rather than business name registration. The
answer is not wrong for what was asked — it is a DTI fee — but it is not what someone typing
"dti fee" almost certainly wants. Fixing it means preferring the primary entity for a terse
query, which is a design decision about ranking, not a defect to patch.

## Also observed, not defects
- "How do I register with the BIR?" answers *when* to register rather than how.
- "What loans can I get from SB Corp?" gives a general FAQ rather than the loan products.
- "...fee and where do I apply?" answers only the fee.

These are the same shape: the answer comes from one passage that covers part of the question.
They are what #54's sentence selection exists to improve and what #57 should measure.
