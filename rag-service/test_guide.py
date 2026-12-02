import json

import pytest

import guide


FACTS = [
    {"id": "F001", "entity": "DTI business name registration", "aliases": [], "attribute": "fee",
     "value": "PHP 500 for a city scope", "scope": "nationwide", "source_id": "K005", "checked": "2026-11-24"},
    {"id": "F002", "entity": "barangay clearance", "aliases": [], "attribute": "fee",
     "value": "PHP 100 to PHP 500 depending on the barangay", "scope": "Baguio City", "source_id": "K040", "checked": "2026-11-24"},
    {"id": "F003", "entity": "Mayor's Permit", "aliases": [], "attribute": "office",
     "value": "Permits and Licensing Division, Baguio City Hall", "scope": "Baguio City", "source_id": "K045", "checked": "2026-11-24"},
    {"id": "F004", "entity": "BIR registration", "aliases": [], "attribute": "fee",
     "value": "No registration fee since RA 11976", "scope": "nationwide", "source_id": "K060", "checked": "2026-11-24"},
    {"id": "F005", "entity": "CDA cooperative registration", "aliases": [], "attribute": "fee",
     "value": "PHP 500 for a primary cooperative", "scope": "nationwide", "source_id": "K070", "checked": "2026-11-24"},
    {"id": "F006", "entity": "FDA License to Operate", "aliases": [], "attribute": "fee",
     "value": "PHP 3,000 for a micro food business", "scope": "nationwide", "source_id": "K080", "checked": "2026-11-24"},
    {"id": "F007", "entity": "La Trinidad business permit", "aliases": [], "attribute": "office",
     "value": "La Trinidad Municipal Hall", "scope": "La Trinidad", "source_id": "K090", "checked": "2026-11-24"},
    {"id": "F008", "entity": "municipal business permit", "aliases": [], "attribute": "office",
     "covered": False, "value": "the municipal hall of the town where the business is located",
     "scope": "Benguet", "source_id": "K197", "checked": "2026-11-24"},
]


def find_source(source_id):
    return {"title": "source " + source_id, "status": "VERIFIED", "url": ""}


def steps(business_type="sole", sells_food=False, location="Baguio City"):
    return guide.checklist(business_type, sells_food, location, FACTS, find_source)


def test_a_sole_proprietorship_in_baguio_gets_the_four_usual_steps():
    assert [step["name"] for step in steps()] == [
        "DTI business name registration",
        "barangay clearance",
        "Mayor's Permit",
        "BIR registration",
    ]


def test_a_cooperative_registers_with_cda_instead_of_dti():
    names = [step["name"] for step in steps(business_type="cooperative")]

    assert names[0] == "CDA cooperative registration"
    assert "DTI business name registration" not in names


def test_selling_food_adds_the_fda_licence_last():
    assert [step["name"] for step in steps(sells_food=True)][-1] == "FDA License to Operate"


def test_la_trinidad_uses_the_la_trinidad_permit_facts():
    la_trinidad = steps(location="La Trinidad")
    permit = [step for step in la_trinidad if step["name"] == "La Trinidad business permit"]

    assert permit, [step["name"] for step in la_trinidad]
    assert permit[0]["lines"] == ["Office — La Trinidad business permit:\nLa Trinidad Municipal Hall"]
    assert "Mayor's Permit" not in [step["name"] for step in la_trinidad]


def test_another_benguet_town_never_shows_a_baguio_fact():
    # Baguio City and the Benguet towns are separate LGUs, so the Baguio barangay fee and the
    # Baguio permit office must not appear for a town that is not Baguio (#60's scope rule).
    other = steps(location="Benguet")

    # The knowledge base has no permit facts for a Benguet town that is not La Trinidad,
    # so the step names the permit and says so. Naming an office here would be our claim,
    # not a retrieved one.
    assert [step["name"] for step in other][2] == "municipal business permit"
    assert other[2]["lines"] == ["The office for municipal business permit is not in the "
                                 "knowledge base. Please ask the municipal hall of the town "
                                 "where the business is located."]
    assert other[2]["sources"] == []   # an uncovered fact has nothing to cite (#80)
    shown = " ".join(line for step in other for line in step["lines"])
    assert "Baguio" not in shown
    assert other[1]["lines"] == []   # the barangay fee on file is Baguio-only


def test_every_line_comes_from_a_fact_and_carries_its_source():
    values = {record["value"].rstrip(". ") for record in FACTS}

    for step in steps(sells_food=True):
        for line in step["lines"]:
            assert any(line.endswith(value) for value in values), line
        if step["lines"]:
            assert step["sources"] and step["sources"][0]["checked"] == "2026-11-24"


def test_a_step_whose_fact_is_uncovered_names_where_to_ask():
    # #80: without this the checklist read "Fee — barangay clearance:\nThe fee is not covered
    # in the knowledge base" as if it were the fee.
    uncovered = [f for f in FACTS if f["entity"] != "barangay clearance"] + [
        {"id": "F014", "entity": "barangay clearance", "aliases": [], "attribute": "fee",
         "covered": False, "value": "the barangay hall where the business is located",
         "scope": "nationwide", "source_id": "K040", "checked": "2026-11-24"}]

    step = [s for s in guide.checklist("sole", False, "Baguio City", uncovered, find_source)
            if s["name"] == "barangay clearance"][0]

    assert step["lines"] == ["The fee for barangay clearance is not in the knowledge base. "
                             "Please ask the barangay hall where the business is located."]
    assert step["sources"] == []
