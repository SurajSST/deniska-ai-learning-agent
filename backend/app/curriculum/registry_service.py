from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.curriculum.source_register import CURRICULUM_SOURCE_REGISTER
from backend.app.students.models import CurriculumSource


def sync_discovered_sources(db: Session) -> dict:
    """Insert discovered official source records without downgrading reviewed records."""
    created = 0
    existing = 0
    for item in CURRICULUM_SOURCE_REGISTER:
        record = db.scalar(select(CurriculumSource).where(
            CurriculumSource.source_key == item["source_key"],
            CurriculumSource.version_label == item["version_label"],
        ))
        if record:
            existing += 1
            continue
        db.add(CurriculumSource(
            source_key=item["source_key"],
            issuer=item["issuer"],
            title=item["title"],
            source_url=item["source_url"],
            framework=item["framework"],
            version_label=item["version_label"],
            ingestion_status="identified",
            verification_status="unverified",
        ))
        created += 1
    db.commit()
    return {
        "created": created,
        "already_present": existing,
        "total_registered": len(CURRICULUM_SOURCE_REGISTER),
        "status": "discovery_only",
        "note": "Source registration does not download, ingest, review or publish curriculum content.",
    }
