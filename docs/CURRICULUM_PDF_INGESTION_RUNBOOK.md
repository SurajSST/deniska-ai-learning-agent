# Curriculum PDF ingestion runbook

This workflow is deliberately split into extraction, mapping, review and publication. Extraction alone never makes a lesson visible to students.

## 1. Obtain the official source

- Download the exact PDF from a CDC page or CDC Library record.
- Record the official page URL and catalogue resource ID.
- Confirm Grade 11/12 applicability, subject requirement, publication date and effective academic year.
- Keep the untouched original file in the approved private source store; do not commit copyrighted textbooks or full PDFs to Git.
- Record the SHA-256 checksum.

## 2. Extract page text

Install backend dependencies, then run from the repository root:

```bash
python scripts/extract_curriculum_pdf.py path/to/official-curriculum.pdf \
  --output work/curriculum/source-pages.jsonl \
  --source-key cdc-grade-11-12-example \
  --version 2082 \
  --official-url https://moecdc.gov.np/content/example/ \
  --grade 11-12 \
  --subject-code EXAMPLE \
  --language ne
```

The JSONL output contains one record per page, document checksum and page range. All extracted records are marked `unreviewed`. If the PDF has no selectable text, the tool stops and instructs the operator to use OCR. OCR output must be checked against page images; do not trust OCR confidence alone.

## 3. Map curriculum hierarchy

Create source-linked nodes in this order:
- subject
- unit/area
- chapter/topic
- learning outcome
- practical/project/assessment component where present

Every node must retain grade, subject code, stream/programme, official section and exact source page range. Preserve grade 11 and grade 12 separately even when a combined PDF is used.

## 4. Import and review

Use the curriculum source and passage ingestion functions in `backend/app/curriculum/retrieval.py`. Imported passages and terms remain unreviewed. A qualified subject reviewer must compare:
- extracted text against the original PDF page;
- topic and learning-outcome mapping against the official curriculum;
- calculations, formulas, units, diagrams and answer keys;
- Nepali terminology and English equivalents.

Only the existing reviewer workflow may mark source, node and passage records verified. Do not update database statuses manually to bypass review.

## 5. Publish

A source is eligible for student API visibility only after complete page coverage, reviewer verification and publication approval. Run the full Python test suite and confirm that the student explorer displays the new source and page citations. Keep the previous curriculum version available for audit and record any supersession relationship.

## Copyright and safety

Do not commit or publicly redistribute complete official textbooks or source PDFs. Keep copyrighted source material in controlled storage, expose only what the applicable licence permits, and write original explanations and practice questions. Always label original practice questions as original; never represent them as official NEB questions.
