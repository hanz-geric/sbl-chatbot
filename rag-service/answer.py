import re

import retrieval
from generator import NO_RESULTS_REPLY, clean_context


def answer(question):
    results = retrieval.search(question)

    if not results:
        return NO_RESULTS_REPLY, [], "no_match"

    text = clean_context(results[0].page_content)
    sources = []

    for doc in results:
        content = doc.page_content
        url = doc.metadata.get("url", "")

        if not url:
            urls = re.findall(r"https?://\S+", content)
            cleaned_urls = []

            for item in urls:
                item = item.rstrip(".,;]")

                while item.endswith(")") and item.count(")") > item.count("("):
                    item = item[:-1]

                cleaned_urls.append(item)

            url = " and ".join(dict.fromkeys(cleaned_urls))

        source = {
            "title": doc.metadata["title"],
            "status": doc.metadata.get("status", ""),
            "url": url,
        }

        if source["title"] not in [item["title"] for item in sources]:
            sources.append(source)

    return text, sources, "answer"
