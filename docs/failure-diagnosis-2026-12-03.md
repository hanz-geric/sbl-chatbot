# What the nine failures actually are (2026-12-03)

Follows `docs/evaluation-2026-12-03.md`, which reported 141 of 150 against `main` at `afd4fc5`.
That file grouped five failures as "compound questions answered in part". **That grouping was
wrong.** It was made from the shape of the answer keys without opening the questions. Opened,
they are four different problems, and only one is compound.

This file records the diagnosis, and a hypothesis that was tested and refuted, so neither is
redone from scratch.

## The five, opened

### T24 — the only genuine compound failure

"What is Kapatid Mentor ME and who can join?" asks two things. `attributes_asked()` finds
`eligibility`, the facts hold an eligibility record for `DTI Kapatid Mentor ME`, and
`answer_with_path()` returns it. The passages are never consulted, so the "what is" half cannot
be answered however good the passage is.

The mechanism is specific: **a fact match ends the answer path.** That is right when the question
asks only for that attribute, and wrong when the question also asks something only a passage can
answer.

### T03 — the key asks for more than the question does

"Gaano katagal valid ang DTI business name registration?" asks how long the registration is
valid. The app answers "Valid for 5 years from the date of registration", from the fact.

The key is "5 years; renew after; 50% surcharge for late renewal", so the check fails for want of
the surcharge — which the question never asked about. This is the same class of problem `#81`
settled for the decline set: the key, not the app. It is recorded here rather than changed,
because changing a key to make a number go up is what `#83` did and what this project has been
careful about since.

### T18, T34, B18 — right subject, wrong chunk

| ID | Question | Where the answer actually is |
|---|---|---|
| T18 | Renewal deadline for a Baguio permit | `Baguio eBPLS > Renewal` ranks **first** in vector search; the answer came from `Documentary requirements for a new business permit`. |
| T34 | "May sari-sari store ako, may loan ba para sa akin?" | `RISE UP TINDAHAN` ranks **second** in vector search; the answer came from a trifold brochure whose title is `UPDATED as of 23Jun2026_ANYO (Trifold Brochure (EU))`. |
| B18 | "How do I register with the BIR?" | Four pages mention ORUS; the answer came from a FAQ about *when* to register rather than how. |

These are not compound questions. The subject is retrieved. The values the key wants sit in a
sibling chunk of the same page, and the answer is built from the passages that best match the
whole question rather than from the chunk that holds what was asked for.

## The hypothesis that was tested and refuted

Because the right page ranked first under vector search and not after fusion, the obvious
suspect was the hybrid RRF fusion demoting it. `docs/evaluation_extractive.md` supports the
suspicion: vector-only scored 39/53 on hit@1 against hybrid's 38/53.

The whole 150-question battery was run with retrieval replaced by vector-only:

| Retrieval | Battery |
|---|---:|
| hybrid (current) | **141** of 150 |
| vector-only | 140 of 150 |

Vector-only fixes H08 and breaks B38 and T10. **It does not fix T18, T34 or B18** — the three it
was supposed to explain. So fusion is not the cause, the 39/53-vs-38/53 difference is noise on
53 questions, and swapping to vector-only is not an improvement.

This is worth having written down: it is the first change anyone would reach for, and it does
not work.

## What follows

- **T24's mechanism is narrow and worth fixing on its own.** A fact answer that does not cover
  everything the question asked should not end the answer path.
- **The larger pattern is chunk selection, not sentence selection.** `#54` improved which
  sentences of a chosen passage are shown. These three failures are about choosing the wrong
  chunk of the right page, which no amount of sentence selection reaches.
- **T03 belongs with `#81`'s work**, as an answer-key decision rather than a defect.
- The brochure chunks that crowded T34's candidates (`UPDATED as of 23Jun2026_ANYO (Trifold
  Brochure (EU))`, `draft brochure_KAYA`) are the same family `#71` cleaned: titles that say
  nothing, content that is a leaflet. Worth a pass of its own.
