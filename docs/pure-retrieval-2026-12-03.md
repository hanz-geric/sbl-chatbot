# Strict retrieval: dropping our own wording, 2026-12-03

The instruction was that the assistant must not synthesise, and must not fill templates either:
the output is what the knowledge base holds. "Pure RAG only", as the instructor put it.

This file records what changed, what was deliberately kept, and the two pre-existing defects
the work uncovered, so the branch carries its own evidence.

## The starting position

There was never a generative model, so nothing was being synthesised. What the code did add
was wording of its own in three places, and that is what came out.

## What changed

### 1. Fact answers are the value, not a sentence we wrote

`facts.py` filled a frame per attribute — `"Fee for {entity}: {value}."` — which put a sentence
in the answer that no source wrote, and appended a full stop the value did not have. A fact now
renders as a label built from the record's own `entity` and `attribute` fields, then the value
exactly as `facts.json` holds it.

    Fee — DTI business name registration:
    PHP 500 (city/municipality scope) plus PHP 30 documentary stamp tax; PHP 200 barangay...

Facts are separated by a blank line, since each now spans two lines. The template's
`white-space: pre-line` already carried that; it was checked in the browser, not assumed.

### 2. The checklist no longer makes a claim of its own

Every value in `guide.py` already came from `facts.json`, with one exception: a Benguet town
with no permit facts got the hard-coded step name "Business permit from your municipal hall",
declining with "Please ask the municipal hall of the town where the business is". Both assert
where the permit comes from, and no source says so.

That guidance now lives in the knowledge base as **F080** — an uncovered record (#80) for the
municipal business permit, scope Benguet, naming the municipal hall as where to ask. The guide
looks it up like any other step, so the special case is gone and the pointer is hand-checked
and dated instead of hard-coded.

F080 has no aliases, so it answers only when its own name is said and leaves "business permit"
to the Mayor's Permit facts. The 80 test questions came back byte-identical.

## What was kept, and why it is not a violation

- **The uncovered-fact decline** (#80). Its `value` holds *where to ask*, not the answer, so
  bare it would reply to a fee question with an office name. It is a decline, not a template.
- **Structure.** The checklist still decides which steps exist and their order, and labels them
  with headings. That is scaffolding, not content; `guide.py`'s docstring now says so.
- **Attribute display names.** `how_to_apply` shows as "Steps to apply". This is a display name
  for a data field, not authored prose — the one judgement call in the change, and the place an
  examiner is most likely to push.

Worth knowing if asked: "pure RAG" strictly means retrieval-augmented *generation*. What this
app does is **extractive retrieval** — hybrid dense + BM25 with RRF fusion, then a verbatim
passage or a hand-checked fact. That is more conservative than either reading of the term, and
it is the more precise phrase to use.

## Two defects this uncovered

Both are the same bug in two layers, and neither was caused by the above: Baguio City and each
Benguet municipality are separate LGUs, and answering one from another's page is the mistake
the #60 scope rule exists to prevent.

### 3. Only four places were recognised by name

`PLACE_WORDS` knew `baguio`, `la trinidad`, `benguet` and `cordillera`. A question naming any
other town in the province matched no place and fell back to Baguio City:

> "Where is the business permit office in Itogon?" → Permits and Licensing, **Baguio City Hall**

`PLACE_WORDS` now holds a list of words per place, with Benguet naming its municipalities.
Itogon now reaches an actual Itogon passage.

### 4. The passages had no scope rule at all

Fixing the above closed the fact path only. A question about Mankayan correctly declined on the
facts, then retrieval served a Baguio page anyway — the wrong-LGU answer arriving by the other
route.

`for_place()` in `answer.py` now drops a passage tied to a town the question does not allow.
The rule had to be narrower than it first appears, and **classifying all 1,247 chunks before
writing it is what caught why**: 28 chunks name Baguio in their titles, 26 distinct titles,
and 12 of those are regional — "BIR offices in Baguio City and Benguet", "Minimum wage in
Baguio City and Benguet", "SSS branches in Baguio City and La Trinidad". Those are the contact
directories and wage tables a Benguet owner needs most, and a naive "drop Baguio pages" rule
would have stripped almost half the set from every Benguet answer — worse than the bug being
fixed. (The commit message for this change says "30 titles, most"; these counted figures are
the right ones.)

So a passage belongs to one town only when its title names that town **and no other place**.
Naming the province allows any of its towns but never Baguio City, which is its own LGU. A
question naming no place is unchanged.

Mankayan now keeps 2 of 5 passages and answers from the LGU-neutral permits overview, which
tells the reader that fees and requirements differ between LGUs — honest about what it cannot
pin down, rather than confidently wrong.

## A note on verifying this

The 80-question diff came back byte-identical for changes 2, 3 and 4. That is expected, not
reassuring: none of those questions names a Benguet town outside La Trinidad. A silent no-op
diff has given a false all-clear twice on this project, so each change was confirmed by probing
the behaviour directly and logging what the filter drops per question, and by running the app
and looking at it.

## Left for later, deliberately

- **`EMPLOYER` in `guide.py:31` is dead** — defined, never referenced by `checklist()`.
- **`fill_frame()` no longer fills a frame.** The name should follow the behaviour.
- **Terse queries and alias coverage.** Findings 2 and 5 of 2026-12-02 still stand; aliases were
  written from the entity's name outward, not from how people ask.
- **Scope only reaches as far as the titles.** `for_place()` reads a passage's town from its
  title. A page whose body is about one LGU but whose title names none is still neutral.

## Afterword: the voice that came back

Later the same day, #100 added `assistant_voice.speak()`, which put a fixed opening line around every answer — "Here's the fee — DTI business name registration:" — replacing, on the fact path, the data-only label described above. It could not invent a value: the openings were a fixed list chosen by keyword, and the answer beneath was untouched.

It was removed again, because it was our wording in the reader's answer, which is the thing this document records a decision to stop doing. Nothing else from #100 was reverted.

Worth keeping in mind for whoever proposes it next: the argument for it is a good one, and the answers do read better with it. The reason it loses is not that it is wrong but that the project is held to a stricter rule than it needs to be — "pure RAG only". Decide that rule first, then the voice follows from it.
