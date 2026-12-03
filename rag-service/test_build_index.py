
import build_index


def test_clean_context_removes_internal_notes_and_section_references():
    text = (
        "01.4 BIR Registration "
        "(Status: VERIFIED) "
        "A business must register with the BIR. "
        "See 01.5 and 01.6."
    )

    result = build_index.clean_context(text)

    assert result == (
        "BIR Registration "
        "A business must register with the BIR."
    )


def test_empty_after_cleaning_is_reported():
    chunk = {
        "id": "K999",
        "title": "01.4 BIR Registration",
        "section": "01.4",
        "text": "01.4 See 01.5 and 01.6. (Status: VERIFIED)",
    }

    result = build_index.prepare_chunks([chunk], [])

    assert result["flagged_ids"] == ["K999"]
    assert result["documents"] == []


def test_success_story_is_excluded_but_program_faq_is_kept():
    story = {
        "id": "S999",
        "section": "DTI",
        "title": "Success Story: Farmer thrives after loan",
        "text": (
            "The farmer shares her journey after receiving financial support. "
            "She says the loan helped her expand her farm, inspire her family, "
            "and improve her livelihood through hard work and dedication. "
            "This is a personal success story describing her experience."
        ),
        "url": "https://example.com/story",
        "agency": "DTI",
    }

    faq = {
        "id": "S998",
        "section": "DTI",
        "title": "Program FAQ: Small business loan requirements",
        "text": (
            "Eligible applicants must submit a valid identification document, "
            "business registration, financial statements, and the completed "
            "application form. Applicants must comply with the program guidelines "
            "and requirements before their application can be approved."
        ),
        "url": "https://example.com/faq",
        "agency": "DTI",
    }

    result = build_index.prepare_chunks([], [story, faq])

    assert [doc.metadata["id"] for doc in result["documents"]] == ["S998"]
    assert result["story_counts"] == {"DTI": 1}


def test_success_story_is_excluded_when_story_signals_appear_in_text():
    story = {
        "id": "S994",
        "section": "DA",
        "title": "Agricultural Loan Program Experience",
        "text": (
            "She says the financial assistance changed her life. "
            "The farmer shares her personal journey and explains how "
            "the program helped her expand her farm. Her story is an "
            "inspiration to other aspiring farmers."
        ),
        "url": "https://example.com/farmer-experience",
        "agency": "DA",
    }

    result = build_index.prepare_chunks([], [story])

    assert result["documents"] == []
    assert result["story_counts"] == {"DA": 1}


def test_last_checked_date_is_added_to_metadata():
    chunk = {
        "id": "S997",
        "section": "DTI",
        "title": "Business Name Registration FAQ",
        "text": (
            "Businesses must register their business name before operating. "
            "Applicants should submit the necessary documents and follow the "
            "registration process. Check the official website for additional "
            "requirements and updated guidance. "
            "Source: https://bnrs.dti.gov.ph/faq "
            "(checked November 24, 2026)"
        ),
        "url": "https://bnrs.dti.gov.ph/faq",
        "agency": "DTI",
    }

    result = build_index.prepare_chunks([], [chunk])

    assert result["documents"][0].metadata["last_checked"] == "November 24, 2026"




def test_other_region_wage_order_is_excluded_but_car_is_kept():
    other_region = {
        "id": "S996",
        "section": "DOLE",
        "title": "NCR Regional Wage Order",
        "text": (
            "The National Capital Region wage order establishes the minimum "
            "wage for workers in Metro Manila. Employers must follow the "
            "new wage rates and applicable labor requirements."
        ),
        "url": "https://example.com/ncr-wage-order",
        "agency": "DOLE",
    }

    car = {
        "id": "S995",
        "section": "DOLE",
        "title": "CAR Regional Wage Order",
        "text": (
            "The Cordillera Administrative Region wage order establishes "
            "the minimum wage for workers in Baguio and Benguet. Employers "
            "must follow the new wage rates and applicable labor requirements."
        ),
        "url": "https://example.com/car-wage-order",
        "agency": "DOLE",
    }

    result = build_index.prepare_chunks([], [other_region, car])

    assert [
        doc.metadata["id"] for doc in result["documents"]
    ] == ["S995"]


    



   
