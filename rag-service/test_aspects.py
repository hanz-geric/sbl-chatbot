"""The chunk that holds what was asked comes first (#107)."""
import pytest

from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401

NEW = passage("K047", "02.3 Documentary requirements for a new business permit in Baguio City (Mayor's Permit)",
              "For a new business permit in Baguio bring the barangay clearance.", section="02.3")
RENEWAL = passage("K052", "02.5 Renewal", "Renew the Baguio business permit from January 1 to 20.", section="02.5")
WHEN = passage("K018", "01.6 BIR Tax Registration > When to register",
               "Register with the BIR before you start the business.", section="01.6")
HOW = passage("K022", "01.6 BIR Tax Registration > Where to register",
              "Register with the BIR online through ORUS.", section="01.6")
CHECKLIST = passage("K226", "18.1 Business-type checklists > Sari-sari store in Baguio City",
                    "Steps for a sari-sari store in Baguio City.", section="18.1")
RISE_UP = passage("S00081", "RISE UP TINDAHAN", "A loan for sari-sari store owners from SB Corp.", section="SB Corp")


@pytest.fixture(autouse=True)
def index_holds_these_pages(monkeypatch):
    # Baguio's own pages must be in the index, or #87 declines "no page for Baguio".
    monkeypatch.setattr(answer_module, "all_docs", [NEW, RENEWAL, WHEN, HOW, CHECKLIST, RISE_UP])


def first_source(question):
    return answer_module.answer_with_path(question)[1][0]["title"]


def test_a_renewal_question_answers_from_the_renewal_chunk(found):
    found([NEW, RENEWAL])

    assert first_source("Kailan ang deadline ng pag-renew ng business permit sa Baguio?") == "02.5 Renewal"


def test_a_new_permit_question_still_answers_from_the_new_permit_chunk(found):
    found([RENEWAL, NEW])

    assert first_source("What do I need for a new business permit in Baguio?").startswith("02.3 Documentary")


def test_a_how_question_does_not_answer_from_the_when_chunk(found):
    found([WHEN, HOW])

    assert first_source("How do I register with the BIR?") == "01.6 BIR Tax Registration > Where to register"


def test_a_when_question_still_answers_from_the_when_chunk(found):
    found([HOW, WHEN])

    assert first_source("When should a new business register with the BIR?") == "01.6 BIR Tax Registration > When to register"


def test_a_loan_question_answers_from_a_loan_page(found):
    found([CHECKLIST, RISE_UP])

    assert first_source("May sari-sari store ako, may loan ba para sa akin?") == "RISE UP TINDAHAN"


def test_a_question_naming_no_aspect_keeps_the_search_order(found):
    found([CHECKLIST, RISE_UP])

    assert first_source("What do I need for a sari-sari store in Baguio?").startswith("18.1 Business-type")


def test_chunks_are_reordered_never_removed():
    pairs = [(NEW, 0.4), (RENEWAL, 0.6)]

    kept = answer_module.for_aspect("How do I renew my business permit?", pairs)

    assert [doc.metadata["id"] for doc, _ in kept] == ["K052", "K047"]


def test_a_question_asking_several_things_keeps_the_search_order(found):
    first = passage("K012", "01.2 DTI registration", "Register your business name with DTI.")
    found([first, passage("K013", "01.3 Renewal", "Renew your DTI registration every five years.")])

    assert first_source("How do I register with DTI and renew it?") == "01.2 DTI registration"


def test_a_how_question_prefers_the_heading_that_gives_the_method(found):
    intro = passage("K017", "01.6 BIR Tax Registration", "Every business must register with the BIR.", section="01.6")
    found([WHEN, intro, HOW])

    assert first_source("How do I register with the BIR?") == "01.6 BIR Tax Registration > Where to register"
