from clean import clean_context
from generator import NO_RESULTS_REPLY
from retrieval import search


def unique_sources(results):
    """One source per title: several passages often come from the same section."""
    sources = []
    seen = set()
    for doc in results:
        title = doc.metadata["title"]
        if title not in seen:
            seen.add(title)
            sources.append({"title": title, "status": doc.metadata["status"], "url": doc.metadata.get("url", "")})
    return sources


def answer(question):
    """Answer a question from the knowledge base.

    Returns (text, sources, kind), where kind is "answer" or "no_match". The answer is the
    best passage as written: there is no model (see issue #48).
    """
    results = search(question)
    if not results:
        return NO_RESULTS_REPLY, [], "no_match"
    return clean_context(results[0].page_content), unique_sources(results), "answer"