def test_conflicting_amounts_are_reported_with_dates():
    first = {
        "id": "S901",
        "section": "DTI",
        "title": "Small Business Loan Requirements",
        "text": (
            "The small business loan program provides eligible applicants "
            "with financial assistance of PHP 50,000. Applicants must submit "
            "the required documents and complete the application process. "
            "(checked November 20, 2026)"
        ),
        "url": "https://example.com/loan-2026",
        "agency": "DTI",
    }

    second = {
        "id": "S902",
        "section": "DTI",
        "title": "Small Business Loan Requirements",
        "text": (
            "The small business loan program provides eligible applicants "
            "with financial assistance of PHP 75,000. Applicants must submit "
            "the required documents and complete the application process. "
            "(checked November 24, 2026)"
        ),
        "url": "https://example.com/loan-updated",
        "agency": "DTI",
    }

    result = build_index.prepare_chunks([], [first, second])

    assert len(result["conflicts"]) == 1
    assert result["conflicts"][0]["ids"] == ["S901", "S902"]
    assert result["conflicts"][0]["dates"] == [
        "November 20, 2026",
        "November 24, 2026",
    ]


def test_general_information_is_kept_when_it_mentions_other_regions():
    faq = {
        "id": "S990",
        "section": "DTI",
        "title": "Business Registration FAQ",
        "text": (
            "Business owners may visit their nearest DTI Regional or "
            "Provincial Office to update their business registration. "
            "Applicants should contact the office first to confirm the "
            "requirements and available services."
        ),
        "url": "https://example.com/dti-faq",
        "agency": "DTI",
    }

    national_law = {
        "id": "S991",
        "section": "NCDA",
        "title": "National PWD Benefits Law",
        "text": (
            "Republic Act No. 10754 was enacted by the Congress of the "
            "Philippines in Metro Manila. This national law expands the "
            "benefits and privileges of persons with disability throughout "
            "the Philippines."
        ),
        "url": "https://example.com/national-law",
        "agency": "NCDA",
    }

    result = build_index.prepare_chunks([], [faq, national_law])

    retained_ids = [doc.metadata["id"] for doc in result["documents"]]

    assert "S990" in retained_ids
    assert "S991" in retained_ids



def test_general_loan_requirements_are_kept_when_metro_manila_is_mentioned():
    loan = {
        "id": "S992",
        "section": "DBP",
        "title": "Small Business Loan Requirements",
        "text": (
            "Eligible small business applicants must submit a valid "
            "business permit, financial statements, and proof of business "
            "registration. For application assistance, applicants may "
            "contact the Metro Manila Lending Group."
        ),
        "url": "https://example.com/loan-requirements",
        "agency": "DBP",
    }

    result = build_index.prepare_chunks([], [loan])

    retained_ids = [
        doc.metadata["id"] for doc in result["documents"]
    ]

    assert "S992" in retained_ids

def test_nationwide_program_mentioning_other_region_is_kept():
    chunk = {
        "id": "S997",
        "section": "DBP",
        "agency": "DBP",
        "title": "Forest Program Financing",
        "text": (
            "The program provides financing for eligible forest "
            "projects throughout the Philippines, including areas "
            "in BARMM and other regions. Qualified applicants "
            "nationwide may apply through DBP lending units."
        ),
        "url": "https://example.com/forest-program",
    }

    result = build_index.prepare_chunks([], [chunk])

    assert len(result["documents"]) == 1
    assert result["region_counts"] == {}

def test_other_region_specific_news_is_excluded():
    story = {
        "id": "S996",
        "section": "DA",
        "agency": "DA",
        "title": "Palawan women farmers receive credit assistance",
        "text": (
            "The event was initiated by local government units "
            "in Aborlan, Palawan, together with DA MiMaRoPa "
            "and DA-ACPC. The loan assistance will support "
            "women farmer borrowers in Palawan. "
            "The activity was conducted for local beneficiaries "
            "in the province and was not a nationwide program."
        ),
        "url": "https://example.com/palawan",
    }

    result = build_index.prepare_chunks([], [story])

    assert result["documents"] == []
    assert result["region_counts"] == {"DA": 1}

