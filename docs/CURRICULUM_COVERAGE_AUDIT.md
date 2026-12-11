# Curriculum source coverage audit

Run this read-only audit before requesting publication review. It does not change source or lesson status.

The audit checks:
- every physical PDF page is represented by at least one verified passage, or by a resolved page-specific issue (for example a genuinely blank separator page);
- all required table-of-contents sections have a reviewed page range and at least one verified hierarchy node mapped within that range;
- every curriculum node belongs to Grade 11 or 12, is verified, has a valid page range, and has a verified parent when one is declared;
- learning-outcome nodes contain a source-derived outcome;
- source checksum, verification and ingestion state are complete;
- no unresolved OCR, extraction or other ingestion issues remain.

The audit result `ready_for_publication_review` means only that automated completeness checks passed. It does not publish content or replace qualified subject review.

Use `audit_curriculum_source_coverage(db, source_id=..., expected_page_count=...)` from a database session. The expected page count must be taken from the inspected original PDF, not guessed from extracted JSONL.


## Command-line audit

```bash
python scripts/audit_curriculum_source.py --source-id YOUR_SOURCE_RECORD_ID --expected-page-count ACTUAL_PDF_PAGE_COUNT
```

Exit code 0 means automated checks are ready for human publication review; exit code 2 means blockers remain. A resolved issue counts as a page exception only when it is a reviewed blank/non-text page. Marking an OCR task resolved without importing verified page text does not count as page coverage.
