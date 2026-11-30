from build_index import (
    clean_context,
    find_conflicts,
    get_last_checked,
    is_other_region,
    is_story_passage,
)


def test_clean_context_removes_status_references_and_section_numbers():
    text = "01.6 BIR Tax Registration > When to register\nRegister on or before the first sale. (Status: VERIFIED, see 01.7)"
    cleaned = clean_context(text)
    assert "Status" not in cleaned
    assert "see 01.7" not in cleaned
    assert cleaned.startswith("BIR Tax Registration")


def test_empty_after_cleaning_is_reported():
    assert clean_context("1. How do I register my business? \u2192 See 01.1.") == ""


def test_success_story_is_left_out_but_faq_is_kept():
    assert is_story_passage({"title": "Success story", "text": "She says the loan changed her farm."})
    assert not is_story_passage({"title": "Program FAQ", "text": "The application fee is PHP 500."})


def test_sb_corp_advisory_is_left_out_but_loan_faq_is_kept():
    assert is_story_passage({
        "agency": "SB Corp",
        "title": "ADVISORY: Customer Relations Management Unit",
        "text": "The unit will be temporarily unavailable on August 25.",
    })
    assert not is_story_passage({
        "agency": "SB Corp",
        "title": "Loan FAQ",
        "text": "Apply online at app.sbcorp.ph.",
    })


def test_last_checked_date_is_read():
    assert get_last_checked("Source: https://example.com (checked 2026-11-23)") == "2026-11-23"


def test_other_region_is_left_out_but_car_is_kept():
    assert is_other_region({"title": "Wage Order", "text": "NCR daily wage is PHP 645."})
    assert not is_other_region({"title": "Wage Order", "text": "The CAR daily wage is PHP 420."})


def test_different_topics_with_amounts_are_not_conflicts():
    chunks = [
        {"id": "A", "agency": "DBP", "title": "Aquaculture loan", "text": "Up to PHP 15,000,000."},
        {"id": "B", "agency": "DBP", "title": "Swine loan", "text": "Up to PHP 25,000,000."},
    ]
    assert find_conflicts(chunks) == []


def test_same_topic_passages_with_different_amounts_are_reported():
    chunks = [
        {"id": "A", "agency": "DTI", "title": "DTI city business name fee", "text": "The fee is PHP 500 (checked 2026-11-20)."},
        {"id": "B", "agency": "DTI", "title": "DTI city business name fee", "text": "The fee is PHP 600 (checked 2026-11-29)."},
    ]
    conflicts = find_conflicts(chunks)
    assert len(conflicts) == 1
    assert conflicts[0]["id"] == "A"
    assert conflicts[0]["other_id"] == "B"
