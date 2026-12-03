import json
import re
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

import facts
from clean import clean_context

BASE = Path(__file__).parent
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DB_PATH = BASE / "chroma_db"
COLLECTION = "knowledge_base"
SCRAPED_PATH = BASE / "data" / "scraped_chunks.json"
MIN_PASSAGE_LENGTH = 120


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


# An agency notice that a service is briefly unavailable answers no question and goes stale
# (#51). The title alone is not enough: TESDA posts course requirements under "ANNOUNCEMENT".
NOTICE_TITLE_RULES = [
    re.compile(r"^\s*(?:ADVISORY|ANNOUNCEMENT|NOTICE)\b[:\s]", re.IGNORECASE),
]

NOTICE_TEXT_RULES = [
    re.compile(r"\btemporarily\s+unavailable\b", re.IGNORECASE),
    re.compile(r"\bwill\s+be\s+unavailable\b", re.IGNORECASE),
    re.compile(r"\bno\s+transactions\s+will\b", re.IGNORECASE),
    re.compile(r"\b(?:office|branch|unit)\s+(?:will\s+be\s+)?closed\b", re.IGNORECASE),
    re.compile(r"\bsuspension\s+of\s+(?:services|operations)\b", re.IGNORECASE),
]


# The crawler also captured page furniture: navigation boilerplate, month archive pages and
# lists of "Read More" teasers. None of it answers a question, and shown as an answer it is
# visibly broken (#71).
CHROME_RULES = [
    re.compile(r"Search \(Combination \+ S\)", re.IGNORECASE),
    re.compile(r"Shortcut for search page", re.IGNORECASE),
    re.compile(r"Menu GOVPH", re.IGNORECASE),
    re.compile(r"click the close the button", re.IGNORECASE),
]
MONTH_TITLE = re.compile(
    r"^(?:January|February|March|April|May|June|July|August|September|October|November|December)\s*$",
    re.IGNORECASE,
)
# A teaser list needs both: the SSS loans page has several "Read More" links but describes
# each loan, so a press dateline is what separates a news listing from a product index.
READ_MORE = re.compile(r"Read More", re.IGNORECASE)
DATELINE = re.compile(r"Posted on \w+ \d{1,2}, \d{4}")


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


def is_service_notice(chunk):
    """An ADVISORY-style heading about a service being briefly unavailable."""
    title = clean_title(chunk.get("title", ""))
    text = clean_context(chunk.get("text", ""))

    if not any(rule.search(title) for rule in NOTICE_TITLE_RULES):
        return False

    return any(rule.search(text) for rule in NOTICE_TEXT_RULES)


def is_press_release(chunk):
    """A dated news item about somewhere else (#71).

    Every one of the 36 dated passages in the index was news from another province, and not
    one mentioned the region, so the region decides. Fee wording does not: eight of them
    carried a peso amount only because the news was about money being handed out.
    """
    text = str(chunk.get("title", "") or "") + " " + str(chunk.get("text", "") or "")
    if not DATELINE.search(text):
        return False
    return not any(rule.search(text) for rule in CAR_RULES)


# A news post with no "Posted on" line (#71, second rule). On the agency sites the crawler read, a
# news post lives at a web address that is its own headline ("/agrinegosyo-helps-fishermen-
# rebuild-his-livelihood-after-typhoon-devastation/") or in ATI's features and articles section,
# and its title has no "Topic > Page" sections. Program pages have sections ("Agri-Negosyo Loan
# Program > Application requirements") and short addresses, and PDFs are documents, not posts.
NEWS_SECTION = re.compile(r"/content/(?:features|article)/")