def test_region_specific_award_event_is_excluded():
    story = {
        "id": "S995",
        "section": "DA",
        "agency": "DA",
        "title": "DA Honors Outstanding Rural Financial Institutions",
        "text": (
            "Five partner lending conduits were named national "
            "finalists in the Gawad Saka Search. The recognized "
            "institutions included the Cooperative Bank of Nueva "
            "Vizcaya (Region II), New Rural Bank of San Leonardo "
            "(Region III), and Camarines Norte Development "
            "Cooperative (Region V). The event was held in Pasay City."
        ),
        "url": "https://example.com/regional-awards",
    }

    result = build_index.prepare_chunks([], [story])

    assert result["documents"] == []
    assert result["region_counts"] == {"DA": 1}


def test_region_specific_ceremony_is_excluded():
    story = {
        "id": "S994",
        "section": "DA",
        "agency": "DA",
        "title": "DA-ACPC Gets CDA Accreditation",
        "text": (
            "Five representatives took their oath as accredited "
            "trainers at the CDA National Capital Region (NCR) "
            "Extension Office. The ceremony was officiated by "
            "the CDA NCR Regional Director."
        ),
        "url": "https://example.com/ncr-ceremony",
    }

    result = build_index.prepare_chunks([], [story])

    assert result["documents"] == []
    assert result["region_counts"] == {"DA": 1}

def test_a_fact_citing_a_left_out_passage_is_reported():
    kept = {
        "id": "K100",
        "section": "01.2",
        "title": "01.2 DTI business name registration",
        "text": (
            "Business name registration costs PHP 500 for a city or municipal scope, "
            "plus PHP 30 documentary stamp tax. Pay at any DTI office or through BNRS. "
            "(Status: VERIFIED) (checked 2026-11-24)"
        ),
    }
    story = {
        "id": "S900",
        "section": "DA",
        "title": "Success Story: Farmer thrives after loan",
        "text": (
            "The farmer shares her journey after receiving financial support. "
            "She says the loan helped her expand, and her personal journey is a "
            "source of inspiration for other growers in the community today."
        ),
    }
    records = [
        {"id": "F001", "entity": "DTI business name registration", "aliases": [], "attribute": "fee",
         "value": "PHP 500", "scope": "nationwide", "source_id": "K100", "checked": "2026-11-24"},
        {"id": "F002", "entity": "DA loan story", "aliases": [], "attribute": "eligibility",
         "value": "Farmers", "scope": "CAR", "source_id": "S900", "checked": "2026-11-24"},
    ]

    result = build_index.prepare_chunks([kept], [story])
    problems = build_index.check_facts_against_index(result, records)

    assert len(problems) == 1
    assert "F002" in problems[0] and "S900" in problems[0]


def test_a_short_passage_is_reported_but_still_indexed():
    chunk = {
        "id": "K058",
        "section": "02.8",
        "title": "02.8 Common questions: business permits",
        "text": "**Can I apply online?** Yes, through eBPLS (ebpls.baguio.gov.ph). (Status: VERIFIED)",
    }

    result = build_index.prepare_chunks([chunk], [])

    assert result["flagged_ids"] == ["K058"]
    assert [document.metadata["id"] for document in result["documents"]] == ["K058"]


def test_validation_tags_are_removed_from_the_stored_passage():
    chunk = {
        "id": "K058",
        "section": "02.8",
        "title": "02.8 Common questions: business permits",
        "text": (
            "**Can I apply online?** Yes, through eBPLS (ebpls.baguio.gov.ph). "
            "(FOR VALIDATION: current features) Renewal runs every January at City Hall, "
            "and the Business Permits and Licensing Office answers questions about it. "
            "(Status: VERIFIED)"
        ),
    }

    [document] = build_index.prepare_chunks([chunk], [])["documents"]

    assert "FOR VALIDATION" not in document.page_content
    assert "(Status:" not in document.page_content


def test_different_topics_with_amounts_are_not_conflicts():
    # Two DBP loan programs with different ceilings are not a disagreement (found in #51).
    chunks = [
        {"id": "A", "agency": "DBP", "title": "Aquaculture loan", "text": "Up to PHP 15,000,000."},
        {"id": "B", "agency": "DBP", "title": "Swine loan", "text": "Up to PHP 25,000,000."},
    ]

    assert build_index.find_conflicts(chunks) == []


