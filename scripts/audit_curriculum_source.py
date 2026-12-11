"""Run a read-only completeness audit against a registered CDC curriculum source."""
from __future__ import annotations

import argparse
import json

from backend.app.curriculum.coverage_audit import audit_curriculum_source_coverage


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--expected-page-count", required=True, type=int)
    args = parser.parse_args()

    from backend.app.students.database import ensure_schema, get_engine
    from sqlalchemy.orm import Session

    engine = get_engine()
    ensure_schema(engine)
    with Session(engine) as db:
        report = audit_curriculum_source_coverage(
            db, source_id=args.source_id, expected_page_count=args.expected_page_count,
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready_for_publication_review"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
