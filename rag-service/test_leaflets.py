"""Leaflet chunks whose titles are file names are left out of the index (#109)."""
import test_news_posts  # noqa: F401  (gives build_index's LangChain imports stand-ins where needed)
import build_index


def chunk(id, title, url, agency="DA", text="Requirements: valid ID, business plan and a letter of intent."):
    return {"id": id, "section": agency, "agency": agency, "title": title, "text": text, "url": url}


LEAFLETS = [
    chunk("S1", "UPDATED as of 23Jun2026_ANYO (Trifold Brochure (EU))", "https://acpc.gov.ph/wp-content/uploads/ANYO-brochure-Nov2026.pdf"),
    chunk("S2", "draft brochure_KAYA", "https://acpc.gov.ph/wp-content/uploads/KAYA-brochure-Nov2026.pdf"),
    chunk("S3", "CFID brochure 2 09072026", "https://www.dbp.ph/wp-content/uploads/2026/11/CFID-brochure-2-09072026.pdf", "DBP"),
    chunk("S4", "DBP Forest Brochure", "https://www.dbp.ph/wp-content/uploads/2026/10/DBP-Forest-Brochure.pdf", "DBP"),
    chunk("S5", "flyer eopt", "https://bir-cdn.bir.gov.ph/BIR/pdf/flyer-eopt.pdf", "BIR"),
]


def kept(scraped):
    return [doc.metadata["id"] for doc in build_index.prepare_chunks([], scraped)["documents"]]


def test_a_pdf_whose_title_is_a_file_name_is_left_out():
    assert kept(LEAFLETS) == []


def test_leaflets_are_counted_by_agency():
    assert build_index.prepare_chunks([], LEAFLETS)["leaflet_counts"] == {"DA": 2, "DBP": 2, "BIR": 1}


def test_a_pdf_with_a_real_heading_is_kept():
    guide = chunk("S6", "RISE UP TINDAHAN > Who can apply", "https://sbcorp.gov.ph/wp-content/uploads/rise-up.pdf", "SB Corp")

    assert kept([guide]) == ["S6"]


def test_a_web_page_that_mentions_a_brochure_is_kept():
    page = chunk("S7", "Download the RISE UP brochure", "https://sbcorp.gov.ph/rise-up/", "SB Corp")

    assert kept([page]) == ["S7"]


def test_a_hand_checked_passage_is_never_left_out():
    hand = {"id": "K900", "section": "05.1", "title": "05.1 Loan brochure_notes", "text": "SB Corp RISE UP loans up to PHP 300,000."}

    assert [doc.metadata["id"] for doc in build_index.prepare_chunks([hand], [])["documents"]] == ["K900"]


def test_the_title_rule_names_what_makes_a_file_name():
    for title in ["UPDATED as of 23Jun2026_ANYO (Trifold Brochure (EU))", "draft brochure_KAYA", "BuYANIhan Brochure 09072026",
                  "AgriNegosyo Brochure 2", "flyer eopt", "CDA PCA CFIDP Pamphlet", "Guide_v2.pdf"]:
        assert build_index.is_file_name_title(title), title
    for title in ["RISE UP TINDAHAN", "Business permit in Itogon, Benguet", "List of Valid IDs", "Agri-Negosyo Loan Program > Requirements"]:
        assert not build_index.is_file_name_title(title), title
