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
    "fee": r"\bhow much\b|\bfees?\b|\bcosts?\b|\bprice\b|\bcharges?\b|\brates?\b|\bamount\b",
    "requirements": r"\brequirements?\b|\bdocuments?\b|\bneed(?:ed|s)?\b|\bbring\b|\bsubmit\b|\bpapers\b|\brequired\b",
    "office": r"\bwhere\b|\boffices?\b|\blocated\b|\blocation\b|\baddress\b",
    "eligibility": r"\bwho can\b|\beligib\w*|\bqualif\w*",
    "validity": r"\bvalid\b|\bvalidity\b|\bexpire\w*",
    "processing_time": r"\bprocessing\b|\bhow long\b.*\b(?:take|process|wait)\b|\bhow many days\b|\bturnaround\b",
    "penalty": r"\bpenalt\w*|\bsurcharge\b|\bfines?\b|\blate\b",
    "how_to_apply": r"\bhow (?:do|can|should|to)\b.*\b(?:apply|register|get|start|file|enroll|avail)\b|\bhow to\b|\bapply\b|\bsteps?\b|\bprocedure\b",
}
MAIN_ATTRIBUTES = ["fee", "office", "requirements"]
FRAMES = {
    "fee": "Fee for {entity}: {value}.",
    "office": "Office for {entity}: {value}.",
    "requirements": "Requirements for {entity}: {value}.",
    "eligibility": "Eligibility for {entity}: {value}.",
    "validity": "Validity for {entity}: {value}.",
    "processing_time": "Processing time for {entity}: {value}.",
    "penalty": "Penalty for {entity}: {value}.",
    "how_to_apply": "To apply for {entity}: {value}.",
}
# Facts hold fees, offices and the like, not explanations, so these questions go to the passages.
DESCRIPTIVE_WORDS = r"\bbenefits?\b|\badvantages?\b|\bwhat is\b|\bwhat are\b|\bexplain\b|\bdescribe\b|\bmeans?\b"
# Where the question names no place: Baguio City first, then nationwide. A fact for another
# town (La Trinidad) is never used for a question that doesn't name it.
FALLBACK_SCOPES = ["Baguio City", "nationwide", "CAR", "Benguet"]
PLACE_WORDS = {"La Trinidad": "la trinidad", "Baguio City": "baguio", "Benguet": "benguet", "CAR": "cordillera"}
LOCAL_SCOPES = ["La Trinidad", "Baguio City"]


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


def pick_fact(question, candidates):
    named = [scope for scope, word in PLACE_WORDS.items() if f" {word} " in f" {question} "]
    for scope in named + FALLBACK_SCOPES:
        for record in candidates:
            if record["scope"] == scope:
                return record
    return None


def fill_frame(record):
    value = record["value"]
    if isinstance(value, list):
        return FRAMES[record["attribute"]].split(":")[0].format(entity=record["entity"]) + ":\n" + "\n".join("* " + item for item in value)
    return FRAMES[record["attribute"]].format(entity=record["entity"], value=str(value).rstrip(". "))


def fact_answer(question, records=None, find_source=None):
    """(text, sources) built from facts.json, or None when the facts don't cover the question."""
    records = load_facts() if records is None else records
    asked = normalize(question)
    entities = entity_matches(asked, records)
    if not entities:
        return None
    attributes = attributes_asked(asked)
    if not attributes and re.search(DESCRIPTIVE_WORDS, asked):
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
    mentioned = {scope for scope in LOCAL_SCOPES if f" {PLACE_WORDS[scope]} " in f" {asked} "}
    if any(record["scope"] in LOCAL_SCOPES and mentioned and record["scope"] not in mentioned for record in used):
        return None

    sources = []
    for record in used:
        source = find_source(record["source_id"])
        known = next((s for s in sources if s["title"] == source["title"]), None)
        if known is None:
            sources.append({**source, "checked": record["checked"]})
        else:
            known["checked"] = min(known["checked"], record["checked"])
    return "\n".join(fill_frame(record) for record in used), sources
