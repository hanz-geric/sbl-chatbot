import facts


def fact(**changes):
    record = {
        "id": "F001",
        "entity": "DTI business name registration",
        "aliases": ["DTI business name", "BNRS"],
        "attribute": "fee",
        "value": "PHP 500 (city/municipal scope) plus PHP 30 documentary stamp tax",
        "scope": "nationwide",
        "source_id": "K005",
        "checked": "2026-11-29",
    }
    record.update(changes)
    return record


def test_valid_fact_passes():
    problems = facts.check_facts([fact()], {"K005"})

    assert problems == []


def test_unknown_source_id_fails():
    problems = facts.check_facts([fact(source_id="K999")], {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]
    assert "K999" in problems[0]


def test_left_out_source_id_fails():
    problems = facts.check_facts([fact()], {"K005"}, {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]
    assert "left out" in problems[0]


def test_unknown_attribute_fails():
    problems = facts.check_facts([fact(attribute="cost")], {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]
    assert "cost" in problems[0]


def test_unknown_scope_fails():
    problems = facts.check_facts([fact(scope="Manila")], {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]
    assert "Manila" in problems[0]


def test_checked_that_is_not_a_date_fails():
    problems = facts.check_facts([fact(checked="November 2026")], {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]
    assert "November 2026" in problems[0]


def test_repeated_id_fails():
    problems = facts.check_facts([fact(), fact(attribute="validity", value="5 years")], {"K005"})

    assert len(problems) == 1
    assert "F001" in problems[0]


def test_duplicate_entity_attribute_scope_fails():
    problems = facts.check_facts([fact(), fact(id="F002", value="PHP 200 (barangay scope)")], {"K005"})

    assert len(problems) == 1
    assert "F002" in problems[0]
    assert "DTI business name registration" in problems[0]


def test_count_by_attribute_counts_only_attributes_in_use():
    counts = facts.count_by_attribute([fact(), fact(id="F002", attribute="validity", value="5 years"), fact(id="F003", attribute="validity", value="1 year", entity="Mayor's Permit", scope="Baguio City")])

    assert counts == {"fee": 1, "validity": 2}


# fact_answer (#60): a small fake facts list and a fake source lookup, so no index is needed.
SOURCES = {
    "K005": {"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": ""},
    "K045": {"title": "02.1 Where to apply", "status": "VERIFIED", "url": ""},
    "K046": {"title": "02.2 Requirements", "status": "VERIFIED", "url": ""},
    "K050": {"title": "03.1 BIR registration", "status": "VERIFIED", "url": ""},
    "K060": {"title": "04.1 La Trinidad permit", "status": "VERIFIED", "url": ""},
}


def find_source(source_id):
    return dict(SOURCES[source_id])


def ask(question, records):
    """(text, sources) for the tests that predate the kind (#80)."""
    result = facts.fact_answer(question, records, find_source)
    return result if result is None else result[:2]


def ask_kind(question, records):
    result = facts.fact_answer(question, records, find_source)
    return None if result is None else result[2]


PERMIT = dict(id="F010", entity="Mayor's Permit", aliases=["business permit", "permit to operate"], scope="Baguio City", source_id="K045", checked="2026-11-27")


def test_a_fee_question_returns_the_exact_value_with_its_source_and_date():
    text, sources = ask("How much is DTI business name registration?", [fact()])

    assert text == "Fee — DTI business name registration:\nPHP 500 (city/municipal scope) plus PHP 30 documentary stamp tax"
    assert sources == [{"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": "", "checked": "2026-11-29"}]


def test_an_alias_finds_the_entity_even_with_different_capitals():
    permit = fact(**PERMIT, attribute="office", value="Permits and Licensing Division, Baguio City Hall")

    text, _ = ask("where do I get a BUSINESS PERMIT in Baguio?", [permit])

    assert text == "Office — Mayor's Permit:\nPermits and Licensing Division, Baguio City Hall"


def test_an_alias_only_matches_whole_words():
    assert ask("How much is the BNRSX fee?", [fact(aliases=["BNRS"], entity="Something else")]) is None


def test_la_trinidad_in_the_question_picks_the_la_trinidad_fact():
    baguio = fact(**PERMIT, attribute="office", value="Baguio City Hall")
    trinidad = fact(**{**PERMIT, "id": "F011", "scope": "La Trinidad", "source_id": "K060"}, attribute="office", value="La Trinidad Municipal Hall")

    assert ask("Where is the business permit office in La Trinidad?", [baguio, trinidad])[0].endswith("La Trinidad Municipal Hall")
    assert ask("Where is the business permit office in Baguio?", [baguio, trinidad])[0].endswith("Baguio City Hall")
    assert ask("Where is the business permit office?", [trinidad, baguio])[0].endswith("Baguio City Hall")


def test_a_benguet_town_by_name_never_gets_the_baguio_fact():
    # Baguio City is its own LGU, not a Benguet town, so an owner in Itogon or Mankayan must
    # not be sent to Baguio City Hall. Only "baguio" and "la trinidad" used to be recognised,
    # so every other town in the province fell through to the Baguio fact.
    baguio = fact(**PERMIT, attribute="office", value="Baguio City Hall")
    province = fact(**{**PERMIT, "id": "F011", "scope": "Benguet", "source_id": "K060"},
                    attribute="office", value="Your municipal hall")

    for town in ["Itogon", "Mankayan", "Tublay", "Kapangan", "Bokod"]:
        answer = ask(f"Where is the business permit office in {town}?", [baguio, province])
        assert answer[0].endswith("Your municipal hall"), town

    # A Benguet town with only a Baguio fact on file goes to the passages instead.
    assert ask("Where is the business permit office in Itogon?", [baguio]) is None


def test_without_a_local_fact_the_nationwide_fact_is_used_and_another_town_is_not():
    nationwide = fact(**{**PERMIT, "scope": "nationwide"}, attribute="office", value="Any city hall")
    trinidad = fact(**{**PERMIT, "id": "F011", "scope": "La Trinidad", "source_id": "K060"}, attribute="office", value="La Trinidad Municipal Hall")

    assert ask("Where is the business permit office?", [trinidad, nationwide])[0].endswith("Any city hall")
    # The only fact is for another town, so the question goes to the passages instead.
    assert ask("Where is the business permit office?", [trinidad]) is None
    assert ask("Where is the business permit office in Baguio?", [trinidad]) is None


def test_two_entities_in_one_question_give_two_lines_in_the_order_asked():
    bir = fact(id="F020", entity="BIR registration", aliases=["BIR registration"], value="No fee for registration", source_id="K050")

    text, sources = ask("Compare the BIR registration fee and the DTI business name fee", [fact(), bir])

    assert text.split("\n\n") == ["Fee — BIR registration:\nNo fee for registration",
                                "Fee — DTI business name registration:\nPHP 500 (city/municipal scope) plus PHP 30 documentary stamp tax"]
    assert [source["title"] for source in sources] == ["03.1 BIR registration", "01.2 DTI business name registration"]


def test_dti_and_bir_registration_fees_names_both_entities():
    dti = fact(aliases=["DTI registration"])
    bir = fact(id="F020", entity="BIR registration", aliases=["BIR registration"], value="No fee for registration", source_id="K050")

    text, _ = ask("DTI and BIR registration fees", [bir, dti])

    assert text.split("\n\n")[0].startswith("Fee — DTI business name registration")
    assert text.split("\n\n")[1].startswith("Fee — BIR registration")


def test_requirements_become_a_bullet_list():
    requirements = fact(**{**PERMIT, "source_id": "K046"}, attribute="requirements", value=["Barangay clearance", "Lease contract"])

    text, _ = ask("What are the requirements for a business permit in Baguio?", [requirements])

    assert text == "Requirements — Mayor's Permit:\n* Barangay clearance\n* Lease contract"


def test_several_attributes_give_one_line_each_and_one_source_listed_once():
    fee = fact()
    validity = fact(id="F002", attribute="validity", value="Valid for 5 years", checked="2026-11-23")

    text, sources = ask("What is the fee and validity of DTI business name registration?", [validity, fee])

    assert text.split("\n\n") == ["Fee — DTI business name registration:\nPHP 500 (city/municipal scope) plus PHP 30 documentary stamp tax",
                                "Validity — DTI business name registration:\nValid for 5 years"]
    assert len(sources) == 1
    assert sources[0]["checked"] == "2026-11-23"  # the oldest check of the facts that share it


def test_no_attribute_word_shows_the_main_facts():
    office = fact(id="F003", attribute="office", value="Any DTI office")
    validity = fact(id="F002", attribute="validity", value="Valid for 5 years")

    text, _ = ask("Tell me about DTI business name registration", [fact(), office, validity])

    assert text.split("\n\n") == ["Fee — DTI business name registration:\nPHP 500 (city/municipal scope) plus PHP 30 documentary stamp tax",
                                "Office — DTI business name registration:\nAny DTI office"]


def test_no_matching_entity_or_attribute_returns_none():
    assert ask("How much is a liquor license?", [fact()]) is None
    assert ask("Where is DTI business name registration done?", [fact()]) is None


import pytest  # noqa: E402


# Terse queries (#90): "dti fee" is two words, and the only reading people mean is the business
# name fee. The bare agency is still not an alias, because longer DTI questions are about other things.
@pytest.mark.parametrize("question", ["dti fee", "DTI fees?", "how much is dti", "magkano dti", "What is the DTI fee?"])
def test_a_terse_dti_fee_query_reads_as_business_name_registration(question):
    text, _ = ask(question, [fact()])

    assert text.startswith("Fee — DTI business name registration")


@pytest.mark.parametrize("question", [
    "Are DTI trainings free?",                       # T30: about trainings, and a yes/no question
    "Does DTI give capital or cash to start a business?",  # T31
    "dti trustmark fee",                             # names its own thing
    "dti office",                                    # an attribute the primary entity has no fact for
    "dti",                                           # no attribute at all
    "Is there a DTI fee?",                           # yes/no
])
def test_a_dti_query_that_is_not_terse_is_left_alone(question):
    trustmark = fact(id="F093", entity="DTI Trustmark", aliases=["DTI Trustmark", "Trustmark"], value="PHP 130", source_id="K005")
    result = ask(question, [fact(), trustmark])

    assert result is None or not result[0].startswith("Fee — DTI business name registration")


def test_a_descriptive_question_without_an_attribute_goes_to_the_passages():
    assert ask("What is DTI business name registration and what are its benefits?", [fact()]) is None
    assert ask("Explain DTI business name registration", [fact()]) is None


def test_a_question_about_another_lgu_never_uses_a_baguio_fact():
    baguio = fact(**PERMIT, attribute="office", value="Baguio City Hall")

    # Baguio City and Benguet are separate LGUs, so a Baguio fact cannot answer for Benguet.
    assert ask("Where is the business permit office in Benguet?", [baguio]) is None
    assert ask("Where is the business permit office in the Cordillera?", [baguio]) is None


def test_a_wider_scope_still_answers_a_question_about_a_place_inside_it():
    car = fact(**{**PERMIT, "scope": "CAR"}, attribute="office", value="DOST CAR regional office")
    benguet = fact(**{**PERMIT, "id": "F012", "scope": "Benguet", "source_id": "K060"}, attribute="office", value="Benguet Provincial Capitol")

    assert ask("Where is the business permit office in Baguio?", [car])[0].endswith("DOST CAR regional office")
    # La Trinidad sits inside Benguet, so a province-wide fact applies to it.
    assert ask("Where is the business permit office in La Trinidad?", [benguet])[0].endswith("Benguet Provincial Capitol")
    # The narrower town fact is preferred when both exist.
    trinidad = fact(**{**PERMIT, "id": "F013", "scope": "La Trinidad", "source_id": "K060"}, attribute="office", value="La Trinidad Municipal Hall")
    assert ask("Where is the business permit office in La Trinidad?", [benguet, trinidad])[0].endswith("La Trinidad Municipal Hall")


def test_a_yes_no_question_goes_to_the_passages():
    requirements = fact(**{**PERMIT, "source_id": "K046"}, attribute="requirements", value=["Barangay clearance"])

    # "need" is a requirements word, but a yes/no question needs a passage that says yes or no;
    # a list of requirements never answers it.
    assert ask("Do I need a business permit for an online store?", [requirements]) is None
    assert ask("Do I need a business permit to sell food at home?", [requirements]) is None


def test_a_requirements_question_is_still_answered():
    requirements = fact(**{**PERMIT, "source_id": "K046"}, attribute="requirements", value=["Barangay clearance"])

    assert ask("What do I need for a business permit?", [requirements])[0].startswith("Requirements — Mayor's Permit:")


def test_a_penalty_question_is_left_to_the_guarded_penalty_path():
    # answer_from_penalty_fact() checks that the question names what the value is about, so a
    # business-tax surcharge is not offered as a permit's penalty. This path has no such check.
    penalty = fact(**{**PERMIT, "source_id": "K045"}, attribute="penalty",
                   value="Late business tax payment can incur a surcharge of up to 25% plus 2% interest per month")

    assert ask("What is the penalty for a late Mayor's Permit renewal?", [penalty]) is None
    assert ask("What is the surcharge for a late business permit?", [penalty]) is None


# Facts marked "not covered" (#80): the value holds where to ask, not a fee.


UNCOVERED = dict(id="F014", entity="barangay clearance", aliases=["barangay business clearance"],
                 attribute="fee", scope="nationwide", source_id="K005", checked="2026-11-29",
                 covered=False, value="the barangay hall of the barangay where the business is located")


def test_an_uncovered_fact_declines_and_names_where_to_ask():
    text, sources = ask("How much is the barangay clearance fee in Baguio?", [dict(UNCOVERED)])

    assert text == ("The fee for barangay clearance is not in the knowledge base. "
                    "Please ask the barangay hall of the barangay where the business is located.")
    assert sources == []


def test_a_covered_fact_is_unaffected():
    assert ask("How much is DTI business name registration?", [fact()])[0].startswith("Fee — DTI")
    assert ask("How much is DTI business name registration?", [fact(covered=True)])[0].startswith("Fee — DTI")


def test_validation_rejects_a_bad_covered_value():
    assert facts.check_facts([fact(covered="no")], {"K005"}) != []
    assert facts.check_facts([dict(UNCOVERED, value="")], {"K005"}) != []
    assert facts.check_facts([dict(UNCOVERED)], {"K005"}) == []


def test_an_uncovered_fact_is_a_decline_not_an_answer():
    assert ask_kind("How much is the barangay clearance fee?", [dict(UNCOVERED)]) == "no_match"
    assert ask_kind("How much is DTI business name registration?", [fact()]) == "answer"


def test_a_question_with_one_covered_and_one_uncovered_fact_answers_what_it_can():
    # The knowledge base knows it lacks the fee, which beats letting a passage guess, so the
    # covered line is answered and the uncovered one says where to ask (#80).
    office = fact(id="F015", entity="barangay clearance", aliases=["barangay business clearance"],
                  attribute="office", value="The barangay hall where the business is located", source_id="K045")

    text, sources = ask("What is the barangay clearance fee and office?", [dict(UNCOVERED), office])

    assert text.split("\n\n") == [
        "The fee for barangay clearance is not in the knowledge base. "
        "Please ask the barangay hall of the barangay where the business is located.",
        "Office — barangay clearance:\nThe barangay hall where the business is located",
    ]
    assert [source["title"] for source in sources] == ["02.1 Where to apply"]
    assert ask_kind("What is the barangay clearance fee and office?", [dict(UNCOVERED), office]) == "answer"


def test_sec_registration_is_an_alias_for_the_corporation_entity():
    # Found by testing: "SEC registration fee" matched nothing, because the aliases were
    # "SEC corporation", "stock corporation" and "corporation registration", so an existing
    # fee fact was unreachable for the most natural phrasing, in English and in Tagalog.
    records = facts.load_facts()

    assert facts.entity_matches(facts.normalize("How much is the SEC registration fee for a corporation?"),
                                records) == ["SEC stock corporation"]
    assert facts.entity_matches(facts.normalize("Magkano ang SEC registration fee para sa corporation?"),
                                records) == ["SEC stock corporation"]


def test_a_tagalog_yes_no_question_goes_to_the_passages():
    # Found by testing: "Kailangan ko ba ng business permit sa Baguio?" is a yes/no question
    # and was answered with the office and requirements facts instead of the passage that
    # says yes. The particle "ba" marks it, but Tagalog uses "ba" in content questions too.
    permit = fact(**PERMIT, attribute="office", value="Baguio City Hall")

    assert ask("Kailangan ko ba ng business permit sa Baguio?", [permit]) is None
    assert ask("Pwede ba akong mag-apply ng business permit online?", [permit]) is None


def test_a_tagalog_content_question_still_answers_from_facts():
    assert ask("Magkano ba ang DTI business name registration?", [fact()])[0].startswith("Fee — DTI")
    assert ask("Saan ba ang business permit office?", [fact(**PERMIT, attribute="office",
                                                           value="Baguio City Hall")])[0].startswith("Office —")


# Aliases written from how people ask (#88). These run against the real facts.json: an alias is
# data, and only the real file can show that one entity's alias does not capture another's.
import pytest  # noqa: E402

REAL_RECORDS = facts.load_facts()


def entities_in(question):
    return facts.entity_matches(facts.normalize(question), REAL_RECORDS)


@pytest.mark.parametrize("question, entity", [
    # The cases that started #86: the SEC fee was unreachable from the ordinary name.
    ("How much is SEC registration?", "SEC stock corporation"),
    ("Magkano ang rehistro sa SEC?", "SEC stock corporation"),
    # Plurals: matching is whole-word, so "permits" never matched "permit".
    ("What are the requirements for business permits in Baguio?", "Mayor's Permit"),
    ("Who can get help from Negosyo Centers?", "Negosyo Center help"),
    ("How long are health certificates valid in Baguio?", "health certificate for food handlers"),
    ("Are senior citizens given a discount?", "senior citizen discount"),
    ("How much are barangay clearances?", "barangay clearance"),
    ("Which TESDA scholarships pay a training allowance?", "TESDA scholarships"),
    # The agency-plus-thing and short forms people type.
    ("How do I apply for a loan from SB Corp?", "SB Corp RISE UP loans"),
    ("Where is the Permits and Licensing Division?", "Mayor's Permit"),
    ("How do I use eBPLS to apply?", "Mayor's Permit"),
    ("What are the requirements for a permit in La Trinidad?", "La Trinidad business permit"),
    ("Where is the La Trinidad BPLO?", "La Trinidad business permit"),
    ("Who can apply for the DOLE Integrated Livelihood Program?", "DOLE DILP"),
    ("What documents do I need for Form 1901?", "BIR registration"),
    ("How much is a bgy clearance?", "barangay clearance"),
    ("How do I register my business name?", "DTI business name registration"),
    ("How much is DTI business registration?", "DTI business name registration"),
    ("How do I register with Phil Health as an employer?", "PhilHealth employer registration"),
    ("What is the minimum daily wage in Baguio?", "CAR minimum wage"),
    ("How much is the health cert in Baguio?", "health certificate for food handlers"),
    # Tagalog and Taglish.
    ("Paano mag-apply ng loan sa SB Corp?", "SB Corp RISE UP loans"),
    ("Magkano ang business permit sa La Trinidad?", "La Trinidad business permit"),
    ("Paano sumali sa kabuhayan program ng DSWD?", "DSWD Sustainable Livelihood Program"),
    ("Sino ang pwede sa kabuhayan ng DSWD?", "DSWD Sustainable Livelihood Program"),
    ("Paano mag-apply sa SETUP ng DOST?", "DOST SETUP"),
    ("Saan ang opisina ng OPC sa SEC?", "SEC One Person Corporation"),
])
def test_the_way_people_ask_reaches_the_entity(question, entity):
    assert entities_in(question) == [entity]


def test_kabuhayan_on_its_own_still_means_the_dole_program():
    # DSWD's "kabuhayan" phrasings are longer, so they win only when DSWD is named.
    assert entities_in("Magkano ang maximum na tulong ng DOLE Kabuhayan?") == ["DOLE DILP"]
    assert entities_in("What is the Kabuhayan Program?") == ["DOLE DILP"]


@pytest.mark.parametrize("question", [
    # With no attribute word the facts answer with fee, office and requirements, so these would
    # replace a good passage answer with noise. They stay with the passages on purpose.
    "Which agency registers cooperatives?",                       # T08
    "When should a new business register with the BIR?",          # T09
    "Where can I register with the BIR online?",                  # T13
    # The only SB Corp fee fact is the 3% processing fee, not the loan ceiling or interest.
    "How much can a microenterprise borrow from SB Corp's RISE UP Micro Multi-Purpose Loan, and at what interest?",  # T32
])
def test_phrasings_the_facts_would_answer_badly_stay_with_the_passages(question):
    assert entities_in(question) == []


def test_no_alias_belongs_to_two_entities():
    owner = {}
    clashes = []
    for record in REAL_RECORDS:
        for name in [record["entity"]] + record["aliases"]:
            key = facts.normalize(name)
            if owner.setdefault(key, record["entity"]) != record["entity"]:
                clashes.append((name, owner[key], record["entity"]))

    assert clashes == []


def test_every_record_of_an_entity_has_the_same_aliases():
    aliases = {}
    for record in REAL_RECORDS:
        aliases.setdefault(record["entity"], set()).add(tuple(record["aliases"]))

    assert [entity for entity, lists in aliases.items() if len(lists) > 1] == []


def test_what_is_the_entity_goes_to_the_passages_even_when_an_attribute_is_asked():
    # "What is Kapatid Mentor ME and who can join?" asked two things. The eligibility fact
    # matched, so the facts answered and the passages were never consulted -- and the half that
    # asks what the programme IS can only be answered by a passage. The page answers both.
    programme = fact(id="F050", entity="DTI Kapatid Mentor ME", aliases=["Kapatid Mentor ME"],
                     attribute="eligibility", value="Applicants must be at least 18")

    assert ask("What is Kapatid Mentor ME and who can join?", [programme]) is None


def test_what_is_the_fee_still_answers_from_the_facts():
    # "What is" also opens an ordinary attribute question, where the fact is the better answer.
    assert ask("What is the fee for DTI business name registration?", [fact()])[0].startswith("Fee")
    assert ask("What is the DTI business name registration fee?", [fact()])[0].startswith("Fee")