def looks_like_news_post(title, url):
    path = urlparse(str(url or "")).path
    if " > " in title or path.lower().endswith(".pdf") or "/wp-content/" in path or "/files/" in path:
        return False
    if NEWS_SECTION.search(path):
        return True
    parts = [part for part in path.strip("/").split("/") if part]
    if len(parts) != 1 or parts[0].count("-") < 5:
        return False
    # The address is the headline: most of its words are in the title. "List of Valid IDs" at
    # "/required-id-cards-and-documents-for-the-issuance-of-ss-number/" is a page, not a post.
    words = parts[0].lower().split("-")
    title_words = set(re.findall(r"[a-z0-9]+", title.lower()))
    return sum(word in title_words for word in words) >= 0.6 * len(words)


def news_post_titles(scraped):
    """(agency, title) of every undated news post about somewhere else, judged over the whole article."""
    articles = defaultdict(lambda: {"text": "", "url": ""})
    for chunk in scraped:
        key = (chunk.get("agency") or chunk.get("section") or "", clean_title(chunk.get("title", "")))
        articles[key]["text"] += " " + str(chunk.get("title", "") or "") + " " + str(chunk.get("text", "") or "")
        articles[key]["url"] = articles[key]["url"] or chunk.get("url", "")
    return {key for key, article in articles.items()
            if looks_like_news_post(key[1], article["url"])
            and not any(rule.search(article["text"]) for rule in CAR_RULES)}


# A leaflet whose title is its file name (#109). The crawler kept a PDF's file name as the title
# ("UPDATED as of 23Jun2026_ANYO (Trifold Brochure (EU))", "draft brochure_KAYA", "CFID brochure 2
# 09072026"), and the text under it is leaflet fragments that crowd out real pages: a sari-sari
# loan question got the ACPC trifold instead of SB Corp's RISE UP TINDAHAN page. Only extracted PDFs
# are judged, so a web page that mentions a brochure is kept, and so is every hand-checked passage.
FILE_NAME_TITLE = re.compile(
    r"_"                                                   # an underscore run: ANYO_..., brochure_KAYA
    r"|\b\d{1,2}(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\d{4}\b"  # 23Jun2026
    r"|\b\d{8}\b"                                          # 09072026
    r"|^\s*(?:draft|updated as of)\b"                      # draft brochure, UPDATED as of
    r"|\b(?:brochure|trifold|leaflet|flyer|pamphlet)\b"    # the kind of document, not a heading
    r"|\.(?:pdf|docx?|pptx?)\b",                           # an extension
    re.IGNORECASE)


def is_file_name_title(title):
    return " > " not in title and bool(FILE_NAME_TITLE.search(title))


def is_leaflet(chunk):
    return (urlparse(str(chunk.get("url", "") or "")).path.lower().endswith(".pdf")
            and is_file_name_title(str(chunk.get("title", "") or "")))


