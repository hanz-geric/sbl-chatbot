import json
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
