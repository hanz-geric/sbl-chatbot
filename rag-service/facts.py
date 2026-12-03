import json
import re
from datetime import date
from pathlib import Path

BASE = Path(__file__).parent
FACTS_PATH = BASE / "data" / "facts.json"
ATTRIBUTES = ["fee", "requirements", "office", "eligibility", "validity", "processing_time", "penalty", "how_to_apply"]
SCOPES = ["nationwide", "Baguio City", "La Trinidad", "Benguet", "CAR"]


def load_facts():
    with open(FACTS_PATH, encoding="utf-8") as f:
        return json.load(f)


def check_facts(records, index_ids, left_out_ids=()):
    problems = []
    seen_ids = []
    seen_keys = []
    for record in records:
        if record["id"] in seen_ids:
            problems.append(f"{record['id']} ({record['entity']} / {record['attribute']}): id {record['id']} is used by more than one fact")
        seen_ids.append(record["id"])
        key = (record["entity"], record["attribute"], record["scope"])
        if key in seen_keys:
            problems.append(f"{record['id']}: another fact already gives {record['attribute']} for {record['entity']} ({record['scope']})")
        seen_keys.append(key)
        if record["source_id"] not in index_ids:
            problems.append(f"{record['id']} ({record['entity']} / {record['attribute']}): source_id {record['source_id']} is not in the index")
        elif record["source_id"] in left_out_ids:
            problems.append(f"{record['id']} ({record['entity']} / {record['attribute']}): source_id {record['source_id']} is left out of the index")
        if record["attribute"] not in ATTRIBUTES:
            problems.append(f"{record['id']} ({record['entity']}): attribute {record['attribute']} is not one of {', '.join(ATTRIBUTES)}")
        if record["scope"] not in SCOPES:
            problems.append(f"{record['id']} ({record['entity']}): scope {record['scope']} is not one of {', '.join(SCOPES)}")
        if "covered" in record and not isinstance(record["covered"], bool):
            problems.append(f"{record['id']} ({record['entity']}): covered must be true or false")
        if record.get("covered") is False and not str(record.get("value", "")).strip():
            problems.append(f"{record['id']} ({record['entity']}): an uncovered fact needs a value naming where to ask")
        try:
            date.fromisoformat(record["checked"])
        except ValueError:
            problems.append(f"{record['id']} ({record['entity']}): checked {record['checked']} is not a date like 2026-11-29")
    return problems


def count_by_attribute(records):
    counts = {}
    for record in records:
        counts[record["attribute"]] = counts.get(record["attribute"], 0) + 1
    return counts


