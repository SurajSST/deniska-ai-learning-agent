from pathlib import Path

from scripts.validate_curriculum_matrix import validate_matrix


def test_repository_curriculum_matrix_is_valid():
    root = Path(__file__).resolve().parents[1]
    assert validate_matrix(root / "docs" / "CURRICULUM_COVERAGE_MATRIX.csv") == []


def test_matrix_rejects_duplicate_ids_and_unsecure_urls(tmp_path):
    matrix = tmp_path / "matrix.csv"
    matrix.write_text(
        "record_id,grade,programme_or_stream,requirement,subject_or_collection,version_or_year,official_source_url,evidence_level,source_status,coverage_status,validation_notes\n"
        "DUP,11,General,Compulsory,English,2082,http://example.test,CDC,identified,needs_download,verify\n"
        "DUP,12,General,Compulsory,Nepali,2082,https://example.test,CDC,identified,needs_download,verify\n",
        encoding="utf-8",
    )
    errors = validate_matrix(matrix)
    assert any("duplicate record_id" in error for error in errors)
    assert any("must use HTTPS" in error for error in errors)
