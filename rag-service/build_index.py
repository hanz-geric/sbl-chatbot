import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_chroma import Chroma
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2


import facts

BASE = Path(__file__).parent
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DB_PATH = BASE / "chroma_db"
COLLECTION = "knowledge_base"
SCRAPED_PATH = BASE / "data" / "scraped_chunks.json"
MIN_PASSAGE_LENGTH = 120

class MiniLMEmbeddings(Embeddings):
    def __init__(self):
        self.model = ONNXMiniLM_L6_V2()

    def embed_documents(self, texts):
        return [
            embedding.tolist()
            for embedding in self.model(texts)
        ]

    def embed_query(self, text):
        return self.model.embed_query([text])[0].tolist()


STORY_TITLE_RULES = [
    re.compile(r"\bsuccess stor(?:y|ies)\b", re.IGNORECASE),
    re.compile(r"\bpersonal stor(?:y|ies)\b", re.IGNORECASE),
    re.compile(r"\bfarmer\b.*\bthrives?\b", re.IGNORECASE),
    re.compile(r"\bfrom .{3,60} to .{3,60}\b", re.IGNORECASE),
    re.compile(
        r"\b(?:livestock raiser|farmer)\b.*"
        r"\bbuilds?\b.*\bbrighter tomorrow\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bkeeping .{3,80}\blegacy\b", re.IGNORECASE),
]

STORY_TEXT_RULES = [
    re.compile(
        r"\b(?:she|he|they)\s+(?:says|shares|explains)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bpersonal journey\b", re.IGNORECASE),
    re.compile(r"\bsource of inspiration\b", re.IGNORECASE),
    re.compile(
        r"\binspiring?\s+(?:story|journey)\b",
        re.IGNORECASE,
    ),
]


CAR_RULES = [
    re.compile(r"\bCAR\b"),
    re.compile(r"\bCordillera\b", re.IGNORECASE),
    re.compile(r"\bBaguio\b", re.IGNORECASE),
    re.compile(r"\bBenguet\b", re.IGNORECASE),
]


OTHER_REGION_RULES = [
    re.compile(r"\bNCR\b", re.IGNORECASE),
    re.compile(r"\bNational Capital Region\b", re.IGNORECASE),
    re.compile(r"\bMetro Manila\b", re.IGNORECASE),
    re.compile(
        r"\bRegion\s+(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII|XIII)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bRegion\s+IV-A\b", re.IGNORECASE),
    re.compile(r"\bRegion\s+IV-B\b", re.IGNORECASE),
    re.compile(r"\bCALABARZON\b", re.IGNORECASE),
    re.compile(r"\bMIMAROPA\b", re.IGNORECASE),
    re.compile(r"\bBARMM\b", re.IGNORECASE),
    re.compile(r"\bBangsamoro\b", re.IGNORECASE),
    re.compile(r"\bCentral Luzon\b", re.IGNORECASE),
    re.compile(r"\bWestern Visayas\b", re.IGNORECASE),
    re.compile(r"\bEastern Visayas\b", re.IGNORECASE),
    re.compile(r"\bCentral Visayas\b", re.IGNORECASE),
    re.compile(r"\bDavao Region\b", re.IGNORECASE),
    re.compile(r"\bSOCCSKSARGEN\b", re.IGNORECASE),
    re.compile(r"\bZamboanga Peninsula\b", re.IGNORECASE),
    re.compile(r"\bCaraga\b", re.IGNORECASE),
    re.compile(r"\bIlocos Region\b", re.IGNORECASE),
    re.compile(r"\bCagayan Valley\b", re.IGNORECASE),
    re.compile(r"\bBicol Region\b", re.IGNORECASE),
    re.compile(r"\bNorthern Mindanao\b", re.IGNORECASE),
    re.compile(r"\bNegros Island Region\b", re.IGNORECASE),
]


def get_status(text):
    found = re.findall(
        r"\(Status:\s*([^)]+)\)",
        text,
        re.IGNORECASE,
    )
    return found[-1].strip() if found else ""


def get_last_checked(text):
    match = re.search(
        r"\(checked\s+([^)]+)\)",
        text,
        re.IGNORECASE,
    )
    return match.group(1).strip() if match else ""


def clean_context(text):
    text = str(text or "")

fact_records = facts.load_facts()
problems = facts.check_facts(fact_records, {c["id"] for c in chunks})
if problems:
    for problem in problems:
        print(f"Bad fact: {problem}")
    raise SystemExit(f"{len(problems)} problems in data/facts.json. Fix them and run the build again.")
print(f"Loaded {len(fact_records)} facts: " + ", ".join(f"{attribute} {count}" for attribute, count in sorted(facts.count_by_attribute(fact_records).items())))