# Answering from facts (#60). Only the sentence frames are fixed; every value comes from facts.json.
# #55 (question-type preferences) needs the same keywords: import ATTRIBUTE_WORDS instead of copying.
ATTRIBUTE_WORDS = {
    "fee": r"\bhow much\b|\bfees?\b|\bcosts?\b|\bprice\b|\bcharges?\b|\brates?\b|\bamount\b|\bmagkano\b|\bminimum wage\b",
    "requirements": r"\brequirements?\b|\bdocuments?\b|\bneed(?:ed|s)?\b|\bbring\b|\bsubmit\b|\bpapers\b|\brequired\b",
    "office": r"\bwhere\b|\boffices?\b|\blocated\b|\blocation\b|\baddress\b|\bsaan\b|\bnasaan\b|\bopisina\b|\btanggapan\b",
    "eligibility": r"\bwho can\b|\beligib\w*|\bqualif\w*|\bsino ang (?:pwede|puwede|maaari)\w*",
    "validity": r"\bvalid\b|\bvalidity\b|\bexpire\w*",
    "processing_time": r"\bprocessing\b|\bhow long\b.*\b(?:take|process|wait)\b|\bhow many days\b|\bturnaround\b|\bgaano katagal\b.*\b(?:proseso|process|makuha|maproseso)\b|\bilang araw\b",
    "penalty": r"\bpenalt\w*|\bsurcharge\b|\bfines?\b|\blate\b",
    "how_to_apply": r"\bhow (?:do|can|should|to)\b.*\b(?:apply|register|get|start|file|enroll|avail)\b|\bhow to\b|\bapply\b|\bsteps?\b|\bprocedure\b|\bpaano\b|\bpano\b",
}
MAIN_ATTRIBUTES = ["fee", "office", "requirements"]
# answer.py answers penalty questions through answer_from_penalty_fact(), which checks that
# the question names what the value is about. Answering them here too would drop that check
# and label a business-tax surcharge as a permit's penalty, so this path leaves them alone.
ATTRIBUTES_ELSEWHERE = ["penalty"]
# "Pure retrieval": the assistant adds no prose of its own. A fact renders as a label built
# from the record's own entity and attribute fields, then the value exactly as facts.json
# holds it -- no connective wording ("Fee for X is ...") and no added full stop.
LABEL = "{attribute} — {entity}:"
# A fact can record that the knowledge base does not have the value (#80). Its `value` then
# holds where to ask, and the assistant declines instead of filling a frame: answering
# "Fee for barangay clearance: the fee is not covered..." reads like a fee and is counted as
# an answer when it is really a decline.
UNCOVERED_FRAME = "The {attribute} for {entity} is not in the knowledge base. Please ask {value}."
ATTRIBUTE_NAMES = {"fee": "fee", "office": "office", "requirements": "requirements",
                   "eligibility": "eligibility", "validity": "validity",
                   "processing_time": "processing time", "penalty": "penalty",
                   "how_to_apply": "steps to apply"}

# Facts hold fees, offices and the like, not explanations, so these questions go to the passages.
# "When is the deadline…" asks for a date, which no fact attribute holds; the passages have it.
TIME_QUESTION = r"\bwhen\b|\bkailan\b|\bdeadlines?\b|\bhanggang kailan\b"
DESCRIPTIVE_WORDS = r"\bbenefits?\b|\badvantages?\b|\bwhat is\b|\bwhat are\b|\bexplain\b|\bdescribe\b|\bmeans?\b"
# A yes/no question needs a passage that says yes or no. "Do I need a business permit for an
# online store?" matches the requirements words through "need", but a list of requirements
# never answers it, and the knowledge base has a passage that does.
YES_NO_OPENER = r"^(?:do|does|did|is|are|am|can|could|should|must|will|would|may|have|has)\b"
# Tagalog marks a yes/no question with the particle "ba": "Kailangan ko ba ng business
# permit?". It also appears in content questions ("Magkano ba ang fee?"), which the facts
# should still answer, so a question word rules it out.
TAGALOG_PARTICLE = re.compile(r"\bba\b")
TAGALOG_QUESTION_WORD = re.compile(r"\b(?:magkano|saan|kailan|paano|ano|anong|sino|bakit|ilan)\b")
# A fact answers a question about a place only when its scope covers that place. Baguio City
# and La Trinidad are separate LGUs with their own fees and offices, and Benguet is a province
# that contains La Trinidad but not Baguio City, so a sibling's fact is never used.
SCOPES_FOR_PLACE = {
    "Baguio City": ["Baguio City", "CAR", "nationwide"],
    "La Trinidad": ["La Trinidad", "Benguet", "CAR", "nationwide"],
    "Benguet": ["Benguet", "CAR", "nationwide"],
    "CAR": ["CAR", "nationwide"],
}
# Where the question names no place, answer for Baguio City, the assistant's own city.
FALLBACK_SCOPES = ["Baguio City", "nationwide", "CAR", "Benguet"]
# Each place is named by any of these words. Benguet lists its municipalities: a question
# naming one used to match no place at all and fall back to Baguio City, so an owner in
# Itogon was sent to Baguio City Hall -- a different LGU. La Trinidad keeps its own entry
# because it has facts of its own and is more specific than the province.
PLACE_WORDS = {
    "La Trinidad": ["la trinidad"],
    "Baguio City": ["baguio"],
    # "tuba" and "atok" are words in their own right; matching one only narrows the scope
    # to the province the question is already about, so a false match costs nothing.
    "Benguet": ["benguet", "itogon", "tuba", "sablan", "kapangan", "kibungan", "bakun",
                "mankayan", "buguias", "atok", "kabayan", "bokod", "tublay"],
    "CAR": ["cordillera"],
}
# Most specific first: "Baguio City and Benguet" is about Baguio City.
PLACE_SPECIFICITY = ["La Trinidad", "Baguio City", "Benguet", "CAR"]


