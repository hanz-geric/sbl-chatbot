from types import SimpleNamespace

import evaluate_retrieval


def doc(chunk_id, section):
    return SimpleNamespace(metadata={"id": chunk_id, "section": section})


def test_hit_at_1_looks_only_at_the_top_passage():
    found = [doc("K005", "01.2"), doc("K130", "08.3")]

    assert evaluate_retrieval.hit_at(found, ["01.2"], 1)
    assert not evaluate_retrieval.hit_at(found, ["08.3"], 1)


def test_hit_at_3_counts_an_expected_section_lower_down():
    found = [doc("S00001", "DTI"), doc("K130", "08.3"), doc("K005", "01.2"), doc("K006", "01.2")]

    assert evaluate_retrieval.hit_at(found, ["01.2"], 3)
    assert not evaluate_retrieval.hit_at(found, ["02.3"], 3)
    assert not evaluate_retrieval.hit_at(found, ["01.2"], 1)


def test_hit_at_is_false_when_nothing_was_found():
    assert not evaluate_retrieval.hit_at([], ["01.2"], 3)


def test_needs_check_when_an_extracted_passage_is_on_top():
    assert evaluate_retrieval.needs_check([doc("S00123", "DTI"), doc("K005", "01.2")])
    assert not evaluate_retrieval.needs_check([doc("K005", "01.2"), doc("S00123", "DTI")])
    assert not evaluate_retrieval.needs_check([])


def test_hit_at_counts_a_subsection_of_an_expected_section():
    found = [doc("K078", "03.5.5"), doc("K020", "01.10")]

    assert evaluate_retrieval.hit_at(found, ["03.5"], 1)
    assert not evaluate_retrieval.hit_at(found[1:], ["01.1"], 1)

def test_is_decline_only_counts_decline_and_off_topic():
    assert evaluate_retrieval.is_decline({"type": "decline"})
    assert evaluate_retrieval.is_decline({"type": "off_topic"})
    assert not evaluate_retrieval.is_decline({"type": "answer"})
