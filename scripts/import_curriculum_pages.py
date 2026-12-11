"""Import extracted page JSONL into the review-only curriculum passage store."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.app.curriculum.retrieval import ingest_passage
from backend.app.students.models import CurriculumSource


def import_page_records(db: Session, *, source_id: str, records: list[dict[str, Any]], expected_page_count: int) -> dict[str, Any]:
    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source record does not exist.")
    if not records:
        raise ValueError("No extracted page records were supplied.")
    if expected_page_count < 1 or len(records) != expected_page_count:
        raise ValueError("The extracted JSONL must contain exactly the expected PDF page count.")
    created = 0
    duplicates = 0
    pages_needing_ocr_or_review: list[int] = []
    seen_pages: set[int] = set()
    for record in records:
        if record.get("source_key") != source.source_key:
            raise ValueError("Extracted page source_key does not match the selected source.")
        if record.get("version") != source.version_label:
            raise ValueError("Extracted page version does not match the selected source.")
        if record.get("official_source_url") != source.source_url:
            raise ValueError("Extracted official URL does not match the selected source record.")
        if source.document_sha256 and record.get("document_sha256") != source.document_sha256:
            raise ValueError("Extracted PDF SHA-256 does not match the registered source file.")
        if not source.document_sha256:
            raise ValueError("Register and verify the original PDF SHA-256 before importing pages.")
        page_start = int(record.get("page_start", 0))
        page_end = int(record.get("page_end", 0))
        if page_start in seen_pages or page_start < 1 or page_end != page_start:
            raise ValueError("Each JSONL record must represent one unique physical PDF page.")
        seen_pages.add(page_start)
        text = str(record.get("content_text") or "").strip()
        if not text:
            pages_needing_ocr_or_review.append(page_start)
            continue
        _, inserted = ingest_passage(
            db,
            source_id=source.id,
            page_start=page_start,
            page_end=page_end,
            content_text=text,
            section_label=str(record.get("section_label") or ""),
            language=str(record.get("language") or source.language),
        )
        created += int(inserted)
        duplicates += int(not inserted)
    if seen_pages != set(range(1, expected_page_count + 1)):
        raise ValueError("Extracted JSONL is missing one or more physical PDF pages.")
    db.flush()
    return {
        "source_id": source.id,
        "pages_seen": len(records),
        "passages_created": created,
        "duplicates_skipped": duplicates,
        "pages_needing_ocr_or_blank_review": pages_needing_ocr_or_review,
        "verification_status": "unreviewed",
        "source_status_changed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--expected-page-count", type=int, required=True)
    args = parser.parse_args()
    from backend.app.students.database import ensure_schema, get_engine
    from sqlalchemy.orm import Session as DbSession

    records = [json.loads(line) for line in args.jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    engine = get_engine()
    ensure_schema(engine)
    with DbSession(engine) as db:
        try:
            result = import_page_records(db, source_id=args.source_id, records=records, expected_page_count=args.expected_page_count)
            db.commit()
        except Exception:
            db.rollback()
            raise
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
