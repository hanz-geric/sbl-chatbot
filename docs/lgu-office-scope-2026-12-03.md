# Scoping the office line and the placeless body (2026-12-03)

`for_place()` scopes which *passages* a town's question may use (#84), and `no_page_reply()`
declines when the index has no page for the town (#87). Two places were still left unscoped
underneath both, and a third was a data defect. All three were found by asking about Benguet
towns other than La Trinidad, and all three were live on `main` at `19162e8`.

## 1. The sentence that names an office was scoped by nothing

`office_for()` maps a passage's section prefix to an office through a hard-coded table whose
`"02"` entry is `"Baguio City Permits and Licensing Division"` and whose `"13"` entry is
`"City Health Services Office"` — both Baguio's own. Every town's permit page sits under `02.x`
and every town's food-health page under `13.x`, so **all of them named Baguio's office**.

Both `no_match_for()` and `with_advisory()` call `office_for()`, so this reached declines as
well as advisories.

`office_for()` now asks `place_of()` for the passage's town and, for a town that is not Baguio
City, names that town's own office through `LOCAL_OFFICES`. Baguio's own pages are unchanged,
and a cross-town page like `02.7` (which names four towns, so `place_of()` returns None) falls
through to the general office rather than guessing one.

## 2. A placeless title over a single-LGU body

`place_of()` read the title only. `02.8`'s FAQ chunks share the title "Common questions –
business permits", which names no place, so they survived `for_place()` for every town while
their bodies answer for one city: *"Baguio's PLD has stated that online businesses must secure
a business permit"*.

`place_of()` now falls back to the body when the title names no place.

**Narrowed deliberately.** The first version applied the fallback to every section, which broke
`test_answer_applies_the_cue_bonus_when_choosing_units`: its fixture is a *nationwide* DTI
business-name passage whose body happens to name Baguio five times, and the rule scoped it to
Baguio City. That is the real risk of a body rule — losing nationwide content — so the fallback
now applies only to `LGU_SECTIONS` (`02`, `13`, `15`), the sections a city or municipality
administers itself, which are also the sections whose office is LGU-specific. A DTI, BIR or
TESDA page that mentions Baguio stays general.

## 3. `02.3`'s later bullets had lost their own heading

`K049` and `K050` are later bullets of "Documentary requirements for a new business permit **in
Baguio City (Mayor's Permit)**" — one cites the CHSO, the other a 2009 city administrative
order — but their titles carried only the first half of that heading, so `place_of()` read
Baguio-only text as placeless.

Two titles corrected. **Not** by carrying section headings onto chunks at build time, which was
the first idea and is wrong: of 116 sections only 11 disagree about their heading, only `02.3`
disagrees in a way that changes the place the title names, and several sections legitimately
hold different documents under one number (`04.2` holds both the BMBE page and the SB Corp loans
page; `04.3`, `05.3` and `09.3` are the same). A carry rule would have mislabelled those.
Guarded instead by `test_no_section_disagrees_about_the_place_its_titles_name`, which reads the
real `data/chunks.json`.

## What changed, measured

Fixes on and off, **one process on one index build**, across `test_questions.csv` (60),
`test_questions_v5.csv` (20) and `test_questions_coverage.csv` (29) — 109 questions.
**Two answers changed, both of them wrong before:**

| id | question | before | after |
| --- | --- | --- | --- |
| L03 | requirements for a new business permit in Itogon | advisory named *Baguio City Permits and Licensing Division* | names *the Itogon Business Permits and Licensing Office* |
| L05 | where to apply for a business permit in Bokod | answer included *"Baguio's PLD has stated that online businesses must secure a business permit"* | that sentence is gone |

L05 is the plainer of the two: a Baguio sentence was being served inside a Bokod answer. The
other 107 answers are byte-identical, and `pytest -q` is 442 passed.

## Two things found and left alone

- **`no_page_reply()` has no Baguio City guard.** It declines when `any(place_of(doc) == town
  for doc in all_docs)` is false. On the real index Baguio has titled pages, so it never fires
  for Baguio — but the guard is absent rather than unnecessary, and fix 2 makes more passages
  resolve to Baguio City, which widens that surface. A fresh clone with no `chroma_db` (empty
  `all_docs`, the case `test_a_fresh_clone_still_answers_from_facts` covers) would decline for
  Baguio too. Not touched here: it is #87's code, and masked today.
- **T36 is not stable across index rebuilds.** Comparing sweeps from two builds of the same
  data, T36 ("What is a BMBE and what are its benefits?") changed which office its decline
  names — SB Corporation on one build, DOLE on another, with no code change. Its top three
  candidates sit at 1.434307, 1.400 and 1.434646 and the hybrid merge does not return them
  distance-sorted, so `results[0]` among near-ties can differ per build. Compare sweeps on one
  build, or a rebuild alone will show phantom diffs.
