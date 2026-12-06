# Hand-off (done): everyday questions with one business word are still answered

Found in a sweep after the nearest-business fix · 2026-12-03 · fixed 2026-12-06 on `try-all`

## What was wrong

Everyday questions that are not about doing business are still answered from some page when they carry one business word. Found in the browser: "what is the nearest business near me, I live in baguio" got the steps to start a business (fixed for that case in de1119c on `try-all`).

A sweep on `try-all` (9a04c36) ran 227 everyday questions through `answer_with_path()`: **78 were answered from a page**, 79 got the off-topic line and 70 a decline.

## Why

`is_off_topic()` in `rag-service/answer.py` lets one word decide:

1. **`BUSINESS_WORDS` is checked before every off-topic rule.** One "business", "permit", "license", "registration", "requirements" or "fee" keeps the question on topic, so `ALWAYS_OFF_TOPIC` and `about_doing_business()` are never reached. 39 of the 78 misses went this way.
2. **`about_doing_business()` passes any question with one vocabulary word**: food, store, shop, market, price, loan, salary, training, certificate, fire, repair, label, print. Each of these has an everyday meaning. The other 39 misses went this way.

## The misses, by group

| Group | Examples (each answered from a page) |
|---|---|
| Personal IDs and civil records | how to do sim card registration · how to register for the national id · late registration of birth certificate · requirements for PWD id · how to get a certificate of indigency |
| Personal permits and licenses | travel permit to go to sagada · do I need a permit to hike mount pulag · learner's permit requirements · permit to carry firearms · how to get a PRC license for nurses · pet license in baguio · how to get a building permit for my house |
| School, jobs, joining up | requirements for college admission · what are the requirements to become a police officer · requirements to be a call center agent · requirements for baptism |
| "business" in its everyday sense | business class ticket price to cebu · what is the best business school in the philippines · business news today · who owns the biggest business in the philippines |
| Shopping and recommendations | best bakery in baguio · best salon in baguio for haircut · best ukay ukay in baguio · where to buy groceries in baguio · open pharmacy at night in baguio |
| Personal money | how to apply for a personal loan · how to apply for a car loan · how to get a student loan · what is the stock market · how to get my pag-ibig mp2 savings |
| Everyday words | fire in baguio today · how to read a nutrition label · where can I print my documents · saan pwede magpa repair ng cellphone · how to file a complaint against my landlord |

Some answers in the sweep are right and must stay: the TESDA scholarship and course questions are about livelihood.

<details>
<summary>All 78 answered questions</summary>

business class ticket price to cebu · what is the best business school in the philippines · best business course in college · business news today · what is a business day in the bank · who owns the biggest business in the philippines · what businesses are open on christmas day · how to get a building permit for my house · travel permit to go to sagada · permit to carry firearms · learner's permit requirements · how to get a student permit for driving · do I need a permit to hike mount pulag · how to get a work permit to work in canada · fishing permit for leisure · how to get a PRC license for nurses · how to renew my professional license · how to get a fishing license · pet license in baguio · license to own a gun · how to do sim card registration · sim registration deadline · how to register my sim · how to register for the national id · how to register a birth late · late registration of birth certificate · how to register for college enrollment · how to register for a marathon in baguio · how to register my dog · how to register for gcash · how to register my motorcycle · how to register for the panagbenga parade · requirements for college admission · requirements for nbi clearance · requirements for baptism · what are the requirements to become a police officer · requirements for a senior citizen id · requirements for PWD id · requirements for a barangay id for students · requirements to be a call center agent · best ukay ukay in baguio · best pasalubong shop in baguio · where to buy groceries in baguio · open pharmacy at night in baguio · best barbershop in baguio · best salon in baguio for haircut · best bakery in baguio · best homestay in baguio · what store sells school supplies · what food is baguio famous for · what is the price of rice today · price of iphone 15 in the philippines · when is the sale at SM · how to read a nutrition label · where can I print my documents · how to file a complaint against my landlord · how to apply for a personal loan · how to apply for a car loan · how to get a student loan · best gym training in baguio · online training for call center · how to get a training certificate for first aid · how to get a certificate of indigency · how to get a barangay certificate of residency · fire in baguio today · emergency hotline in baguio · what is the stock market · how to invest in the stock market · how to get a tin number for my first job · how to get my pag-ibig mp2 savings · how to get a tesda scholarship for myself · free tesda courses online · how to get a certificate from tesda after the course · how to market myself in a job interview · where to sell old clothes · paano mag apply ng personal loan · saan pwede magpa repair ng cellphone · paano magparehistro ng sim

Borderline, to decide rather than count as misses: what is the price of rice today (DTI SRP), how to get a fishing license (fishworker's license is a livelihood), how to get a tin number for my first job, where to sell old clothes, and the three TESDA questions.
</details>

## What to change

- Add a list of everyday errands and places that is checked **before** `BUSINESS_WORDS`, the way `PERSONAL_ERRANDS` already is. Skip it when the question says the person runs or is starting a business (my store, sell, customers, employees, an agency such as DTI or the PLD, and so on), so "permit to sell food at a concert" is still answered.
- Put the everyday uses of "business" (business class, business school, business news) in `PERSONAL_ERRANDS` itself, since such a guard would let them through.
- Widen the recommendation rule in `ALWAYS_OFF_TOPIC` to shop words (bakery, salon, ukay, pasalubong, homestay, grocery, pharmacy) and to "where to buy" without a business word.

## How to check it

- Add the sweep's off-topic questions to `docs/test_questions_off_topic.txt`.
- Add a control set to `docs/test_questions_business.txt`: about 80 business questions that use the same trap words (business permit for a bakery, how to get a loan for my bakery, where can I buy official receipts for my business, can I use the PWD ID discount for my customers, how many business days to process DTI registration, and so on).
- `pytest` passes, with no question from the business files or the project's expected sets turned away.

## What was done (2026-12-06)

- `EVERYDAY_ERRANDS` in `rag-service/answer.py` holds the sweep's personal permits, IDs, school and job errands, personal money, everyday words and places to shop. `is_off_topic()` checks it right after `PERSONAL_ERRANDS`, before `BUSINESS_WORDS`, and skips it when `RUNS_A_BUSINESS` matches (business, sell, customers, employees, my store or products, starting or opening one, an agency such as DTI, BIR or FDA).
- The everyday uses of "business" (business class, school, course, news, "what is a business day", "who owns", "businesses open on") are in `PERSONAL_ERRANDS`.
- "supplier" joined `BUSINESS_VOCABULARY`, so a complaint against a supplier is answered.
- 70 of the 78 misses are in `docs/test_questions_off_topic.txt`. The eight borderline ones above are left out and still answered.
- 80 business questions with the same trap words are in `docs/test_questions_business.txt`, and none is turned away.
- `pytest`: 1573 passed.
