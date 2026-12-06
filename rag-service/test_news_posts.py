"""Undated news posts are left out of the index (#71, second rule).

build_index imports LangChain. Where LangChain is installed it is used as it is; only where it is
missing do the three imports get stand-ins. Replacing parts of the real library would break
test_retrieval.py, which loads the real embedding model in the same test run.
"""
import sys
from types import ModuleType

try:
    import langchain_chroma  # noqa: F401
    import langchain_core.documents  # noqa: F401
    import langchain_huggingface  # noqa: F401
except ImportError:
    for name in ["langchain_core", "langchain_core.documents", "langchain_huggingface", "langchain_chroma"]:
        sys.modules[name] = ModuleType(name)

    class Document:
        def __init__(self, page_content, metadata):
            self.page_content, self.metadata = page_content, metadata

    sys.modules["langchain_core.documents"].Document = Document
    sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = object
    sys.modules["langchain_chroma"].Chroma = object

import build_index  # noqa: E402


def chunk(id, title, text, url, agency="DA"):
    return {"id": id, "section": agency, "agency": agency, "title": title, "text": text, "url": url}


NEWS = [chunk("S1", "AGRINegosyo helps fishermen rebuild his livelihood after typhoon devastation",
              "The couple is grateful for the loan, he said, selling fish in Tanjay City.",
              "https://acpc.gov.ph/agrinegosyo-helps-fishermen-rebuild-his-livelihood-after-typhoon-devastation/"),
        chunk("S2", "AGRINegosyo helps fishermen rebuild his livelihood after typhoon devastation",
              "They earn P1,000 to P3,000 daily selling fresh fish.",
              "https://acpc.gov.ph/agrinegosyo-helps-fishermen-rebuild-his-livelihood-after-typhoon-devastation/")]


def indexed_ids(scraped):
    return [doc.metadata["id"] for doc in build_index.prepare_chunks([], scraped)["documents"]]


def test_an_undated_news_post_about_elsewhere_is_left_out_with_every_chunk():
    assert indexed_ids(NEWS) == []


def test_a_feature_story_is_left_out():
    feature = chunk("S3", "Amor's Newfound Love for Farming", "Amor grows vegetables in Laguna.",
                    "https://ati2.da.gov.ph/ati-main/content/features/amors-newfound-love-farming")

    assert indexed_ids([feature]) == []


def test_a_news_post_that_mentions_the_region_is_kept():
    local = chunk("S4", "DTI holds trade fair for Benguet coffee producers in La Trinidad",
                  "Benguet coffee producers joined the fair.",
                  "https://dti.gov.ph/dti-holds-trade-fair-for-benguet-coffee-producers-in-la-trinidad/", agency="DTI")

    assert indexed_ids([local]) == ["S4"]


def test_a_program_page_with_sections_is_kept():
    program = chunk("S5", "Agri-Negosyo Loan Program > Application requirements for MSEs and Organizations",
                    "Submit a letter of intent and a business plan.",
                    "https://acpc.gov.ph/agri-negosyo-loan-program-anyo/")

    assert indexed_ids([program]) == ["S5"]


def test_a_page_whose_address_is_not_its_title_is_kept():
    ids = chunk("S6", "List of Valid IDs", "Passport, driver's license, UMID.",
                "https://www.sss.gov.ph/required-id-cards-and-documents-for-the-issuance-of-ss-number/", agency="SSS")

    assert indexed_ids([ids]) == ["S6"]


def test_a_pdf_or_upload_is_kept():
    # A PDF with a real heading; a file-name title is #109's rule (test_leaflets.py), not this one.
    brochure = chunk("S7", "KAYA Loan Program > Magkano ang maaaring hiramin", "Up to PHP 300,000.",
                     "https://acpc.gov.ph/wp-content/uploads/KAYA-brochure-Nov2026.pdf")

    assert indexed_ids([brochure]) == ["S7"]


def test_news_posts_are_counted_with_the_press_releases():
    result = build_index.prepare_chunks([], NEWS)

    assert result["press_counts"] == {"DA": 2}
