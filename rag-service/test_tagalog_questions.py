"""Tagalog question words in the facts (saan, sino, gaano katagal)."""
from test_facts import ask, fact


# Tagalog question words say what is asked too. Without them "Saan ang opisina ng TESDA sa La
# Trinidad?" asked for no attribute and got the fee, office and requirements facts together.
TESDA_OFFICE = dict(id="F060", entity="TESDA scholarships", aliases=["TESDA"], attribute="office",
                    value="TESDA Benguet Provincial Office, La Trinidad", scope="Benguet", source_id="K005")
TESDA_FEE = dict(TESDA_OFFICE, id="F059", attribute="fee", value="Free training")


def test_saan_asks_for_the_office_only():
    text, _ = ask("Saan ang opisina ng TESDA sa La Trinidad?", [fact(**TESDA_FEE), fact(**TESDA_OFFICE)])

    assert text.startswith("Office") and "Free training" not in text


def test_magkano_still_asks_for_the_fee():
    text, _ = ask("Magkano ang TESDA?", [fact(**TESDA_FEE), fact(**TESDA_OFFICE)])

    assert text.startswith("Fee") and "La Trinidad" not in text


def test_sino_asks_who_can_apply():
    who = fact(**dict(TESDA_OFFICE, id="F061", attribute="eligibility", value="Filipinos 15 and older"))

    text, _ = ask("Sino ang puwedeng sumali sa TESDA?", [fact(**TESDA_FEE), who])

    assert text.startswith("Eligibility") and "Free training" not in text


def test_gaano_katagal_asks_for_the_processing_time():
    time_fact = fact(**dict(TESDA_OFFICE, id="F062", attribute="processing_time", value="About 2 weeks"))

    text, _ = ask("Gaano katagal ang proseso ng TESDA?", [fact(**TESDA_FEE), time_fact])

    assert text.startswith("Processing time") and "Free training" not in text
