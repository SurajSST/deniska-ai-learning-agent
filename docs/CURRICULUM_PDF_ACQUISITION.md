# CDC PDF acquisition and ingestion commands

1. Copy the exact PDF URL from the official CDC page or CDC E-Library record. Do not construct a guessed URL.
2. Download only from the allow-listed CDC HTTPS domains:

```bash
python scripts/download_official_curriculum_pdf.py "https://lib.moecdc.gov.np/exact-file-link" --output work/curriculum/source.pdf
```

The downloader checks the initial and redirected host, PDF signature, maximum size and SHA-256. A downloaded file remains unverified until its title, grade, subject, edition and page count are checked.

3. Extract page-addressable JSONL:

```bash
python scripts/extract_curriculum_pdf.py work/curriculum/source.pdf --output work/curriculum/pages.jsonl --source-key cdc-grade-11-12-example --version 2082 --official-url "https://lib.moecdc.gov.np/exact-file-link" --grade 11-12 --subject-code EXAMPLE --language ne
```

Every physical PDF page gets a JSONL record. Pages without selectable text are retained and marked for OCR or blank-page review. A fully scanned PDF requires an approved OCR pass before text import.
