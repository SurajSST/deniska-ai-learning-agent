from backend.app.curriculum.source_register import CURRICULUM_SOURCE_REGISTER


def test_new_grade_11_12_curricula_keep_official_e_library_record_ids():
    by_key = {item["source_key"]: item for item in CURRICULUM_SOURCE_REGISTER}
    environment = by_key["cdc-grade-11-12-environmental-science"]
    social = by_key["cdc-grade-11-12-social-studies-2082"]

    assert environment["catalogue_resource_id"] == "11296"
    assert social["catalogue_resource_id"] == "11319"
    assert environment["catalogue_url"].startswith("https://lib.moecdc.gov.np/")
    assert social["catalogue_url"] == environment["catalogue_url"]
    assert environment["verification_status"] == "unverified"
    assert social["verification_status"] == "unverified"


def test_computer_science_listing_uses_official_cdc_index_page_two():
    by_key = {item["source_key"]: item for item in CURRICULUM_SOURCE_REGISTER}
    computer_science = by_key["cdc-grade-11-12-computer-science-2083"]
    assert computer_science["source_url"] == "https://moecdc.gov.np/category/course--g-/?page=2"
    assert computer_science["verification_status"] == "unverified"
    assert "effective academic year" in computer_science["review_note"]


def test_legacy_computer_science_pdf_is_separate_from_the_2083_listing():
    by_key = {item["source_key"]: item for item in CURRICULUM_SOURCE_REGISTER}
    legacy = by_key["cdc-grade-11-12-computer-science-2076-legacy"]
    current_listing = by_key["cdc-grade-11-12-computer-science-2083"]
    assert legacy["source_url"] == "https://moecdc.gov.np/storage/gallery/1672125632.pdf"
    assert legacy["version_label"] == "2076-legacy"
    assert legacy["verification_status"] == "unverified"
    assert "legacy reference only" in legacy["review_note"]
    assert current_listing["version_label"] == "2083-listed-direct-document-pending"
