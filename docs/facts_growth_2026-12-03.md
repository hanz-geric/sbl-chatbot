# Growing facts.json: thin attributes and the words people use

2026-12-03. Branch `claude/grow-facts-5ae609`. No code was changed; only
`rag-service/data/facts.json`.

## Before and after

Records: 80 → 95.

| Attribute | Before | After |
|---|---|---|
| fee | 18 | 20 |
| how_to_apply | 17 | 17 |
| office | 16 | 16 |
| requirements | 12 | 12 |
| eligibility | 11 | 11 |
| processing_time | 1 | 8 |
| validity | 3 | 6 |
| penalty | 2 | 5 |

The 80 test questions (`docs/test_questions.csv` + `docs/test_questions_v5.csv`)
through `answer_with_path()`:

| Path | Before | After |
|---|---|---|
| fact | 12 | 15 |
| penalty_fact | 1 | 1 |
| passages | 60 | 56 |
| not an answer (no_match / off_topic) | 7 | 8 |

Answered from a fact: 13 of 80 (16%) → 16 of 80 (20%).

## New records

Thin attributes, each value taken from one indexed passage:

* **processing_time** — BMBE certificate (K090), Mayor's Permit / Baguio City
  (K051), La Trinidad business permit (K358), FDA Certificate of Product
  Registration (K170), DTI Trustmark (K314).
* **validity** — FDA Certificate of Product Registration (K170), DTI Trustmark
  (K314).
* **penalty** — DTI business name registration late renewal (K008), FDA License
  to Operate renewal after expiry (K169), late Pag-IBIG remittance (K375).
* **fee** — DTI Trustmark (K314).

Declines (`covered: false`), where a page shows the knowledge base has no value:

* FDA License to Operate processing_time → the FDA Citizen's Charter (K334).
* municipal business permit processing_time / Benguet → the town's own BPLO,
  since each Benguet municipality has its own code and deadlines (K055).
* health certificate for food handlers validity / Baguio City → the City Health
  Services Office; K206 says plainly that no page we could read gives it.
* FDA Certificate of Product Registration fee → the FDA; K170 says the
  E-Registration system computes the amount, so there is no figure to quote.

New entities: FDA Certificate of Product Registration, DTI Trustmark, health
certificate for food handlers.

## Aliases

Every existing entity's alias list was rewritten from the words a Baguio or
Benguet owner would type, rather than outward from the entity's own name:
inflections ("register a cooperative", "business name with DTI"), bare
acronyms where the acronym belongs to one entity only (CDA, SSS, PhilHealth,
Pag-IBIG, HDMF, OWWA, OTOP, SETUP, SLP, DILP, LTO, OPC, TESDA), misspellings
("buisness permit", "bussiness name registration") and Tagalog ("pangalan ng
negosyo", "permit sa negosyo", "kooperatiba", "clearance sa barangay",
"munisipyo business permit", "sahod", "iskolarship sa TESDA").

Acronyms deliberately **not** added, because they appear in many questions that
the entity's facts do not answer and matching them would produce a confident
wrong answer: bare `DTI` (T26–T31 ask about trade fairs, SSF, trainings and
capital), bare `BIR` (T09 asks *when* to register, T14 about closing a
business), and `SB Corp` (T32 asks the loan ceiling and interest, but the only
SB Corp fee fact is the 3% processing fee). `municipal business permit` had no
aliases at all and now has six.

No alias is shared by two entities (checked by normalising every entity name and
alias).

## Answers that changed

Five of the 80, all for the better:

* **T02** "How much does it cost to register a business name with DTI for city
  or municipal scope?" passages → fact, the exact PHP 500 + PHP 30 figure.
* **T04** "Who can register a business name with DTI?" passages → fact.
* **H05** "Where is the TESDA office in La Trinidad?" passages → fact, the
  Benguet provincial office address. Note that T42 ("TESDA training here in
  Baguio") still goes to the passages: the office fact is Benguet-scoped and
  Baguio City is a different LGU.
* **H09** "What is the CDA registration fee for a new cooperative?" passages →
  decline. The expected answer is "no amount in KB; refer to CDA", and the
  passage it used to return listed the *name reservation* fee instead.
* **V12** "How much is the FDA product registration (CPR) fee?" a bare no_match
  → a decline that names the FDA and says how the fee is computed.

Nothing else changed path or wording. `check_facts()` reports no problems,
`build_index.py` accepts every `source_id`, and `python -m pytest -q` is green
(200 passed).

## Left for later

* A validity fact for the TESDA National Certificate was added and then removed.
  T43 asks "What is a TESDA National Certificate and how long is it valid?", and
  a validity-only fact answered the second half while dropping the first; the
  passage (K110) answers both. Compound questions like this need the fact path to
  know it is only answering part, which is a code question, not a data one.
* `ATTRIBUTE_WORDS` has no Tagalog question words apart from "magkano", so
  "Saan ang tanggapan ng TESDA sa La Trinidad?" asks for no attribute and falls
  back to fee + office + requirements, returning the fee as noise. Adding
  "saan", "kailan", "gaano katagal" and the like would fix a whole class of
  Tagalog questions, but it is a change to `facts.py`.