documents = [
    Document(
        page_content=c["title"] + "\n" + c["text"],
        metadata={"id": c["id"], "section": c["section"], "title": c["title"], "status": get_status(c["text"]), "url": c.get("url", "")},
    )

    text = re.sub(
        r"(?m)^\s*\d{2}(?:\.\d+)*[A-Z]?\s+",
        "",
        text,
    )

    text = re.sub(
        r"\s*see\s+\d{2}(?:\.\d+[A-Z]?)*"
        r"(?:\s*(?:,|and)\s*\d{2}(?:\.\d+[A-Z]?)*)*\.?",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\(\s*see\s+[^)]*\)",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"(?m)^\s*(?:[-=]{3,}|>{1,})\s*$",
        "",
        text,
    )

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip(" \t\r\n-:;|")


def clean_title(title):
    return re.sub(
        r"^\s*\d{2}(?:\.\d+)*[A-Z]?\s+",
        "",
        str(title or ""),
    ).strip()


def is_success_story(chunk):
    title = clean_title(chunk.get("title", ""))
    text = clean_context(chunk.get("text", ""))

    # Explicit story indicators must appear in the title.
    if any(rule.search(title) for rule in STORY_TITLE_RULES):
        return True

    # Require at least two narrative signals in the passage.
    text_matches = sum(
        1 for rule in STORY_TEXT_RULES
        if rule.search(text)
    )

    return text_matches >= 2


def is_other_region(text):
    mentions_car = any(
        rule.search(text) for rule in CAR_RULES
    )

    if mentions_car:
        return False

    mentions_other_region = any(
        rule.search(text) for rule in OTHER_REGION_RULES
    )

    if not mentions_other_region:
        return False

    has_nationwide_wording = bool(
        re.search(
            r"\bnationwide\b"
            r"|\ball regions\b"
            r"|\bnationwide coverage\b"
            r"|\bthroughout the Philippines\b"
            r"|\bnational law\b"
            r"|\bRepublic Act No\.\s*\d+",
            text,
            re.IGNORECASE,
        )
    )

    denies_nationwide_scope = bool(
        re.search(
            r"\b(?:not|never)\s+(?:a\s+)?nationwide\b",
            text,
            re.IGNORECASE,
        )
)

    if has_nationwide_wording and not denies_nationwide_scope:
        return False

    regional_context_rules = [
        r"\b(?:event|activity|ceremony|training|distribution)"
        r"\b.{0,100}\b(?:held|conducted|organized|launched)"
        r"\b.{0,100}\b(?:in|at)\b",

        r"\b(?:regional field office|regional office)"
        r"\b.{0,100}\b(?:conducted|implemented|distributed|assisted)\b",

        r"\b(?:took|taking)\s+(?:their\s+)?oath\b"
        r".{0,150}\b(?:regional|extension)\s+office\b",

        r"\bregional wage order\b",
        r"\bwage order\b",
        r"\bminimum wage for workers in\b",
    ]

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in regional_context_rules
    )


def extract_amounts(text):
    amounts = re.findall(
        r"(?:PHP|₱)\s*([\d,]+(?:\.\d{1,2})?)",
        text,
        re.IGNORECASE,
    )

    percentages = re.findall(
        r"\b(\d+(?:\.\d+)?)\s*%",
        text,
    )

    normalized = set()

    for value in amounts:
        number = float(value.replace(",", ""))
        normalized.add(f"PHP:{number:g}")

    for value in percentages:
        number = float(value)
        normalized.add(f"PCT:{number:g}")

    return sorted(normalized)



def find_conflicts(chunks):
    from difflib import SequenceMatcher

    grouped = defaultdict(list)

    def normalize_for_comparison(text):
        text = clean_context(text).lower()

        # Replace numbers so different amounts do not reduce similarity.
        text = re.sub(
            r"\b\d+(?:[.,]\d+)*\b",
            " NUMBER ",
            text,
        )

        return re.sub(r"\s+", " ", text).strip()

    for chunk in chunks:
        agency = str(
            chunk.get("agency") or chunk.get("section") or ""
        ).strip().lower()

        topic = re.sub(
            r"\W+",
            " ",
            clean_title(chunk.get("title", "")).lower(),
        ).strip()

        cleaned_text = chunk.get("cleaned_text", "")
        values = extract_amounts(cleaned_text)

        if agency and topic and values and cleaned_text.strip():
            grouped[(agency, topic)].append({
                "id": chunk.get("id", ""),
                "date": get_last_checked(
                    chunk.get("text", "")
                ),
                "values": values,
                "text": normalize_for_comparison(cleaned_text),
                "agency": chunk.get("agency") or chunk.get("section", ""),
                "topic": clean_title(chunk.get("title", "")),
            })

    conflicts = []

    for entries in grouped.values():
        for first_index in range(len(entries)):
            for second_index in range(first_index + 1, len(entries)):
                first = entries[first_index]
                second = entries[second_index]

                similarity = SequenceMatcher(
                    None,
                    first["text"],
                    second["text"],
                ).ratio()

                # Only compare passages with nearly identical wording.
                if similarity < 0.75:
                    continue

                if first["values"] != second["values"]:
                    conflicts.append({
                        "ids": [first["id"], second["id"]],
                        "dates": [first["date"], second["date"]],
                        "agency": first["agency"],
                        "topic": first["topic"],
                        "first_values": first["values"],
                        "second_values": second["values"],
                        "similarity": round(similarity, 3),
                    })

    return conflicts