def test_an_agency_advisory_is_left_out_but_a_loan_faq_is_kept():
    advisory = {
        "id": "S800",
        "agency": "SB Corp",
        "section": "SB Corp",
        "title": "ADVISORY: Customer Relations Management Unit",
        "text": (
            "The Customer Relations Management Unit will be temporarily unavailable on "
            "August 25 while the office moves to its new address in Makati City. "
            "Borrowers may email the branch instead during that day."
        ),
    }
    faq = {
        "id": "S801",
        "agency": "SB Corp",
        "section": "SB Corp",
        "title": "Loan FAQ",
        "text": (
            "Apply online at app.sbcorp.ph. The programme lends from PHP 100,000 to "
            "PHP 10,000,000 to micro and small enterprises, and interest depends on the "
            "term chosen at application."
        ),
    }

    kept = [document.metadata["id"] for document in build_index.prepare_chunks([], [advisory, faq])["documents"]]

    assert kept == ["S801"]


def test_an_announcement_of_requirements_is_kept():
    announcement = {
        "id": "S802",
        "agency": "TESDA",
        "section": "TESDA",
        "title": "TESDA Language Skills Institutes > ANNOUNCEMENT",
        "text": (
            "Basic Spanish Language for Different Vocations, 100 hours. DOCUMENTARY "
            "REQUIREMENTS: original and photocopy of any of the following: college or high "
            "school diploma, transcript of records, training certificate from a TESDA "
            "registered program, or a National Certificate."
        ),
    }

    kept = [document.metadata["id"] for document in build_index.prepare_chunks([], [announcement])["documents"]]

    assert kept == ["S802"]


def test_crawler_chrome_is_left_out_but_a_programme_page_is_kept():
    chrome = {"id": "S900", "agency": "SB Corp", "section": "SB Corp", "title": "March",
              "text": "Search (Combination + S): Shortcut for search page. Press esc, or click the close "
                      "the button to close this dialog box. Menu GOVPH Posted on March 4, 2026 "
                      "SB Corporation announced a new loan window for microenterprises this quarter."}
    programme = {"id": "S901", "agency": "SB Corp", "section": "SB Corp", "title": "RISE UP loans",
                 "text": "The RISE UP Multi-Purpose Loan lends from PHP 100,000 to PHP 10,000,000 to micro "
                         "and small enterprises, and the interest rate depends on the term chosen."}

    kept = [d.metadata["id"] for d in build_index.prepare_chunks([], [chrome, programme])["documents"]]

    assert kept == ["S901"]


def test_a_month_only_title_is_left_out_but_a_real_title_with_a_month_is_kept():
    listing = {"id": "S902", "agency": "SB Corp", "section": "SB Corp", "title": "August",
               "text": "Posted on August 15, 2026 The agency published its quarterly roundup of "
                       "programmes for small enterprises across the regions this month."}
    real = {"id": "S903", "agency": "DTI", "section": "DTI", "title": "August 2026 wage order",
            "text": "The August 2026 wage order sets the daily minimum wage for the Cordillera "
                    "Administrative Region, and employers must post it at the workplace."}

    kept = [d.metadata["id"] for d in build_index.prepare_chunks([], [listing, real])["documents"]]

    assert kept == ["S903"]


def test_a_news_listing_is_left_out_but_a_product_index_is_kept():
    # A page of "Read More" teasers with datelines is a news listing. The SSS loans page also
    # has several "Read More" links but describes each loan, so a dateline is required (#71).
    news = {"id": "S904", "agency": "SB Corp", "section": "SB Corp", "title": "Advisories",
            "text": "Posted on March 16, 2026 The agency introduces the PHP 4 Billion MSME Fund... Read More "
                    "Posted on April 22, 2026 DTI launches a new e-transport loan... Read More"}
    products = {"id": "S905", "agency": "SSS", "section": "SSS", "title": "Loans",
                "text": "Salary Loan is a privilege loan granted to eligible member-borrowers to meet "
                        "short-term credit needs. Read More Pension Loan Program is a cash loan granted "
                        "to retirement pensioners for immediate financial needs. Read More"}

    kept = [d.metadata["id"] for d in build_index.prepare_chunks([], [news, products])["documents"]]

    assert kept == ["S905"]


