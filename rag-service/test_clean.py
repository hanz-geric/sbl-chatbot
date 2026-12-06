from clean import clean_context


def test_answer_that_is_only_a_cross_reference_leaves_no_dangling_arrow():
    assert clean_context("1. How do I register my business? \u2192 See 01.1.") == ""


def test_cross_reference_after_a_real_answer_keeps_the_answer():
    assert clean_context("2. Does DTI give capital? \u2192 No. See 04.1.") == \
        "2. Does DTI give capital? \u2192 No."


def test_removing_a_section_reference_leaves_no_double_space():
    assert clean_context("DTI business name fees (01.2) apply only to sole proprietorships.") == \
        "DTI business name fees apply only to sole proprietorships."


def test_status_line_is_removed():
    assert clean_context("Fee is \u20b1200.\n(Status: VERIFIED)") == "Fee is \u20b1200."


def test_source_line_naming_internal_sections_is_removed():
    text = "Sari-sari store checklist.\nSource: sections 01.2, 01.6, 02 and 10 of this knowledge base (checked November 23, 2026)"

    assert clean_context(text) == "Sari-sari store checklist."


def test_section_number_at_start_of_title_is_removed():
    text = "01.6 BIR Tax Registration > When to register\nRegister on or before the first sale."

    assert clean_context(text) == "BIR Tax Registration > When to register\nRegister on or before the first sale."


def test_a_bare_status_label_without_brackets_is_removed():
    assert clean_context("Register the books there. Status: FOR VALIDATION.\nKeep the receipt.") == \
        "Register the books there.\nKeep the receipt."


def test_a_bracketed_team_note_around_a_validation_label_is_removed():
    assert clean_context("Baguio steps are in Section 02 (draft, FOR VALIDATION; the interview did not push through).") == \
        "Baguio steps are in Section 02."


def test_a_number_that_is_not_a_section_reference_is_kept():
    assert clean_context("Sharing ratio\n60 : 40\nSmall enterprises") == "Sharing ratio\n60 : 40\nSmall enterprises"
    assert clean_context("Deadline\n31 December of the same year") == "Deadline\n31 December of the same year"


def test_a_section_number_on_a_later_line_is_still_removed():
    assert clean_context("Requirements\n02.3 Documentary requirements for a permit") == \
        "Requirements\nDocumentary requirements for a permit"


def test_a_leading_list_marker_is_kept():
    assert clean_context("- **Display the certificate** at the place of business.\n- Issue invoices.") == \
        "- **Display the certificate** at the place of business.\n- Issue invoices."


def test_the_source_line_is_removed_now_that_the_card_shows_it():
    # Every passage ends with its own "Source: <url> (checked ...)" line. The answer card
    # shows the source and its date, so repeating it inside the answer is noise (#61).
    assert clean_context("Register at BNRS.\nSource: https://bnrs.dti.gov.ph/guide (checked November 23, 2026)") == \
        "Register at BNRS."
    assert clean_context("Ask the office.\nSource: https://example.gov.ph") == "Ask the office."
    # A sentence that merely mentions a source stays.
    assert clean_context("The source of funds must be declared.") == "The source of funds must be declared."


def test_a_table_keeps_the_closing_bar_of_its_last_row():
    # Found in the browser (2026-12-03): the end-of-text trim took the last "|" of "Where to go
    # for help", and the PLD row was shown below the table as plain text with bars.
    text = "| Office | Contact |\n|---|---|\n| DTI | Cariño Street |\n| PLD | City Hall; (074) 637-4322 |"

    assert clean_context(text).endswith("| PLD | City Hall; (074) 637-4322 |")


def test_trailing_punctuation_after_ordinary_text_is_still_trimmed():
    assert clean_context("Bring two valid IDs -\n") == "Bring two valid IDs"
    assert clean_context("Fees:") == "Fees"
