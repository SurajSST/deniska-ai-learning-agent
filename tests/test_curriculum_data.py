import json
from pathlib import Path


DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "website"
    / "data"
    / "biology-curriculum-2076.json"
)

EXPECTED_UNITS = {
    "11": {
        "part_a_botany": [
            ("Biomolecules and Cell Biology", 15),
            ("Floral Diversity", 30),
            ("Introductory Microbiology", 5),
            ("Ecology", 11),
            ("Vegetation", 3),
        ],
        "part_b_zoology": [
            ("Introduction to Biology", 2),
            ("Evolutionary Biology", 15),
            ("Faunal Diversity", 34),
            ("Biota and Environment", 10),
            ("Conservation Biology", 3),
        ],
    },
    "12": {
        "part_a_botany": [
            ("Plant Anatomy", 8),
            ("Plant Physiology", 20),
            ("Genetics", 21),
            ("Embryology", 8),
            ("Biotechnology", 7),
        ],
        "part_b_zoology": [
            ("Animal Tissues", 8),
            ("Developmental Biology", 6),
            ("Human Biology", 28),
            ("Human Population and Health Disorders", 6),
            ("Applied Biology", 16),
        ],
    },
}


def test_cdc_biology_dataset_has_official_source_and_correct_course_metadata():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    assert data["source_url"] == (
        "https://moecdc.gov.np/storage/gallery/1672125632.pdf"
    )
    assert data["source_catalogue_url"].startswith(
        "https://lib.moecdc.gov.np/catalog/opac_css/"
    )
    assert data["source_verified_on"] == "2026-11-26"
    assert data["subject_codes"] == {"11": "Bio. 201", "12": "Bio. 202"}
    assert data["grades"] == [11, 12]
    assert data["credit_hours"] == 5
    assert data["working_hours"] == 160
    assert data["practical_hours"] == 32


def test_cdc_biology_unit_titles_and_hours_match_official_scope_sequence():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    for grade, parts in EXPECTED_UNITS.items():
        grade_content = data["grades_content"][grade]
        grade_total = 0

        for part_name, expected in parts.items():
            units = grade_content[part_name]
            actual = [(unit["title"], unit["hours"]) for unit in units]

            assert actual == expected
            assert [unit["chapter"] for unit in units] == list(range(
                1 if part_name == "part_a_botany" else 6,
                6 if part_name == "part_a_botany" else 11,
            ))
            assert all(unit["topics"] and unit["outcomes"] for unit in units)
            grade_total += sum(unit["hours"] for unit in units)

        assert grade_total == 128