def is_page_furniture(chunk):
    """Navigation boilerplate, a month archive page, or a list of news teasers (#71)."""
    text = str(chunk.get("text", "") or "")
    if any(rule.search(text) for rule in CHROME_RULES):
        return True
    if MONTH_TITLE.match(str(chunk.get("title", "") or "").strip()):
        return True
    return len(READ_MORE.findall(text)) >= 2 and bool(DATELINE.search(text))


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
    furniture_counts = defaultdict(int)
    press_counts = defaultdict(int)
    leaflet_counts = defaultdict(int)
    region_counts = defaultdict(int)
    retained_chunks = []

    excluded_stories = []
    excluded_regions = []

    # The crawler splits an article across passages and only one chunk carries the dateline,
    # so every chunk of a press release's title goes with it (#71).
    press_titles = {
        (chunk.get("agency") or chunk.get("section") or "", clean_title(chunk.get("title", "")))
        for chunk in scraped
        if is_press_release(chunk)
    } | news_post_titles(scraped)

    combined = (
        [(chunk, False) for chunk in hand_checked]
        + [(chunk, True) for chunk in scraped]
    )

    for chunk, is_scraped in combined:
        raw_text = str(chunk.get("text", "") or "")
        cleaned_text = clean_context(raw_text)
        title = clean_title(chunk.get("title", ""))

        # Short passages are reported for #51 to rewrite, but they still answer questions,
        # so only the ones that cleaning leaves empty are kept out of the index.
        if len(cleaned_text) < MIN_PASSAGE_LENGTH:
            flagged_ids.append(chunk.get("id", ""))

        if not cleaned_text.strip():
            continue

        if is_scraped and is_leaflet(chunk):
            agency = chunk.get("agency") or chunk.get("section") or "Unknown"
            leaflet_counts[agency] += 1
            excluded_stories.append({"id": chunk.get("id", ""), "agency": agency, "title": title,
                                     "text": cleaned_text, "reason": "leaflet"})
            continue

        same_article = (chunk.get("agency") or chunk.get("section") or "", title) in press_titles
        if is_scraped and (is_page_furniture(chunk) or is_press_release(chunk) or same_article):
            agency = chunk.get("agency") or chunk.get("section") or "Unknown"
            if is_page_furniture(chunk):
                furniture_counts[agency] += 1
                reason = "page_furniture"
            else:
                press_counts[agency] += 1
                reason = "press_release"
            excluded_stories.append({"id": chunk.get("id", ""), "agency": agency, "title": title,
                                     "text": cleaned_text, "reason": reason})
            continue

        if is_scraped and (is_success_story(chunk) or is_service_notice(chunk)):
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
        "furniture_counts": dict(furniture_counts),
        "press_counts": dict(press_counts),
        "leaflet_counts": dict(leaflet_counts),
        "region_counts": dict(region_counts),
        "excluded_stories": excluded_stories,
        "excluded_regions": excluded_regions,
        "conflicts": find_conflicts(retained_chunks),
    }


def left_out_ids(result):
    """Ids kept out of the index: stories, other-region passages and empty ones."""
    return {chunk["id"] for chunk in result["excluded_stories"] + result["excluded_regions"]} | set(result["flagged_ids"])


def check_facts_against_index(result, records):
    """Check data/facts.json against what this build indexed (see #58)."""
    indexed = {document.metadata["id"] for document in result["documents"]}
    left_out = left_out_ids(result)
    return facts.check_facts(records, indexed | left_out, left_out)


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
    hand_checked_kept = sum(1 for document in documents if document.metadata["id"].startswith("K"))
    extracted_kept = len(documents) - hand_checked_kept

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
        "Page-furniture exclusions by agency:",
        result["furniture_counts"],
    )
    print(
        "Press-release exclusions by agency:",
        result["press_counts"],
    )
    print(
        "Leaflet exclusions by agency:",
        result["leaflet_counts"],
    )
    print(
        "Other-region exclusions by agency:",
        result["region_counts"],
    )
    print(f"Total conflicts detected: {len(result['conflicts'])}")

    fact_records = facts.load_facts()
    problems = check_facts_against_index(result, fact_records)
    if problems:
        for problem in problems:
            print(f"Bad fact: {problem}")
        raise SystemExit(f"{len(problems)} problems in data/facts.json. Fix them and run the build again.")
    print(
        f"Loaded {len(fact_records)} facts: "
        + ", ".join(f"{attribute} {count}" for attribute, count in sorted(facts.count_by_attribute(fact_records).items()))
    )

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

    embeddings = HuggingFaceEmbeddings(model_name=EMBED_MODEL)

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

    stories = sum(result["story_counts"].values())
    furniture = sum(result["furniture_counts"].values())
    press = sum(result["press_counts"].values())
    regions = sum(result["region_counts"].values())
    leaflets = sum(result["leaflet_counts"].values())
    print(
        f"Done. The collection has {len(vector_store.get()['ids'])} passages "
        f"({hand_checked_kept} hand-checked + {extracted_kept} extracted; "
        f"{stories} stories, {furniture} page-furniture, {press} press releases, {leaflets} leaflet and "
        f"{regions} other-region passages left out, "
        f"{len(result['flagged_ids'])} passages flagged, {len(result['conflicts'])} conflicts)."
    )


if __name__ == "__main__":
    build_index()
