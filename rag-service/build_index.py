import json
import re
import shutil
from pathlib import Path

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

import facts

BASE = Path(__file__).parent
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DB_PATH = BASE / "chroma_db"
COLLECTION = "knowledge_base"
SCRAPED_PATH = BASE / "data" / "scraped_chunks.json"


def get_status(text):
    found = re.findall(r"\(Status: ([^)]*)\)", text)
    return found[-1] if found else ""


with open(BASE / "data" / "chunks.json", encoding="utf-8") as f:
    hand_checked = json.load(f)
scraped = []
if SCRAPED_PATH.exists():
    with open(SCRAPED_PATH, encoding="utf-8") as f:
        scraped = json.load(f)
chunks = hand_checked + scraped
print(f"Loaded {len(hand_checked)} hand-checked chunks and {len(scraped)} extracted chunks")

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

print(f"Done. The collection has {len(vector_store.get()['ids'])} chunks ({len(hand_checked)} hand-checked + {len(scraped)} extracted).")