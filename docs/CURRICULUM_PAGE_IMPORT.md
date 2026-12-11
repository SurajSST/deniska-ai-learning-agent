# Importing extracted curriculum pages into the database

After the original PDF has been checked and its SHA-256 recorded on the matching CurriculumSource row, import page JSONL:

```bash
python scripts/import_curriculum_pages.py work/curriculum/pages.jsonl --source-id YOUR_SOURCE_RECORD_ID --expected-page-count ACTUAL_PDF_PAGE_COUNT
```

The importer checks source key, version, official URL, checksum and one-record-per-page identity. Duplicate pages are skipped. Empty pages are reported for OCR or blank-page review. Imported passages remain unreviewed and the source status is never changed by this command.

Do not mark a source or passage verified merely because extraction or import succeeded. Use the subject-review and publication workflow.
