"""Validate the Grade 11–12 CDC discovery matrix without promoting unverified records."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

REQUIRED_COLUMNS = {
    "record_id", "grade", "programme_or_stream", "requirement",
    "subject_or_collection", "version_or_year", "official_source_url",
    "evidence_level", "source_status", "coverage_status", "validation_notes",
}
ALLOWED_GRADES = {"11", "12", "11-12"}
ALLOWED_SOURCE_STATES = {"identified", "needs_document_url", "needs_catalogue_review", "verified"}
ALLOWED_COVERAGE_STATES = {
    "needs_download", "needs_document_url", "needs_direct_document",
    "needs_catalogue_review", "needs_verification", "needs_official_pdf",
    "needs_current_official_pdf", "needs_official_syllabus",
    "mapped", "reviewed", "published",
}


def validate_matrix(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or [])
            missing = REQUIRED_COLUMNS - columns
            if missing:
                return [f"Missing required columns: {', '.join(sorted(missing))}"]
            seen: set[str] = set()
            for line, row in enumerate(reader, start=2):
                if None in row or any(value is None for value in row.values()):
                    errors.append(f"Line {line}: row has an unexpected or missing CSV column")
                    continue
                record_id = (row.get("record_id") or "").strip()
                if not record_id:
                    errors.append(f"Line {line}: record_id is required")
                elif record_id in seen:
                    errors.append(f"Line {line}: duplicate record_id {record_id}")
                seen.add(record_id)
                if (row.get("grade") or "").strip() not in ALLOWED_GRADES:
                    errors.append(f"Line {line}: unsupported grade value")
                if not (row.get("subject_or_collection") or "").strip():
                    errors.append(f"Line {line}: subject_or_collection is required")
                url = (row.get("official_source_url") or "").strip()
                if not url.startswith("https://"):
                    errors.append(f"Line {line}: official_source_url must use HTTPS")
                if (row.get("source_status") or "").strip() not in ALLOWED_SOURCE_STATES:
                    errors.append(f"Line {line}: unsupported source_status")
                if (row.get("coverage_status") or "").strip() not in ALLOWED_COVERAGE_STATES:
                    errors.append(f"Line {line}: unsupported coverage_status")
                if not (row.get("validation_notes") or "").strip():
                    errors.append(f"Line {line}: validation_notes are required")
                if (row.get("coverage_status") or "").strip() == "published" and (row.get("source_status") or "").strip() != "verified":
                    errors.append(f"Line {line}: published coverage requires a verified source")
    except OSError as exc:
        errors.append(f"Unable to read matrix: {exc}")
    except csv.Error as exc:
        errors.append(f"Invalid CSV: {exc}")
    return errors


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    matrix = root / "docs" / "CURRICULUM_COVERAGE_MATRIX.csv"
    errors = validate_matrix(matrix)
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Curriculum coverage matrix is structurally valid: {matrix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
