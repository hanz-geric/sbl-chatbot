
from types import SimpleNamespace

import answer


def make_doc(chunk_id, title, content, status="VERIFIED", url=""):
    return SimpleNamespace(
        page_content=content,
        metadata={
            "id": chunk_id,
            "title": title,
            "status": status,
            "url": url,
        },
    )


def test_empty_results_return_no_match(monkeypatch):
    monkeypatch.setattr(answer.retrieval, "search", lambda question: [])

    text, sources, kind = answer.answer("Hello!")

    assert kind == "no_match"
    assert text == answer.NO_RESULTS_REPLY
    assert sources == []


def test_first_hand_checked_passage_is_the_answer(monkeypatch):
    first = make_doc(
        "K001",
        "Business Registration",
        "DTI registration is required for a sole proprietorship.",
    )
    second = make_doc(
        "K002",
        "Business Permits",
        "A Mayor's Permit is required to operate locally.",
    )

    monkeypatch.setattr(
        answer.retrieval,
        "search",
        lambda question: [first, second],
    )

    text, sources, kind = answer.answer("How do I register?")

    assert kind == "answer"
    assert text == "DTI registration is required for a sole proprietorship."
    assert sources == [
        {"title": "Business Registration", "status": "VERIFIED", "url": ""},
        {"title": "Business Permits", "status": "VERIFIED", "url": ""},
    ]


def test_first_extracted_passage_is_the_answer_with_url(monkeypatch):
    extracted = make_doc(
        "S00001",
        "DTI Business Name Registration",
        "Register your business name through the DTI online portal.",
        "VERIFIED, AUTO-EXTRACTED",
        "https://www.dti.gov.ph/business-name-registration/",
    )

    monkeypatch.setattr(
        answer.retrieval,
        "search",
        lambda question: [extracted],
    )

    text, sources, kind = answer.answer(
        "How do I register my business name?"
    )

    assert kind == "answer"
    assert text == "Register your business name through the DTI online portal."
    assert sources == [
        {
            "title": "DTI Business Name Registration",
            "status": "VERIFIED, AUTO-EXTRACTED",
            "url": "https://www.dti.gov.ph/business-name-registration/",
        }
    ]


def test_status_tags_are_removed_from_answer(monkeypatch):
    passage = make_doc(
        "K001",
        "Business Registration",
        "DTI registration is required. (Status: VERIFIED, INTERVIEW-DERIVED)",
    )

    monkeypatch.setattr(
        answer.retrieval,
        "search",
        lambda question: [passage],
    )

    text, sources, kind = answer.answer("How do I register?")

    assert kind == "answer"
    assert "DTI registration is required." in text
    assert "(Status:" not in text


def test_duplicate_sources_are_listed_only_once(monkeypatch):
    first = make_doc(
        "K001",
        "Business Registration",
        "DTI registration is required for sole proprietorships.",
    )
    second = make_doc(
        "K002",
        "Business Registration",
        "Register your business name with the DTI.",
    )

    monkeypatch.setattr(
        answer.retrieval,
        "search",
        lambda question: [first, second],
    )

    text, sources, kind = answer.answer("How do I register?")

    assert kind == "answer"
    assert len(sources) == 1
    assert sources[0]["title"] == "Business Registration"