def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def entity_matches(question, records):
    """(position, entity) for each entity named in the question, in the order asked.
    Whole words only; where two names overlap the longer one wins."""
    names = {}
    for record in records:
        for name in [record["entity"]] + list(record.get("aliases", [])):
            names.setdefault(normalize(name), record["entity"])
    found = []
    for name, entity in names.items():
        for match in re.finditer(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", question):
            found.append((match.start(), match.end(), entity))
    # "DTI and BIR registration fees" shares its last word: also try "DTI registration".
    for match in re.finditer(r"\b(\w+) and (\w+) (\w+)\b", question):
        entity = names.get(match.group(1) + " " + match.group(3))
        if entity:
            found.append((match.start(1), match.end(1), entity))
    chosen = []
    for start, end, entity in sorted(found, key=lambda item: item[0] - item[1]):
        if all(end <= other_start or start >= other_end for other_start, other_end, _ in chosen):
            chosen.append((start, end, entity))
    ordered = []
    for start, _, entity in sorted(chosen):
        if entity not in ordered:
            ordered.append(entity)
    return ordered


def attributes_asked(question):
    found = []
    for attribute, words in ATTRIBUTE_WORDS.items():
        match = re.search(words, question)
        if match:
            found.append((match.start(), attribute))
    return [attribute for _, attribute in sorted(found)]


def pick_for_place(place, candidates):
    """The fact whose scope covers this place, most specific first (#62 reuses this)."""
    for scope in SCOPES_FOR_PLACE.get(place, FALLBACK_SCOPES):
        for record in candidates:
            if record["scope"] == scope:
                return record
    return None


def pick_fact(question, candidates):
    padded = f" {question} "
    named = [scope for scope, words in PLACE_WORDS.items()
             if any(f" {word} " in padded for word in words)]
    place = next((scope for scope in PLACE_SPECIFICITY if scope in named), None)
    return pick_for_place(place, candidates)


def fill_frame(record):
    if record.get("covered") is False:
        return UNCOVERED_FRAME.format(attribute=ATTRIBUTE_NAMES[record["attribute"]],
                                     entity=record["entity"], value=str(record["value"]).rstrip(". "))
    label = LABEL.format(attribute=ATTRIBUTE_NAMES[record["attribute"]].capitalize(),
                         entity=record["entity"])
    value = record["value"]
    if isinstance(value, list):
        return label + "\n" + "\n".join("* " + item for item in value)
    return label + "\n" + str(value)


# A terse query (#90) is only an agency and what is asked: "dti fee", "magkano dti". The bare
# agency is not an alias, because longer questions that name it are mostly about something else
# (trainings, trade fairs, capital: docs/facts_growth_2026-12-03.md), and an alias would answer
# them with the wrong fact. A query with nothing else in it leaves no room for that, so the
# agency is read as the thing it is mainly asked about. Add an agency here only with a question
# in docs/test_questions_coverage.csv that shows what people mean by it (docs/QUESTION_SETS.md).
TERSE_PRIMARY = {"dti": "DTI business name registration"}
TERSE_FILLER = {"the", "a", "an", "is", "are", "what", "s", "ang", "ng", "sa", "po", "mga"}


def terse_entity(asked):
    """The entity a bare agency means in a query that holds only the agency and what is asked."""
    rest = asked
    for words in ATTRIBUTE_WORDS.values():
        rest = re.sub(words, " ", rest)
    content = [word for word in rest.split() if word not in TERSE_FILLER]
    if len(content) == 1 and content[0] in TERSE_PRIMARY:
        return TERSE_PRIMARY[content[0]]
    return None


# "What is Kapatid Mentor ME and who can join?" asks what the thing is, which only a passage can
# answer, and then asks an attribute. Answering from the fact ends the answer path, so the first
# half is lost -- and the page that answers it usually answers the attribute too. A question that
# asks what the entity IS therefore goes to the passages. "What is the fee for X" is not this one:
# after the opener comes an attribute word, not the entity's name.
DESCRIBES_ENTITY = r"\b(?:what(?: is| are|s)|ano(?: ba)? ang)\s+(?:a |an |the )?"


# The name has to finish the clause. "What is the DTI business name registration fee?" starts
# with the opener and the alias "DTI", but the question continues into the entity and ends in
# an attribute, so it asks for that attribute and not for a description.
AFTER_THE_NAME = r"(?![a-z0-9])(?=\s*$|\s+(?:and|at|or)\b)"


def asks_what_it_is(question, entities, records):
    """True when the question asks what one of the named entities is."""
    for record in records:
        if record["entity"] not in entities:
            continue
        for name in [record["entity"]] + list(record.get("aliases", [])):
            if re.search(DESCRIBES_ENTITY + re.escape(normalize(name)) + AFTER_THE_NAME, question):
                return True
    return False


def fact_answer(question, records=None, find_source=None):
    """(text, sources, kind) built from facts.json, or None when the facts say nothing.

    `kind` is "answer" normally, and "no_match" when every fact the question asked for is
    marked uncovered (#80): the knowledge base knows it does not have the value, which is
    better than letting a passage guess, but it is a decline and not an answer.
    """
    records = load_facts() if records is None else records
    asked = normalize(question)
    entities = entity_matches(asked, records)
    if not entities:
        terse = terse_entity(asked) if attributes_asked(asked) else None
        if terse is None or not any(record["entity"] == terse for record in records):
            return None
        entities = [terse]
    attributes = [a for a in attributes_asked(asked) if a not in ATTRIBUTES_ELSEWHERE]
    if not attributes and any(a in ATTRIBUTES_ELSEWHERE for a in attributes_asked(asked)):
        return None
    yes_no = re.match(YES_NO_OPENER, asked) or (TAGALOG_PARTICLE.search(asked)
                                                and not TAGALOG_QUESTION_WORD.search(asked))
    if yes_no:
        return None
    if not attributes and re.search(TIME_QUESTION, asked):
        return None
    if not attributes and re.search(DESCRIPTIVE_WORDS, asked):
        return None
    if asks_what_it_is(asked, entities, records):
        return None

    used = []
    for entity in entities:
        wanted = attributes or [a for a in MAIN_ATTRIBUTES if any(r["entity"] == entity and r["attribute"] == a for r in records)]
        if not wanted:
            return None
        for attribute in wanted:
            record = pick_fact(asked, [r for r in records if r["entity"] == entity and r["attribute"] == attribute])
            if record is None:
                # One thing asked about isn't covered, so the passages answer the whole question.
                return None
            used.append(record)

    # An uncovered fact contributes its "ask here instead" line but no source.
    covered = [record for record in used if record.get("covered") is not False]
    kind = "answer" if covered else "no_match"

    sources = []
    for record in covered:
        source = find_source(record["source_id"])
        if source is None:
            # This index does not have the fact's passage, so the passages answer instead.
            return None
        known = next((s for s in sources if s["title"] == source["title"]), None)
        if known is None:
            sources.append({**source, "checked": record["checked"]})
        else:
            known["checked"] = min(known["checked"], record["checked"])
    return "\n\n".join(fill_frame(record) for record in used), sources, kind
