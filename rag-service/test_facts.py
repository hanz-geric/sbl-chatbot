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