def prepare_chunks(hand_checked, scraped):
    documents = []
    flagged_ids = []
    story_counts = defaultdict(int)
    region_counts = defaultdict(int)
    retained_chunks = []

    excluded_stories = []
    excluded_regions = []

    combined = (
        [(chunk, False) for chunk in hand_checked]
        + [(chunk, True) for chunk in scraped]
    )

    for chunk, is_scraped in combined:
        raw_text = str(chunk.get("text", "") or "")
        cleaned_text = clean_context(raw_text)
        title = clean_title(chunk.get("title", ""))

        if len(cleaned_text) < MIN_PASSAGE_LENGTH:
            flagged_ids.append(chunk.get("id", ""))
            continue

        if is_scraped and is_success_story(chunk):
            agency = (
                chunk.get("agency")
                or chunk.get("section")
                or "Unknown"
            )
            story_counts[agency] += 1
            excluded_stories.append({
                "id": chunk.get("id", ""),
                "agency": agency,
                "title": title,
                "text": cleaned_text,
                "reason": "success_story",
            })
            continue

        if is_scraped and is_other_region(
            title + "\n" + cleaned_text
        ):
            agency = (
                chunk.get("agency")
                or chunk.get("section")
                or "Unknown"
            )
            region_counts[agency] += 1
            excluded_regions.append({
                "id": chunk.get("id", ""),
                "agency": agency,
                "title": title,
                "text": cleaned_text,
                "reason": "other_region",
            })
            continue

        metadata = {
            "id": chunk.get("id", ""),
            "section": chunk.get("section", ""),
            "title": title,
            "status": get_status(raw_text),
            "url": chunk.get("url", ""),
            "last_checked": get_last_checked(raw_text),
        }

        documents.append(
            Document(
                page_content=title + "\n" + cleaned_text,
                metadata=metadata,
            )
        )

        retained = dict(chunk)
        retained["cleaned_text"] = cleaned_text
        retained_chunks.append(retained)

    return {
        "documents": documents,
        "flagged_ids": flagged_ids,
        "story_counts": dict(story_counts),
        "region_counts": dict(region_counts),
        "excluded_stories": excluded_stories,
        "excluded_regions": excluded_regions,
        "conflicts": find_conflicts(retained_chunks),
    }


def build_index():
    with open(
        BASE / "data" / "chunks.json",
        encoding="utf-8",
    ) as file:
        hand_checked = json.load(file)

    scraped = []

    if SCRAPED_PATH.exists():
        with open(SCRAPED_PATH, encoding="utf-8") as file:
            scraped = json.load(file)

    print(
        f"Loaded {len(hand_checked)} hand-checked chunks "
        f"and {len(scraped)} extracted chunks."
    )

    result = prepare_chunks(hand_checked, scraped)
    documents = result["documents"]

    print(f"Retained passages: {len(documents)}")
    print(
        "Short or empty passages flagged:",
        len(result["flagged_ids"]),
    )
    print("Flagged IDs:", result["flagged_ids"])
    print(
        "Success-story exclusions by agency:",
        result["story_counts"],
    )
    print(
        "Other-region exclusions by agency:",
        result["region_counts"],
    )
    print(f"Total conflicts detected: {len(result['conflicts'])}")

    for conflict in result["conflicts"]:
        print(
            "CONFLICT:",
            conflict["agency"],
            "|",
            conflict["topic"],
            "| IDs:",
            conflict["ids"],
            "| Dates:",
            conflict["dates"],
            "| Values:",
            conflict["first_values"],
            "vs",
            conflict["second_values"],
        )

    shutil.rmtree(DB_PATH, ignore_errors=True)

    embeddings =  MiniLMEmbeddings()

    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        ids=[
            document.metadata["id"]
            for document in documents
        ],
        collection_name=COLLECTION,
        persist_directory=str(DB_PATH),
    )

    print(
        "Done. The collection has "
        f"{len(vector_store.get()['ids'])} passages."
    )


if __name__ == "__main__":
    build_index()
