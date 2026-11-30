import json
import re
import shutil
from difflib import SequenceMatcher
from pathlib import Path

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

import facts
from generator import clean_context

BASE = Path(__file__).parent
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DB_PATH = BASE / "chroma_db"
COLLECTION = "knowledge_base"
SCRAPED_PATH = BASE / "data" / "scraped_chunks.json"
LEFT_OUT_IDS = set()
STORY_RULES = [
    r"\bsuccess\s+story\b",
    r"\bthrives\b",
    r"\binspires\b",
    r"\bsays?[:,]",
    r"\bshares?\b",
    r"\bpress\s+release\b",
    r"\badvisory\b",
    r"\bannouncement\b",
    r"\bcustomer\s+relations\s+management\s+unit\b",
    r"\btemporarily\s+unavailable\b",
]
OTHER_REGIONS = [
    "ncr", "national capital region", "region i", "region ii", "region iii",
    "region iv", "region v", "region vi", "region vii", "region viii",
    "region ix", "region x", "region xi", "region xii", "region xiii",
    "calabarzon", "mimaropa", "caraga", "barmm", "bangsamoro",
]
LOCAL_MARKERS = ["car", "cordillera", "baguio", "benguet", "nationwide", "philippines"]


def get_status(text):
    found = re.findall(r"\(Status: ([^)]*)\)", text)
    return found[-1] if found else ""


def get_last_checked(text):
    found = re.findall(r"\(checked ([^)]+)\)", text, flags=re.I)
    return found[-1] if found else ""


def is_story_passage(chunk):
    text = (chunk.get("title", "") + "\n" + chunk.get("text", "")).lower()
    return any(re.search(rule, text, flags=re.I) for rule in STORY_RULES)


def is_other_region(chunk):
    text = (chunk.get("title", "") + "\n" + chunk.get("text", "")).lower()
    if any(marker in text for marker in LOCAL_MARKERS):
        return False
    return any(re.search(r"\b" + re.escape(region) + r"\b", text) for region in OTHER_REGIONS)


def extract_amounts(text):
    amounts = set()
    for amount in re.findall(r"(?:₱|PHP\s*)([\d,]+(?:\.\d+)?)", text, flags=re.I):
        amounts.add(amount.replace(",", "").lower())
    for percent in re.findall(r"([\d.]+)\s*%", text):
        amounts.add(percent + "%")
    return amounts


def find_conflicts(chunks):
    conflicts = []
    for index, first in enumerate(chunks):
        first_amounts = extract_amounts(first.get("text", ""))
        if not first_amounts:
            continue
        for second in chunks[index + 1:]:
            second_amounts = extract_amounts(second.get("text", ""))
            if not second_amounts or first_amounts == second_amounts:
                continue
            if first.get("agency", "") and first.get("agency") != second.get("agency", ""):
                continue
            title_similarity = SequenceMatcher(
                None,
                re.sub(r"[^a-z0-9]+", " ", first.get("title", "").lower()).strip(),
                re.sub(r"[^a-z0-9]+", " ", second.get("title", "").lower()).strip(),
            ).ratio()
            if title_similarity < 0.80:
                continue
            first_text = re.sub(r"[^a-z0-9]+", " ", (first.get("title", "") + " " + first.get("text", "")).lower()).strip()
            second_text = re.sub(r"[^a-z0-9]+", " ", (second.get("title", "") + " " + second.get("text", "")).lower()).strip()
            if SequenceMatcher(None, first_text, second_text).ratio() < 0.78:
                continue
            conflicts.append({
                "id": first["id"],
                "other_id": second["id"],
                "amounts": sorted(first_amounts),
                "other_amounts": sorted(second_amounts),
                "checked": get_last_checked(first.get("text", "")),
                "other_checked": get_last_checked(second.get("text", "")),
            })
    return conflicts


def build_index(left_out_ids=()):
    with open(BASE / "data" / "chunks.json", encoding="utf-8") as f:
        hand_checked = json.load(f)
    scraped = []
    if SCRAPED_PATH.exists():
        with open(SCRAPED_PATH, encoding="utf-8") as f:
            scraped = json.load(f)

    left_out_ids = set(left_out_ids) | LEFT_OUT_IDS
    story_count = 0
    agency_counts = {}
    region_count = 0
    chunks = []
    for chunk in hand_checked + scraped:
        if chunk["id"] in left_out_ids:
            continue
        if chunk["id"].startswith("S") and is_story_passage(chunk):
            story_count += 1
            agency = chunk.get("agency", "Unknown")
            agency_counts[agency] = agency_counts.get(agency, 0) + 1
            continue
        if chunk["id"].startswith("S") and is_other_region(chunk):
            region_count += 1
            continue
        chunks.append(chunk)

    print(f"Loaded {len(hand_checked)} hand-checked chunks and {len(scraped)} extracted chunks")

    flagged = []
    for chunk in hand_checked:
        cleaned = clean_context(chunk["text"])
        if chunk["id"] not in left_out_ids and (not cleaned or len(cleaned) < 120):
            flagged.append(chunk["id"])
            print(f"Flagged hand-checked passage: {chunk['id']} ({len(cleaned)} characters)")

    for agency in sorted(agency_counts):
        print(f"Left out {agency_counts[agency]} story passages from {agency}")

    conflicts = find_conflicts(chunks)
    for conflict in conflicts:
        print(
            f"Conflict: {conflict['id']} ({conflict['checked'] or 'no date'}, "
            f"{', '.join(conflict['amounts'])}) vs "
            f"{conflict['other_id']} ({conflict['other_checked'] or 'no date'}, "
            f"{', '.join(conflict['other_amounts'])})"
        )

    fact_records = facts.load_facts()
    problems = facts.check_facts(fact_records, {c["id"] for c in chunks}, left_out_ids)
    if problems:
        for problem in problems:
            print(f"Bad fact: {problem}")
        raise SystemExit(f"{len(problems)} problems in data/facts.json. Fix them and run the build again.")
    print(f"Loaded {len(fact_records)} facts: " + ", ".join(f"{attribute} {count}" for attribute, count in sorted(facts.count_by_attribute(fact_records).items())))

    documents = [
        Document(
            page_content=c["title"] + "\n" + clean_context(c["text"]),
            metadata={
                "id": c["id"],
                "section": c["section"],
                "title": c["title"],
                "status": get_status(c["text"]),
                "url": c.get("url", ""),
                "agency": c.get("agency", ""),
                "last_checked": get_last_checked(c["text"]),
            },
        )
        for c in chunks
    ]

    shutil.rmtree(DB_PATH, ignore_errors=True)
    embeddings = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        ids=[c["id"] for c in chunks],
        collection_name=COLLECTION,
        persist_directory=str(DB_PATH),
    )

    hand_count = sum(1 for c in chunks if c["id"].startswith("K"))
    scraped_count = sum(1 for c in chunks if c["id"].startswith("S"))
    print(
        f"Done. The collection has {len(vector_store.get()['ids'])} chunks "
        f"({hand_count} hand-checked + {scraped_count} extracted). "
        f"{story_count} stories and {region_count} other-region passages left out "
        f"({len(flagged)} passages flagged, {len(conflicts)} conflicts)."
    )
    return vector_store


if __name__ == "__main__":
    build_index()