def test_page_furniture_is_counted_separately_from_stories():
    story = {"id": "S906", "agency": "DA", "section": "DA", "title": "Success Story: Farmer thrives",
             "text": "The farmer shares her journey after the loan. She says it changed her life, and her "
                     "personal journey is a source of inspiration for other growers in the province."}
    chrome = {"id": "S907", "agency": "SB Corp", "section": "SB Corp", "title": "March",
              "text": "Menu GOVPH Posted on March 4, 2026 The agency posted its monthly roundup of notices."}

    result = build_index.prepare_chunks([], [story, chrome])

    assert result["story_counts"] == {"DA": 1}
    assert result["furniture_counts"] == {"SB Corp": 1}


def test_a_press_release_from_elsewhere_is_left_out_but_a_regional_one_is_kept():
    # All 36 dateline passages in the index were news from other provinces, and none mentioned
    # the region, so the region is the discriminator rather than fee wording (#71).
    elsewhere = {"id": "S908", "agency": "DA", "section": "DA", "title": "DA-ACPC turns over P30 M worth of loans",
                 "text": "Posted on June 3, 2026 The agency turned over PHP 30 million worth of loans to "
                         "farmers and fishers in Cagayan under the AGRISENSO programme this week."}
    regional = {"id": "S909", "agency": "DTI", "section": "DTI", "title": "DTI CAR opens a Negosyo Center in Baguio",
                "text": "Posted on June 3, 2026 DTI Cordillera opened a Negosyo Center in Baguio City, which "
                        "assists with business name registration and offers free business counselling."}

    kept = [d.metadata["id"] for d in build_index.prepare_chunks([], [elsewhere, regional])["documents"]]

    assert kept == ["S909"]


def test_the_other_chunks_of_a_dropped_press_release_go_too():
    # The crawler splits an article across passages and only the first carries the dateline, so
    # dropping that chunk alone left the rest of the story in the index (#71).
    first = {"id": "S910", "agency": "DA", "section": "DA", "title": "BCMPC: Empowering Farmers in Bohol",
             "text": "Posted on September 3, 2026 The cooperative has served farmers in Bohol for 52 years."}
    rest = {"id": "S911", "agency": "DA", "section": "DA", "title": "BCMPC: Empowering Farmers in Bohol",
            "text": "For over 52 years the cooperative has lent to its members, and its chairman says "
                    "the partnership with the agency changed how quickly loans reach the farms."}
    keep = {"id": "S912", "agency": "DTI", "section": "DTI", "title": "BMBE registration",
            "text": "A Barangay Micro Business Enterprise registers at the city or municipal treasurer's "
                    "office, and the certificate exempts the enterprise from income tax."}

    kept = [d.metadata["id"] for d in build_index.prepare_chunks([], [first, rest, keep])["documents"]]

    assert kept == ["S912"]


def test_no_section_disagrees_about_the_place_its_titles_name():
    """A real-data check, not a unit test of the builder.

    place_of() scopes a passage by the place its title names, so two chunks of one section whose
    headings name different places are scoped differently although they are the same document.
    02.3's later bullets had lost "in Baguio City" from their heading, which left Baguio-only
    text looking placeless and servable to any town.
    """
    import collections
    import json
    import pathlib

    import answer
    import facts

    chunks = json.loads((pathlib.Path(__file__).parent / "data" / "chunks.json").read_text(encoding="utf-8"))
    headings = collections.defaultdict(set)
    for chunk in chunks:
        headings[chunk["section"]].add(chunk["title"].split(" > ")[0].strip())

    disagreeing = {}
    for section, found in headings.items():
        places = {(answer.town_named(heading),
                   bool(answer.COVERS_MORE.search(facts.normalize(heading)))) for heading in found}
        if len(places) > 1:
            disagreeing[section] = sorted(found)

    assert disagreeing == {}, f"sections whose headings name different places: {disagreeing}"
