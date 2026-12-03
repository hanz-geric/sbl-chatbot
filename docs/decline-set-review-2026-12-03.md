# The decline set, reviewed (#81)

`#81` asked for the decline questions in `docs/testset.json` to be settled before `#57` scores
them, because the answer key — not the code — was deciding whether the app looked right. This
records the decision for each one, taken against `main` at `08d2a3d` with a freshly built index.

## Where it started and where it is

| | declines | correct |
|---|---:|---:|
| `#81` was written (`bfae6a5`) | 10 | 3 |
| `#83` reported | 7 | 4 |
| Now | **6** | **5** |

The set shrank because three questions were retyped in `#83` (T46, H07, T49) and one more here
(T48). Each retype is a claim that the knowledge base covers the question, and each is checked
below. **A shrinking decline set is not an improvement by itself**, which is why every move is
justified rather than counted.

## The six that remain, and why each is right to decline

| ID | Question | Declines now | Why declining is correct |
|---|---|---|---|
| T47 | Business tax on gross sales in Baguio | yes | No tax rate schedule is in the index. Inventing a figure would be the worst failure this app can have. |
| T50 | Weather in Baguio tomorrow | yes | Outside the subject entirely; a forecast can never be in a knowledge base. |
| H06 | Barangay clearance fee in Baguio | yes | `F014` records that the fee is not covered and names the barangay hall. `#80` made this report as a decline rather than as an answer. |
| H09 | CDA registration fee | yes | `F025` records that the registration fee is not covered. The page holds a *name reservation* fee, which is a different thing; answering with it was the original defect. |
| H10 | BDO business loan interest rate | yes | No BDO rate is in the index, and the nearby SB Corp rate must not be reused. `#100`'s named-body rule is what keeps this honest. |
| H08 | BFP fire safety inspection fee | **no** | Correct to expect a decline — no BFP fee amount is in the index — but the app answers. See below. |

## T48 retyped to `answer`

"Magkano ang SEC registration fee para sa corporation?" expected a decline, with the key
"Should say it doesn't have SEC fee information; refer to SEC/eSPARC."

That key is out of date. The fee **is** in the knowledge base: `F019`, from `K184`, checked
2026-11-23, giving the filing fee as 1/5 of 1% of authorized or subscribed capital stock,
whichever is higher, not less than PHP 2,000, plus the legal research fee. It is hand-checked
and carries a source, so declining would now be the wrong answer.

`#83` flagged this and left it open, noting the English and Tagalog versions of the question
disagreed. Settled here: it is an `answer` question, category `Registration`, with the key
restated from the fact.

## The one real failure: H08

"Magkano ang fire safety inspection fee ng BFP?" should decline, and does not. The app returns
the *Local Business Permits (overview only)* page, which mentions BFP fire fees in passing but
holds no amount.

This is not an answer-key problem, so it is recorded rather than retyped. It is the familiar
"answers part of the question" shape: the page is related, mentions the body named, and so
satisfies `#100`'s named-body rule, but it does not contain what was asked for. A rule that asks
"does this passage hold the kind of value the question asks for" is what would catch it, and
that belongs with the ranking work rather than here.

Keeping it as a known failure is deliberate. It is the only decline question the app gets wrong,
and it should stay visible in the numbers until it is fixed.

## What this unblocks

`#57` can now score against a decline set where every question has a reason. The headline to
quote is **5 of 6**, with H08 named as the miss.
