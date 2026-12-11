# Curriculum Phase Progress

Updated: 2026-11-21

## Phase 0 — official inventory

Status: **in progress — discovery matrix created, not yet complete or academically verified**

### Completed in this increment
- Added a structured CSV coverage matrix at `docs/CURRICULUM_COVERAGE_MATRIX.csv`.
- Captured CDC-listed Grade 11–12 items with explicit grade evidence separately from collection-level catalogue records.
- Added programme and collection discovery rows for technical/vocational, Sanskrit/Gurukul, mother-tongue/local language, and accessible/special-group catalogues.
- Recorded the newly surfaced CDC Computer Science curriculum listing for Grades 11–12 (published in the current CDC index in 2083) as identified but not downloaded or verified.
- Kept all subject rows at `needs_verification`; no row is marked published or complete.

### Known gaps
- Download and inspect each official PDF; record direct PDF URL, file checksum, publication/effective date, language, page count and amendment relationship.
- Extract every subject from elective Parts 2–6 and the technical/vocational catalogue.
- Confirm Grade 11 versus Grade 12 applicability and compulsory/elective/stream rules from the actual documents.
- Compare older curriculum versions with current amendments, especially the 2082 Social Studies update and the newly listed 2083 Computer Science curriculum.
- Add chapter/unit, learning outcome, practical/project and assessment coverage rows after PDF extraction.
- Have a subject expert review the completed inventory.

#### Additional source reconciliation completed
- Confirmed CDC E-Library resource 11296 is the catalogue record for the 2082 Grades 11–12 Environmental Science curriculum.
- Confirmed CDC E-Library resource 11319 is the catalogue record for the 2082 Grades 11–12 Social Studies curriculum.
- Confirmed the CDC Library catalogue identifies the 2078 Mathematics Grades 11–12 curriculum as a compulsory-subject record.
- Corrected the Computer Science discovery URL to CDC curriculum index page 1; direct document and subject status remain unverified.
- Environmental Science is identified as elective in the CDC curriculum-approval bulletin; implementation timing still needs careful reconciliation.

### Phase 1 tooling added
- Added a page-addressable PDF extraction CLI that records the document SHA-256, source metadata, grade, subject and page numbers in JSONL.
- Extraction output is explicitly unreviewed; the tool rejects non-HTTPS source links and scanned/blank PDFs that need OCR.
- Added tests for source URL validation and OCR-required handling.
- Added the PDF ingestion runbook, including hierarchy mapping, reviewer checks, controlled storage and publication gates.

### CDC Council-resolution reconciliation
- CDC's 2082 half-year bulletin records the 66th Council meeting decision: Grade 11–12 Social Studies is compulsory; the subject name is standardized as Social Studies across Grades 4–12.
- The same resolution identifies Grade 11–12 Environmental Science as elective.
- The bulletin describes an examination transition from academic year 2083, feedback-based revision and gradual implementation from 2084. The curriculum inventory therefore records transition timing separately from the PDF's publication year.
- The Grade 11–12 Computer Science curriculum is confirmed as a CDC index listing published 18 Sawan 2083, but its direct PDF, subject requirement and effective year are still unverified.
- Added a CSV validator and tests. The validator rejects duplicate IDs, malformed rows, insecure URLs, unknown status values and any attempt to mark an unverified source as published.
- Added the lesson-package standard covering learning outcomes, explanations, worked examples, diagrams, practice, answer keys, misconceptions, assessment rubrics, citations and publication gates.

## Accuracy rule
The matrix is a discovery register, not a declaration of the national curriculum's complete subject list. A catalogue category is not proof that every item in that category applies to Grades 11–12. No student-facing subject is considered published until its source and full coverage are verified.


## Phase 1 — source acquisition and completeness controls (2026-11-21 update)

- Added a CDC-domain-only PDF downloader with redirect-host checks, PDF signature validation, a 100 MB size ceiling and SHA-256 recording.
- Updated PDF extraction so every physical PDF page is represented in JSONL; pages with no selectable text are explicitly flagged for OCR or blank-page review.
- Added a database importer that validates source key, version, exact official URL, PDF checksum and complete contiguous physical page coverage. Imported passages remain unreviewed and never change source publication state.
- Added a read-only source coverage audit and CLI. It checks every page, reviewed table-of-contents sections, Grade 11/12 hierarchy nodes, valid page ranges, parent verification, unresolved ingestion issues and source checksum. A reviewed blank/non-text page may be accounted for only by a page-specific resolved issue; a resolved OCR task without imported text does not count.
- Added a structured lesson-package draft schema and strict citation/reviewer publication validation, plus automated tests.
- Located and registered an official CDC-hosted historical Computer Science 2076 PDF separately from the new 2083 CDC listing. The historical PDF contains grade-wise outcomes and scope/sequence, but is not assumed to be the current syllabus.
- Backend CI for commit `df2e499b539354d7422579ef38a4763747f1f10e` passed on Python 3.12 and 3.14. New coverage-audit and source-register commits have fresh CI runs in progress; do not treat them as passed until their run concludes.

### Remaining blockers

- The actual PDF binaries for 2082 Environmental Science and 2082 Social Studies are still not acquired; their catalogue records alone are not enough to extract and map pages.
- The direct document for the 2083 Computer Science listing remains unidentified. The 2076 Computer Science PDF is historical evidence only.
- The complete subject inventory, current version/effective-date reconciliation, all page extractions/OCR, hierarchy mapping and human review remain outstanding.
