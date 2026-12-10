# SBL Assistant: System Context

Everything needed to build the whole system. Give this file to your AI agent together with #1 and your task issue (https://github.com/hanz-geric/sbl-chatbot/issues). If this file and an issue disagree, the issue wins; ask in the issue.

This is our **Small Business and Livelihood Development Knowledge Assistant** project. It uses verified fact records for supported penalty questions and hybrid retrieval (vector search + BM25 keyword search) for other questions. Answers are extractive; it does not use an answer-generating model, an agent, or web search.

---

## 1. What we are building

The **Small Business and Livelihood Development Knowledge Assistant** (University of Baguio group project) answers small business and livelihood questions for **Baguio City and Benguet**: DTI business name registration, Baguio City business permits (Mayor's Permit, eBPLS), BIR, livelihood and loan programs (DOLE DILP, SB Corp, DSWD, TESDA, Negosyo Centers).

The system follows this path:

1. Accept the user's question.
2. Check for a matching scoped penalty fact when the question matches its subject or alias, penalty intent, and applicable location.
3. If no fact matches, search the local knowledge base using hybrid retrieval: vector similarity search with Chroma and BM25 keyword search.
4. Combine the search rankings and return up to five passages.
5. Apply the answer cutoff and return a matching passage, a no-match reply, or an off-topic reply.

The public answer function is `answer(question)` in `answer.py`. It returns `(text, sources, kind)`. Sources come from the fact's source passage or retrieved knowledge-base passages, not generated text.

### Ground rules of the product

- **Questions and answers are English only.**
- Answers come directly from retrieved knowledge-base passages. The system does not generate or rewrite answers using an LLM.
- Sources come from retrieved passages, never from generated text.
- The system must not invent numbers (fees, rates, ages, dates), offices or approvals.
- Greetings, small talk and questions with no sufficiently close passage receive the no-results reply.
- Everything runs locally on one laptop. No Ollama service, Tavily API key, or internet search is required at runtime.

---

## 2. Architecture

```text
Browser  http://127.0.0.1:5000/
   |
   | POST /ask
   v
Flask    app.py
   |      Validates question and saves user message
   |
   | answer(question)
   v
Answer   answer.py
   |
   | retrieval.search(question)
   v
Retrieval  retrieval.py
   |        Chroma vector similarity search
   |        BM25 keyword search
   |        Reciprocal rank fusion
   |        Returns up to five passages
   v
Knowledge base
   |        data/chunks.json
   |        data/scraped_chunks.json
   |        Chroma collection: knowledge_base
   v
Answer   Best sentences of the top three passages
          Passages cleaned by clean.clean_context(), units scored with MiniLM
   |
   v
Flask    Returns plain-text answer and sources
          Saves bot response and response time
   |
   v
Browser  Displays answer, sources, and chat history
```

### Request flow

1. The browser stores owner identity in cookie `sid` and the current conversation id in cookie `chat`.
2. A sidebar lists this browser's conversations, newest first (`GET /chats` returns the rendered list, which `chat_list.html` escapes). `POST /chats/new` creates a fresh conversation id; `POST /chats/<id>/open` switches `chat` to a conversation owned by the current `sid` (404 otherwise); `POST /chats/<id>/delete` deletes one owned conversation and starts a new chat if it was the open one; `POST /chats/delete` deletes the open conversation (header button). Under 600px the sidebar slides over the chat from the ☰ button.
3. The browser sends the question to `POST /ask`.
4. `app.py` validates the input and creates the conversation row on the first question.
5. `app.py` saves the user message under the current conversation id and calls `answer(question)`.
6. `answer()` first declines an insult or profanity (`is_insult()`, Tagalog, English and Taglish, whole words): it returns the off-topic line, `kind="off_topic"`, no sources, before any fact or passage is looked at. Then it checks whether the question matches a scoped penalty fact's subject or alias; if one does, it returns that fact's value with the source passage.
7. Otherwise it calls retrieval, which combines Chroma vector similarity results and BM25 keyword results using reciprocal rank fusion, returning up to five passages.
8. The topic checks run next: business wording keeps a question on topic, `ALWAYS_OFF_TOPIC` phrases give `off_topic` whatever the distance, and the remaining keywords apply only above `OFF_TOPIC_DISTANCE`.
9. If the question is not off-topic, `facts.fact_answer()` tries the facts (#60): it finds the entity and attribute named in the question and fills a fixed sentence frame with the value from `facts.json`, with the fact's source passage and `checked` date. If it returns `None`, the passages answer as below.
10. `for_place()` has already left out passages tied to a different town than the question names (#84; a passage belongs to one town only when its title names that town and no other place, so "BIR offices in Baguio City and Benguet" and "DOLE Baguio–Benguet Field Office" stay for every town). `for_category()` then leaves out a passage from a sibling category (#90): a household-employer or kasambahay page is not used for a question about employees or staff that does not name a household. `no_page_reply()` then declines (#87) when the question names one town the index has no page for **and** asks about something a town administers (`TOWN_SUBJECT`: permits, Mayor's Permit, business tax, sanitary permit, barangay clearance, public market) or the search's best passage belongs to another town. The reply is `no_match` with no sources and an empty path, and names that town's municipal hall, read from the uncovered "municipal business permit" office fact (F080). A question about the BIR, DOLE, DTI, SSS or a wage order is not declined. A passage beyond `ANSWER_DISTANCE`, a `08.3` not-covered passage, or no passage at all gives a no-match reply that names an office; otherwise `combine_best_units` builds the answer from the top three passages (see §7, Answer function), with the sources of the passages it used and kind `answer`.
11. Flask returns a plain-text response, saves the bot message, saves sources only when kind is `answer`, and records the response time.
12. The browser displays the response and reloads messages for the current conversation from `/messages`.

### Guided "Start a business" checklist (#62)

A **Start a business** button on the welcome screen asks three questions as buttons in the chat, one at a time: the business type (sole proprietorship / one person corporation or corporation / cooperative), whether it sells food or drinks, and the location (Baguio City / La Trinidad / another Benguet town). `POST /guide` takes the three choices and answers with a numbered checklist, saved as a bot message like any other answer.

`guide.py` holds the rules in one table at the top of the file, so the team can check them against the knowledge base. The order is registry (DTI, SEC or CDA), then barangay clearance, then the business permit for the chosen location, then BIR registration, and the FDA licence when it sells food. Each step shows that entity's `fee`, `office` and `requirements` facts, filled with #60's frames, and #60's scope rule applies: a town that is not Baguio never sees a Baguio City fact. A step with no facts for the place names the office to ask instead. Sources are every fact's source passage, listed once, with its `checked` date.

There is no agent, router model, answer-generation model, streaming loop, or web-search tool. The application does not call Ollama or Tavily.
**No wording of ours around an answer.** `app.py` passes an answer to the reader exactly as `answer_with_path()` gives it. An opening line in the assistant's voice ("Here's the fee — ...") was added and then removed: it was a fixed sentence and could not invent a value, but it was still our wording in the reader's answer, and on the fact path it replaced the label built from the record's own `entity` and `attribute` fields. See `docs/pure-retrieval-2026-12-03.md`.

`answer()` labels a result as `answer`, `no_match`, or `off_topic`; only `answer` results save sources. An `answer` result also carries up to `MAX_RELATED = 2` **related sources** (#56): passages the search found that the answer did not use, marked `related` in the saved JSON and shown with a "Related" badge, each with its URL when it has one. Every source carries the passage's last-checked date when it has one, normalised to `YYYY-MM-DD` by `iso_date()` so a fact's date and a passage's date read the same. A question with a time word (`TIME_WORDS`: latest, new, recent, this year, current, deadline, schedule, announcement, update, upcoming) gets one fixed line after the answer naming the office's current advisory, from `office_for()`, which is also what a no-match reply names.

---

## 3. Environment

| Item | Value |
|---|---|
| OS | Windows (team laptops) |
| Python | 3.11, venv in `rag-service/.venv` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` through `HuggingFaceEmbeddings` |
| Vector store | Chroma, folder `rag-service/chroma_db/`, collection `knowledge_base` |
| Retrieval | Hybrid retrieval: Chroma vector similarity search + BM25 keyword search, combined using reciprocal rank fusion |
| Answering | Scoped penalty facts or the first retrieved passage; no LLM generation |
| Chat history | SQLite file `rag-service/chat.db`, created by `app.py` |
| Site URL | http://127.0.0.1:5000/ |

No XAMPP, PHP, MySQL, Ollama service, Tavily API key, or live web search is required at runtime.

### `rag-service/requirements.txt`

```text
langchain==1.5.2
langchain-huggingface==1.2.3
sentence-transformers==6.3.0
langchain-chroma==1.1.0
flask==3.1.3
pytest==9.1.1
pypdf==7.1.1
```

- `sentence-transformers` is needed by `HuggingFaceEmbeddings`.
- `pytest` is used to run the unit tests.
- `pypdf` supports reading official PDF sources during knowledge-base preparation.
- `chromadb`, `langchain-core`, `httpx`, and `torch` are installed as dependencies of the listed packages.

### Setup (per member)

Run these commands in Command Prompt from the `rag-service` directory:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe build_index.py
```

The embedding model is downloaded on first use. An internet connection is needed for the initial model download and knowledge-base preparation.

### Running

1. Open Command Prompt in the `rag-service` directory.
2. Run:

```cmd
.venv\Scripts\python.exe app.py
```

3. Open the address the app prints, normally http://127.0.0.1:5000/. If Windows has reserved port 5000, the app says so and uses the first free port of 5055, 8000 and 8080 instead.

### Running tests

```cmd
.venv\Scripts\python.exe -m pytest -v
```

---

## 4. Repository layout (final)

```text
sbl-chatbot/
├─ SYSTEM_CONTEXT.md
├─ docs/
│  ├─ design.pdf
│  ├─ test_questions.csv
│  ├─ test_questions_coverage.csv
│  ├─ QUESTION_SETS.md
│  ├─ testset.json
│  ├─ evaluation_retrieval.md
│  ├─ evaluation_retrieval_results.md
│  ├─ score_sheet.xlsx
│  └─ handoffs/
│     ├─ 49.md
│     ├─ 51.md
│     ├─ 52.md
│     └─ 58.md
└─ rag-service/
   ├─ .gitignore
   ├─ requirements.txt
   ├─ data/
   │  ├─ chunks.json
   │  ├─ scraped_chunks.json
   │  └─ facts.json
   ├─ scrape.py
   ├─ crawl.py
   ├─ build_index.py
   ├─ facts.py
   ├─ retrieval.py
   ├─ answer.py
   ├─ replies.py
   ├─ search.py
   ├─ ask.py
   ├─ app.py
   ├─ evaluate.py
   ├─ evaluate_retrieval.py
   ├─ test_answer.py
   ├─ test_app.py
   ├─ test_evaluate_retrieval.py
   ├─ test_facts.py
   ├─ test_retrieval.py
   ├─ test_no_llm.py
   ├─ test_scrape.py
   ├─ templates/
   │  ├─ index.html
   │  ├─ chat_list.html
   │  └─ messages.html
   └─ evaluation_results.md
```

The old agent, router, answer model, web search, model comparison and prompt-injection test files were deleted in #49; they are in the git history before that merge.

Never commit `.venv/`, `__pycache__/`, `.pytest_cache/`, `chroma_db/`, `chat.db`, `crawl_cache/`, or any API key.

The Chroma index is generated locally from `data/chunks.json` and `data/scraped_chunks.json`. It is not committed to the repository.

---

## 5. Coding conventions (strict)

### General

- Touch only the files your issue names. Build exactly what is specified: no extra features, helpers, classes, config files, logging, retries, or error handling for cases not listed.
- Exact names, constants, strings, printed output, and JSON keys as given.
- No new dependencies unless the issue requires them.
- Unclear? Ask in the issue. Do not invent a different design.

### Python

- 4 spaces, **double quotes**, f-strings.
- Imports in three groups (standard library / third-party / our files), with a blank line between groups.
- `BASE = Path(__file__).parent`; open files with `encoding="utf-8"`.
- Settings as UPPER_CASE module constants at the top.
- Plain `snake_case` functions. **No classes.**
- **No type hints and no docstrings.**
- No `typing`, `dataclass`, `argparse`, or `logging`.
- Shared resources should be initialized once and reused where appropriate.
- Scripts run at the top level; only `app.py` has `if __name__ == "__main__":`.

### HTML / JavaScript / CSS (`templates/`)

- 4 spaces. One `<style>` block in `<head>` of `index.html`, one `<script>` block at the bottom. No libraries, frameworks, or separate `.js`/`.css` files.
- Jinja: `{% for %}`, `{% if %}`, `{{ }}`, `{% include %}`. Jinja escapes `{{ }}` automatically; never use `|safe`.
- JS: `function name(){`, `const`/`let` (never `var`), `==`/`!=`, `fetch(...).then(...).catch(...)` (no async/await), `document.getElementById`. Text built in JS goes through `escapeHtml()`.

---

## 6. Knowledge base

### Hand-checked passages: `rag-service/data/chunks.json`

The hand-checked knowledge base contains 301 passages. IDs include `K001`–`K197`, `K200`–`K230`, and `K300`–`K378`. Some IDs are unused, and the IDs are not necessarily in file order.

These passages were prepared from official government pages and manually reviewed sources.

Important sections include:

- DTI business name registration.
- Baguio City business permits.
- BIR tax registration.
- Agricultural loans and livelihood programs.
- OFW programs.
- DOST SETUP.
- Hiring employees and employer obligations.
- Customer discounts.
- Tourism and food businesses.
- Online selling.
- Closing a business.
- Transport livelihoods.
- Contact directory.
- Business-type checklists.
- Local permit information for selected Benguet municipalities.

### Extracted passages: `rag-service/data/scraped_chunks.json`

The source extracted file contains 1,114 passages. IDs begin with `S`, such as `S00001`. The build leaves out news/story, advisory and other-region passages, so the indexed extracted count is 1,098.

These passages are generated by `crawl.py` from approved source pages and documents. They are not manually edited.

Each extracted passage includes fields such as:

- `id`
- `section`
- `title`
- `text`
- `url`
- `agency`

The text includes its source URL and checked date, along with an extraction status where available.

The crawler:

- Reads the configured `SEEDS` list.
- Obeys `robots.txt`.
- Waits between requests.
- Limits the number of pages processed per site.
- Reads selected linked PDFs and configured PDF sources.
- Filters pages and passages for relevance.
- Removes duplicate passages.
- Saves the extracted passages to `data/scraped_chunks.json`.

Run the crawler with:

```cmd
.venv\Scripts\python.exe crawl.py
```

The crawler uses `crawl_cache/`. Delete that cache only when a fresh download is intended.

After crawling, rebuild the index:

```cmd
.venv\Scripts\python.exe build_index.py
```

Some government websites block automated crawling. Information from those sites may be manually reviewed and added to `chunks.json`.

### Chunk format

A hand-checked chunk has this general structure:

```json
{
    "id": "K004",
    "section": "01.2 DTI Business Name Registration",
    "title": "01.2 DTI Business Name Registration > Who can register",
    "text": "..."
}
```

- `title` starts with a section number.
- `text` may contain status labels such as `(Status: VERIFIED)` or `(Status: FOR VALIDATION, INTERVIEW-DERIVED)`.
- `text` may contain cross-references such as `See 01.6` or `(see 02.3)`.
- Some passages explain that a topic is not covered and identify an office to contact.

### Status of a chunk

The status is the content of the last `(Status: ...)` label in the passage. If no status label exists, the status is an empty string. `build_index.py` reads it from the raw passage before cleaning removes the label:

```python
found = re.findall(r"\(Status:\s*([^)]+)\)", text, re.IGNORECASE)
return found[-1].strip() if found else ""
```

### Cleaning and leave-out rules at build time (#50)

Passages are shown to users as written, so the index stores them already cleaned instead of cleaning them at question time. `clean.py` holds the one `clean_context()` used by both the build and `answer.py`; it strips `(Status: ...)` labels, `(VERIFIED)`-style validation tags, `see 01.4`-style cross-references, leading section numbers, lines that are only a cross-reference, and layout left by the extractor. `build_index.py` stores the cleaned text as the passage's `page_content`, with the title on the first line; status, section, URL and last-checked date stay in metadata.

`prepare_chunks()` decides what is indexed:

- **Flagged passages.** Passages under 120 characters after cleaning (`MIN_PASSAGE_LENGTH`) are reported by id so #51 can rewrite them. They are still indexed, because a short passage still answers a question. Only a passage that cleaning leaves empty is kept out.
- **Stories are left out.** Extracted passages whose title matches `STORY_TITLE_RULES` (success story, "farmer thrives", "from X to Y", "keeping a legacy"), or whose text carries at least two of `STORY_TEXT_RULES` (`she/he/they says|shares|explains`, personal journey, source of inspiration, inspiring story), are not indexed. The count per agency is printed.
- **Agency notices are left out.** An extracted passage whose title begins with `ADVISORY`, `ANNOUNCEMENT` or `NOTICE` **and** whose text says a service is briefly unavailable (`NOTICE_TITLE_RULES` + `NOTICE_TEXT_RULES`) is not indexed: it answers no question and goes stale (#51). The title alone is not enough — TESDA posts course requirements under "ANNOUNCEMENT", and those stay. Notices are counted with the stories.
- **Page furniture is left out.** An extracted passage carrying crawler navigation text (`CHROME_RULES`: "Search (Combination + S)", "Menu GOVPH" and the like), titled only with a month name (`MONTH_TITLE`), or made of two or more "Read More" teasers with a press dateline, is not indexed (#71). A product index with "Read More" links but no dateline, such as the SSS loans page, is kept.
- **Press releases from elsewhere are left out.** An extracted passage with a `Posted on <date>` dateline that does not mention CAR, Cordillera, Baguio or Benguet is news about another province. Every chunk sharing a dropped article's title goes with it, because the crawler splits an article across passages and only one chunk carries the dateline. The counts are printed separately from the stories.
- **Undated news posts from elsewhere are left out too** (#71, second rule, `news_post_titles()`). A news post with no dateline is recognised by where it lives: its web address is its own headline (most of the address's words are in the title) or it is in ATI's `/content/features/` or `/content/article/` section, and its title has no "Topic > Page" sections; PDFs and uploads are documents, not posts. Like a dated release, it is left out, with every chunk of the article, only when the whole article never mentions CAR, Cordillera, Baguio or Benguet. On the 2026-12-03 data this leaves out 66 more passages (34 DA/ACPC/ATI articles from Bicol, Pangasinan, Quezon, Negros, Palawan, Cavite, Nueva Ecija and Mindoro), no hand-checked passage, and no section any `testset.json` question expects; the index goes from 1,247 to 1,181 passages. They are counted with the press releases.
- **Leaflets whose titles are file names are left out** (#109, `is_leaflet()`). An extracted PDF whose title is its file name rather than a heading — an underscore, a date stamp such as `23Jun2026` or `09072026`, a leading `draft` or `UPDATED as of`, the words brochure, trifold, leaflet, flyer or pamphlet, or a file extension — is left out, because its text is leaflet fragments that crowd out real pages. A title with "Topic > Page" sections, a web page, and every hand-checked passage are kept. On the 2026-12-03 data this leaves out 59 chunks from 11 documents (DA 8, DBP 40, BIR 8, CDA 3), none of them cited by a fact; the index goes from 1,181 to 1,122. They are reported as "Leaflet exclusions by agency".
- **Other-region passages are left out.** Extracted passages that name another region (`OTHER_REGION_RULES`: NCR, Region I–XIII, CALABARZON, BARMM and the rest) without mentioning CAR, Cordillera, Baguio or Benguet, and without nationwide wording, are not indexed when the text also reads as region-specific (a regional wage order, or an event held at another regional office). The count per agency is printed.
- **Last-checked dates.** A `(checked <date>)` note in the passage becomes `last_checked` in metadata, for sources (#56) and for conflicts.
- **Conflicting amounts are reported.** Passages from the same agency with very similar titles and text but different PHP amounts or percentages are listed with their ids, dates and values, for the team to resolve.

Hand-checked and extracted passages are one knowledge base. Which passages may be shown is decided by these checks, not by whether a person or the crawler wrote the passage.

The build ends with a line like:

```
Done. The collection has 1399 passages (301 hand-checked + 1098 extracted; 15 stories and 1 other-region passages left out, 0 passages flagged, 0 conflicts).
```

### Facts: `rag-service/data/facts.json`

Exact values (fees, requirements, offices, and penalties) are stored as **facts**, not as answers to particular questions (#58). Each fact is a record that points back to the passage it came from:

```json
{
    "id": "F001",
    "entity": "DTI business name registration",
    "aliases": ["DTI business name", "business name registration", "BNRS"],
    "attribute": "fee",
    "value": "PHP 500 (city/municipality scope) plus PHP 30 documentary stamp tax; ...",
    "scope": "nationwide",
    "source_id": "K005",
    "checked": "2026-11-29"
}
```

- `attribute` is one of `fee`, `requirements`, `office`, `eligibility`, `validity`, `processing_time`, `penalty`, `how_to_apply`.
- `value` is a string, or a list of strings for `requirements`.
- `scope` is one of `nationwide`, `Baguio City`, `La Trinidad`, `Benguet`, `CAR`.
- `aliases` are other names for the thing itself, never ways of asking a question.
- `covered` is optional and `true` by default. `covered: false` records that the knowledge base does **not** have this value; `value` then holds **where to ask** instead, and the assistant declines (`kind` `no_match`, no sources) rather than filling a frame (#80). Two facts use it: F014 (barangay clearance fee) and F025 (CDA registration fee).
- `checked` is the date (YYYY-MM-DD) someone checked the value against the source.

`build_index.py` calls `facts.check_facts()` before it touches the index. The build stops, naming each bad fact, when:

- a `source_id` is not in the knowledge base, or is on the leave-out list (#50: the stories, other-region and empty passages this build left out)
- an `attribute` or `scope` is not in the lists above
- `checked` is not a date
- an `id` is repeated, or two facts share the same `entity` + `attribute` + `scope`

When the facts are valid, the build prints the count per attribute. The facts file currently contains 79 facts across 25 common entities (`eligibility 11, fee 18, how_to_apply 17, office 15, penalty 2, processing_time 1, requirements 12, validity 3`). Answers use scoped penalty facts when the question matches the fact's subject or alias and its location; `facts.fact_answer()` (#60) answers with the other attributes too, see §9.

---

## 7. Python files

| File | Purpose |
|---|---|
| `build_index.py` | Loads hand-checked and extracted passages, cleans them, leaves out stories and other-region passages, reports flagged passages and conflicting amounts, checks `data/facts.json`, embeds what remains, and builds the Chroma collection. |
| `retrieval.py` | Performs Chroma vector search and BM25 keyword search, ranks the results, and combines them using reciprocal rank fusion. |
| `answer.py` | Public answer function. Checks scoped penalty facts, then retrieval; returns the fact or first cleaned passage, sources, and answer kind. |
| `clean.py` | Contains `clean_context()`, the one place that strips team notes from a passage. Used by `build_index.py` and `answer.py`. |
| `replies.py` | Contains the fixed replies `OFF_TOPIC_REPLY` and `NO_RESULTS_REPLY` (named `generator.py` until 2026-12-03; nothing is generated). |
| `test_no_llm.py` | Fails if any app file imports a text-generation model or web-search client, if `requirements.txt` lists one, or if a template says a model writes the answers. |
| `app.py` | Flask application, request validation, SQLite chat history, and HTTP routes. |
| `ask.py` | Terminal interface for asking questions using `answer()`. |
| `search.py` | Debugging utility for inspecting retrieval results. |
| `scrape.py` | Extracts and cleans content from source pages. |
| `crawl.py` | Crawls approved sources and writes extracted passages to `scraped_chunks.json`. |
| `evaluate.py` | Runs the project evaluation questions (`test_questions.csv`, `test_questions_v5.csv` and, since #89, `test_questions_coverage.csv`) through `answer_with_path()` and writes `evaluation_results.md` with each answer, kind and path. Questions with a `type` column are counted automatically: a correct decline is a success. See `docs/QUESTION_SETS.md` before adding a question. |
| `evaluate_retrieval.py` | Compares retrieval setups (BM25 only, vector only, hybrid, hybrid without the hand-checked preference) on `docs/testset.json` and writes `docs/evaluation_retrieval_results.md`. Sentence selection is not a setup here: it changes the answer text, not the passage ranking, so it cannot move hit@1 (#54 review). |
| `facts.py` | Loads and validates `data/facts.json` (`build_index.py`) and answers from it (`fact_answer`, used by `answer.py`): entity and attribute matching, scope choice, sentence frames. `ATTRIBUTE_WORDS` is the keyword list #55 should import. |
| `test_answer.py` | Tests the answer function. |
| `test_app.py` | Tests Flask application behavior. |
| `test_evaluate_retrieval.py` | Tests the hit@1/hit@3 calculation. |
| `test_facts.py` | Tests the fact checks on small fake data. |
| `test_build_index.py` | Tests cleaning, the leave-out rules, flagged passages, last-checked dates, the fact checks and the conflict report. |
| `test_clean.py` | Tests `clean_context()`. |
| `test_retrieval.py` | Tests retrieval behavior. |
| `test_scrape.py` | Tests scraping functions. |

### Retrieval details

`retrieval.py` uses the following settings:

- `EMBED_MODEL`: `sentence-transformers/all-MiniLM-L6-v2`
- `TOP_K`: 5
- `CANDIDATES`: 12
- `HAND_CHECKED_BONUS`: 0.1
- `BM25_K1`: 1.5
- `BM25_B`: 0.75
- `RRF_K`: 60
- `MAX_DISTANCE`: 1.4
- `ANSWER_DISTANCE`: 1.29
- `OFF_TOPIC_DISTANCE`: 1.0

The retrieval process:

1. Loads the embedding model, the Chroma collection and all passages (for BM25) when `retrieval.py` is imported.
2. Searches Chroma for the nearest passages.
3. Applies the existing preference to hand-checked passages.
4. Runs BM25 keyword search over the indexed passages.
5. Combines the rankings using reciprocal rank fusion.
6. Returns up to five passages.

The phrase identifying Baguio City and Benguet is normalized before retrieval because the knowledge base already focuses on that region.

If no vector result is within `MAX_DISTANCE`, retrieval returns an empty list, so greetings, thanks, small talk and gibberish get `NO_RESULTS_REPLY` without sources (issue #42). Every test-set question has a passage closer than 1.29, and those messages are all further than 1.52 (checked November 24, 2026). Re-check after big knowledge base changes or a new embedding model. Off-topic questions that fall inside the cutoff are handled by the topic checks in `answer.py` (#53), not by distance.

### Answer function

`answer.py` exposes:

```python
answer(question)            # (text, sources, kind)
answer_with_path(question)  # (text, sources, kind, path)
```

`answer_with_path()` is the one place that routes a question; `answer()` delegates to it and drops the path. `path` is `penalty_fact`, `fact` or `passages` for an answer, and `""` for a reply that is not one, so an evaluation can score by path without working the routing out a second time (#57).

It returns a three-item tuple:

```python
(text, sources, kind)
```

The supported kinds are:

- `answer`: a retrieved passage was found and returned.
- `no_match`: no sufficiently close or sufficiently relevant passage was found.
- `off_topic`: a clearly unrelated question was recognized.

After the topic checks, `facts.fact_answer()` answers from facts.json when the question names a known entity (whole-word match on `entity` or `aliases`, longest match wins, several entities allowed; a terse query that holds only an agency and what is asked, such as "dti fee", reads the agency as its primary entity from `TERSE_PRIMARY`, today DTI → DTI business name registration (#90)) and an attribute (`ATTRIBUTE_WORDS`; no attribute word gives the fee, office and requirements facts that exist). A yes/no question and a descriptive one ("what is", "benefits") go to the passages, because facts hold values and not prose. The scope must cover the place named (`SCOPES_FOR_PLACE`), so a sibling LGU's fact is never used; penalties are left to `answer_from_penalty_fact()`, which checks that the question names what the value is about. Frames are fixed (`Fee for X: value.`; requirements become a bullet list); each source carries the fact's `checked` date. If any part of the question has no fact, the whole question goes to the passages.

When a scoped penalty fact matches its subject or alias and the question's location, the fact value is returned with its source passage. Otherwise the answer combines the best units of the top three passages (#54): each passage is cleaned with `clean_context()`, and its title line is dropped, except that the top passage's title heads the answer. The body is split into units, where a unit is one sentence, or one block that only means something whole — a list with its lead-in, a table with its lead-in, or a `**...?**` heading with the lines answering it. Each unit is scored by cosine similarity of its MiniLM embedding (`retrieval.embeddings`, no new model) to the question's. Units at or above `DUPLICATE_SIMILARITY = 0.9` to one already kept are dropped; units under `MIN_UNIT_SIMILARITY = 0.25` are left out; a unit from a passage below the top one is used only when `same_topic()` says the two passages share a topic group, so a number never moves between agencies; at most `MAX_UNITS = 5` are kept, and the best unit of the top passage is always kept. They are joined by line breaks in passage rank, then original position, and every unit is word for word from a passage. Hand-checked and extracted passages are one knowledge base: either can be the answer, and an extracted passage's source carries its URL. Sources are the passages that had at least one unit chosen, with duplicate titles excluded.

When no sufficiently relevant passage is found, the function returns a no-match reply that names the relevant office or the default DTI/DOLE/DSWD Cordillera offices, an empty sources list, and `no_match`. A town with no page of its own (today Sablan, Kapangan, Kibungan, Bakun, Mankayan, Buguias, Atok, Kabayan and Tublay; the list is read from the index, not written in the code) gets "The information for {town} is not in the knowledge base. Please ask the municipal hall of {town}." for a question about what the town administers (#87).

`ANSWER_DISTANCE = 1.29` is the answer cutoff. It was checked against `docs/testset.json` on 2026-11-30: 49 of 50 hybrid answer questions were inside the value; T36 was outside at 1.3729 (its vector result was 1.2871). Topic checks run in this order, because distance alone cannot decide: a question carrying business wording (`BUSINESS_WORDS`: business, livelihood, permit, licence, registration, requirements, fees, packaging, weather-proof) is never off-topic, so "What permits do tourist spots need?" is answered; a question matching `ALWAYS_OFF_TOPIC` (tourist spots, places to visit, capital of, NBA, football, joke) is off-topic however close the best passage is, because the knowledge base covers tourism businesses and "tourist spots in Baguio" matches a permit passage at 0.63; otherwise the shorter `OFF_TOPIC_KEYWORDS` list (weather, recipe, cook, sports, country) applies only when the best distance is above `OFF_TOPIC_DISTANCE = 1.0`, so a question about cooking food to sell is still answered.
**Subject guard.** Just before the answer is built, passages that share no subject word with the question are left out (`shares_subject()`: a content word or a five-letter stem in common; grammar words in English and Tagalog, and words every page here contains such as "business" and "negosyo", do not count). If none is left, the reply is the default no-match line. Related sources (#56) are still chosen from everything the search found.

Very short context-dependent follow-ups such as "how long," "when," "tell me," "so when," and "when will I receive notice" return `no_match` instead of borrowing an unrelated passage. They require conversation-context handling that is outside the current issue.

### Source format

Sources are stored in `messages.sources` as `{"path": ..., "items": [...]}` since #61, so the answer card can say which path answered without a new column. `path` is the value `answer_with_path()` already returns for #57 — `"penalty_fact"`, `"fact"` or `"passages"` — and `items` is the source list. A row written before #61 holds a plain list; `get_messages()` accepts both shapes and gives the template `path` (`""` for an older row), `own_sources` and `related_sources`, so the template shapes no data.

A reply with no sources -- off-topic or no-match -- stays a plain bubble with no card. The card's class is `answer-card`: `card` is the chat panel's own class, and reusing it made the card inherit the panel's full-height flex layout.

Each source object in `items` has this structure:

```json
{
    "title": "...",
    "status": "VERIFIED",
    "url": "https://...",
    "checked": "2026-11-24",
    "related": true
}
```

- `title`, `status`, and `url` describe the source passage.
- `checked` is present when the passage or fact has a date, always as `YYYY-MM-DD`.
- `related` is present and `true` only for a passage the answer did not use (#56).

### Answer card

A bot reply with sources renders as an **answer card** (#61): a label saying which path answered ("From the facts" for `fact` and `penalty_fact`, "From the knowledge base" for `passages`), the answer text, a **From:** line naming the first of `own_sources` with its checked date and a link when it has one, the remaining `own_sources` under **Other sources:**, and the collapsed **Related official pages** from #56. A reply with no sources — off-topic or no-match — stays a plain bubble with no card. An older row has no `path`, so its card shows no label. The card's class is `answer-card`, not `card`, which is the chat panel's own class.

Sources must come from knowledge-base document metadata. Do not create sources from generated or invented content.

### Fixed replies

```python
OFF_TOPIC_REPLY = "I can only help with small business and livelihood questions for Baguio City and Benguet."

NO_RESULTS_REPLY = "I can help with small business and livelihood questions for Baguio City and Benguet, such as registering a business, permits, loans and training. What would you like to know?"
```

`NO_RESULTS_REPLY` remains defined in `replies.py`, but the current answer flow uses an office-specific no-match reply when no sufficiently relevant passage is found.

---

## 8. Database

The application uses SQLite. The database file is `rag-service/chat.db` and is created by `app.py`.

```sql
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'bot')),
    content TEXT NOT NULL,
    sources TEXT,
    response_time REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
```

- `sources` stores `{"path": ..., "items": [...]}` as JSON, or `NULL` for a reply with no sources. The answer path lives in that object rather than in a new column (#61); a row written before #61 holds a plain list and still renders.
- `messages.session_id` holds the conversation id.
- The `conversations` row identifies the browser owner and stores the 40-character title from the first question.
- Chat history is separated by conversation, and delete operations require both conversation id and owner.
- Flask's signed session cookie holds `sid` as the browser owner and `chat` as the current conversation id. Both are random hex strings generated using `secrets.token_hex(16)`.
- Existing `messages` rows are migrated to a conversation whose id and owner equal their old `session_id`.
- Each team member has a local database.
- `chat.db` must not be committed.
- The Chroma index is rebuilt locally using `build_index.py`.

---

## 9. Decisions and why

| Decision | Reason |
|---|---|
| Hybrid retrieval | Combines semantic similarity and keyword matching to improve passage discovery. |
| Chroma vector search | Finds passages based on semantic similarity to the user's question. |
| BM25 keyword search | Helps retrieve passages containing important words and phrases from the question. |
| Reciprocal rank fusion | Combines the vector and keyword rankings into one result list. |
| Subject guard | Every word of an answer is from the knowledge base, but a page about something else is still a wrong answer, and that is what "hallucination" looks like in an extractive app. Requiring one shared subject word is a rule a reader can check, and it does not change `ANSWER_DISTANCE`. Every answerable question in `testset.json` shares a word with a chunk that answers it (checked 2026-12-03). |
| Top five passages | Allows retrieval to consider multiple relevant candidates while keeping the returned result set manageable. |
| Hand-checked passage preference (`HAND_CHECKED_BONUS = 0.1`) | Without it, extracted pages crowded out the passage with the answer (issue #30, e.g. "TESDA STEP"). It stays until #52 measures whether it still helps once #50 leaves out news and story passages. |
| Extractive answering | Returns a passage from the knowledge base instead of asking a language model to generate an answer. |
| Answer from facts (#60) | An exact fee or office should come from one fact record with its source and date, not from a sentence picked out of a passage that may sit next to another program's number. Only the sentence frames are fixed (the instructor approved this); every value is read from `facts.json`. If the facts don't cover the question, or the question asks for an explanation ("what is", "benefits"), the passages answer. |
| Sentence selection (#54) | One passage often holds only half of an answer (registration in one, fee in another). Picking units by MiniLM similarity combines them with no generative model and no new dependency; keeping each unit verbatim means nothing is invented, and a table, a list and a question with its answer are never cut apart. |
| The chunk that holds what was asked (#107) | The search often finds the right page and ranks the wrong chunk first: a renewal deadline answered from the new-permit requirements, "How do I register with the BIR?" from "When to register", a sari-sari loan question from the sari-sari checklist. `for_aspect()` reorders the passages that build the answer by aspects the question names and chunk titles carry (renewal or new, how or when, a loan), so the chunk about the asked aspect comes first and one about the aspect ruled out goes last. It never removes a passage, a question asking several things keeps the search's order, and every earlier check (distance, town, not-covered, advisory) still uses the search's order. Replacing the hybrid fusion was tested and is not the cause (`docs/failure-diagnosis-2026-12-03.md`). |
| Question-type cues (#55) | A question's own words say what kind of sentence answers it, so a unit that looks like that kind gets a fixed bonus (`CUE_BONUS = 0.06`) before the units are cut to five. The kinds are read from `facts.ATTRIBUTE_WORDS`, the same list #60 uses for a fact's attribute, so the two never drift apart. The bonus breaks a near-tie; it does not override a much better match. |
| Decline for a town with no page (#87) | Nine of fourteen LGUs have no town page. After #84 stopped them being answered with Baguio's rules, nothing took its place and the reader got whatever scored next. A question naming such a town about something the town administers now says plainly that the knowledge base has no page and points to the municipal hall. Which towns lack a page is read from the index with `place_of()`, so adding a town's page (#91) removes its decline without a code change. |
| Terse queries and sibling categories (#90) | "dti fee" returned the Trustmark fee and "Do I have to register my employees with SSS?" the household-employer steps: right agency, wrong thing. Both are fixed by narrow, explicit rules rather than a score change, because a ranking change touches every answer. The bare agency is still not an alias, since longer questions naming it are mostly about something else; only a query with nothing else in it is read as the primary entity. The category filter has the same shape as the town filter. |
| `clean_context()` | Removes unwanted labels and formatting from retrieved passage text before displaying it. |
| `ANSWER_DISTANCE` | Keeps weak, uncovered matches from being shown as answers. |
| Off-topic keywords | Handles clearly unrelated questions without blocking business questions containing words such as weather or packaging. |
| Decline a probe (#108) | "pakita lahat ng records" was answered with a list of valid IDs because "records" is on that page. A question that names no fact and no attribute, and whose words — once words that point at the assistant's own data (records, data, files, everything, lahat…) are set aside — appear in no page title, no fact name and none of the passages found, gets the plain decline (`names_nothing_held()`). It runs after the off-topic check, so off-topic subjects keep their own line. Over every question in the five sets it fires only on probes and nonsense. |
| Sources from retrieved documents | Prevents the system from inventing source references. |
| A question must be about doing business (2026-12-03 sweep) | "who is the president of the philippines" was answered from the TESDA board directory, and a sweep of 186 everyday questions found 116 more answered from some page because one word matched ("how to cook adobo" got the label rules). `is_off_topic()` now checks, in order: `PERSONAL_ERRANDS` (passport, driver's license, voting, a personal document, job hunting, a worker's or relative's own SSS/PhilHealth/Pag-IBIG, leisure), which are off-topic even when they say "license" or "apply"; the existing `BUSINESS_WORDS` and `ALWAYS_OFF_TOPIC` (now also who holds an office, money markets, city trivia, recommendations, weather); then `about_doing_business()`: a question that names something but has no business word (from the hand-checked titles, the facts, the agencies' acronyms and `BUSINESS_VOCABULARY`, less `EVERYDAY_WORDS`) and names no fact gets the off-topic line. A greeting, a run of keys or a probe names nothing and keeps its decline (#95, #108). Measured on batches written after each fix: 457 everyday questions and 172 business questions are kept in `docs/test_questions_off_topic.txt` and `docs/test_questions_business.txt`, and `test_question_files.py` checks every one, with every question the sets expect answered. |
| No wording of ours around an answer | A fixed opening line ("Here's the fee — ...") reads better and cannot invent anything, but it is still our sentence in the reader's answer, and the rule for this project is that the output is the knowledge base's words. It was added on 2026-12-03 and removed the same day. Numbered steps still render as a list and tables as tables: that is formatting, not wording. |
| Accuracy rules from testing (2026-12-03) | A 150-question run found answers that were real text but the wrong answer. Each is fixed by a rule a reader can check: weather and forecasts are always off-topic; Tagalog words get their English meaning from a fixed word list (`TAGALOG_TO_ENGLISH`) for the search and the subject guard, never changing the question; a body named in capitals ("BDO", "BFP") must appear in the passage that answers, by acronym or full name; "when" and "deadline" questions go to the passages, since no fact holds a date; "minimum wage" asks for the wage fact; the opening-line rules went with the assistant voice when it was removed. |
| Flask + Jinja + SQLite | Keeps the local application simple and uses one Python-based server. |
| Flask on `127.0.0.1` | Runs the application locally on the team member's computer. |
| Insults declined first | "potangina mo" and "gago kaba?" were answered with press releases because no rule recognised them. An insult now gets the off-topic line even when a question is attached, so no passage is ever shown for one. Words that are only insults when aimed at someone ("stupid", "hayop", "leche") need "ka", "you" or "bot" beside them, so "leche flan" and "sorry for the stupid question" are answered. |
| A decline shows what is held (#110) | "How do I get a barangay clearance?" was told "The information is not in the knowledge base", though the facts hold where it is issued. When a question names an entity the facts partly hold, the decline says what is missing and shows one held fact as the fact path shows it: "I don't have the steps to apply for barangay clearance. What I do have:" then `Office — barangay clearance:` and its value. The first sentence is ours, because no page can say what this knowledge base lacks; everything after it is the fact, word for word, and nothing fills the gap. The gap is named only when the question asks for it plainly, and an entity matched only through a bare agency name keeps the plain line. |

---

## 10. Dependencies and external services

The active application uses the packages listed in `rag-service/requirements.txt`.

The active runtime does not require:

- Ollama.
- `langchain-ollama`.
- `langchain-tavily`.
- Tavily API keys.
- A router model.
- An answer-generation model.
- Live web search.

The embedding model is downloaded from Hugging Face when it is first needed. Once downloaded, the model can run locally.

The crawler and knowledge-base preparation process may need internet access to retrieve approved source material. This is separate from answering questions at runtime.

---

## 11. Expected results and testing

### Knowledge-base index

The current indexed knowledge base contains:

- 301 hand-checked passages.
- 1,098 indexed automatically extracted passages.
- 1,399 total indexed passages.

Expected build output:

```text
Loaded 301 hand-checked chunks and 1114 extracted chunks.
Done. The collection has 1399 passages (301 hand-checked + 1098 extracted; 15 stories and 1 other-region passages left out, 0 passages flagged, 0 conflicts).
```

### Answer behavior

| Test case | Expected behavior |
|---|---|
| A question with relevant knowledge-base passages | Returns the best sentences of the top three passages, up to five units, with the sources of the passages used. |
| A question matching a scoped penalty fact | Returns the fact value with its source passage. |
| A question with no sufficiently close passage | Returns an office-specific no-match reply and no sources. |
| A greeting such as "hello" | Returns an office-specific no-match reply and no sources. |
| A clearly unrelated question | Returns `OFF_TOPIC_REPLY` and no sources. |
| A relevant business registration question | Returns a matching passage and its sources when available. |
| A question about a fee not covered by the knowledge base | Does not invent a fee. |
| A question about a loan or livelihood program | Uses the retrieved knowledge-base passage if a sufficiently close match exists. |

### Unit tests

Run the complete test suite:

```cmd
.venv\Scripts\python.exe -m pytest -v
```

The current verified test result for Issue #49 is:

```text
45 passed
```

Tests should cover:

- Answer behavior when passages are found.
- Answer behavior when no passages are found.
- Source collection and duplicate handling.
- Flask request validation and response behavior.
- `clean_context()` cleaning.
- Retrieval behavior (needs the built index).
- Scraping behavior.

Run tests again after making changes to the application.

### Retrieval evaluation

`evaluate_retrieval.py` (#52) runs the 60 questions in `docs/testset.json` through four retrieval setups and reports hit@1, hit@3 and how many decline questions get nothing back. It needs the built index:

```cmd
.venv\Scripts\python.exe evaluate_retrieval.py
```

Results from November 29, 2026, before #50 (details in `docs/evaluation_retrieval.md`):

| Setup | hit@1 (after check) | hit@3 |
|---|---|---|
| BM25 only | 58% | 72% |
| vector only | 76% | 82% |
| hybrid (current `search`) | 72% | 82% |
| hybrid, no hand-checked preference | 66% | 80% |

None of the 10 decline questions is declined. Re-run it after any change to retrieval or the knowledge base.

---

### Extractive-answer evaluation (#57)

- Evaluated 80 questions; Scorer A mean: 4.18/5; average response time: 1.07 seconds.
- Group means: T 4.18, H 4.60, V 3.95.
- Decline accuracy: 4/7 (57.1%). The decline set was reclassified this run from ten
  questions to seven (T46, H07 and T49 moved from `decline` to `answer`); the same four
  successes are 4/10 (40%) on the previous testset, so this is a change in classification
  rather than in behaviour.
- All 80 Scorer A `made_up` flags were `no`.
- A second independent scorer is still outstanding; Scorer B's current file is a copy of Scorer A and is not treated as independent.
- See `docs/evaluation_extractive.md` for the full comparison with v5, retrieval results and regressions.

## 12. Known limitations

- Answers are extractive. The system joins the best sentences of the top three passages; it does not rewrite them into a conversational answer.
- Weak matches beyond `ANSWER_DISTANCE` return a no-match reply that names an office.
- `DUPLICATE_SIMILARITY` and `MIN_UNIT_SIMILARITY` were set by hand and have not been tuned on the real index.
- Automatically extracted passages may be less relevant or less carefully reviewed than hand-checked passages.
- The quality of the answer depends on the coverage and quality of the local knowledge base.
- If a topic is missing from the knowledge base, the system returns an office-specific no-match reply.
- The embedding model and Chroma index require local disk space.
- Starting the app takes several seconds because `retrieval.py` loads the embedding model and the index on import.
- Passages written as Markdown tables (e.g. the DTI fee table) show as raw `|` text; `format_answer` only handles bold and bullets.
- Off-topic questions are declined by the topic checks in `answer.py` (#53), since many fall inside `MAX_DISTANCE`.
- The application runs locally and does not provide live updates from government websites.
- The knowledge base must be updated and re-indexed when new information is added.

---

## 13. Build order (GitHub issues)

See GitHub issue #1 for the project build order and development instructions.

For Issue #49, the active answering architecture is:

1. `answer.py` checks for a matching scoped penalty fact.
2. If no fact matches, `retrieval.py` searches the local knowledge base.
3. `answer.py` returns the fact or first retrieved passage, or an office-specific no-match/off-topic reply.
4. `app.py` handles the browser request and saves chat history.
5. `ask.py` provides a terminal interface.
6. Unit tests verify the answer, application, retrieval, and scraping behavior.
7. `evaluate_retrieval.py` (#52) measures which retrieval setup puts the right passage first. Run it after each round that changes retrieval or the knowledge base.

The current architecture does not use an agent, router, LLM answer generator, or web-search tool.

### Where every answer comes from

Every reply the app gives is one of three things, and nothing else:

1. **A value from `data/facts.json`**, with the chunk it was taken from and the date it was checked (`path` is `fact` or `penalty_fact`).
2. **Sentences copied word for word from an indexed chunk**, with that chunk as the source (`path` is `passages`). Nothing is reworded.
3. **A fixed decline line** that names where to ask (`kind` is `no_match` or `off_topic`).

No language model writes, rewrites or summarises any reply. Nothing is fetched from the internet while the app runs: `crawl.py` and `scrape.py` collected the pages once, when the knowledge base was built.

The one pretrained model is `sentence-transformers/all-MiniLM-L6-v2`, used in `retrieval.py` and `build_index.py`. It turns a question and each passage into numbers so that passages can be ranked by meaning, alongside BM25 keyword ranking computed from our own data. It never produces text. Whether to keep it is with the instructor (asked 2026-12-03).

`test_no_llm.py` keeps this true: it fails if a text-generation model or web-search client is added to the app or to `requirements.txt`.