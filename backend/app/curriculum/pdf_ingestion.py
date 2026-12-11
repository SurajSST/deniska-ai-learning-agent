from __future__ import annotations

import hashlib
from io import BytesIO
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.students.models import CurriculumIngestionIssue, CurriculumSource
from backend.app.curriculum.retrieval import ingest_passage

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 1000
PASSAGE_CHUNK_CHARS = 20000


def ingest_pdf_bytes(
    db: Session,
    *,
    source_id: str,
    pdf_bytes: bytes,
    reader_factory: Callable | None = None,
) -> dict:
    """Extract born-digital PDF text by page; all passages remain unreviewed."""
    if not pdf_bytes or len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError("PDF must be between 1 byte and 20 MB.")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("Uploaded document is not a valid PDF file.")

    source = db.get(CurriculumSource, source_id)
    if source is None:
        raise ValueError("Curriculum source does not exist.")
    if source.verification_status == "verified":
        raise ValueError("Published source versions are immutable. Create a new source version to replace a document.")

    digest = hashlib.sha256(pdf_bytes).hexdigest()
    if source.document_sha256 == digest:
        return {
            "status": "already_ingested",
            "document_sha256": digest,
            "page_count": 0,
            "pages_with_text": 0,
            "pages_requiring_ocr": [],
            "passages_created": 0,
            "note": "This exact PDF has already been processed for this source version.",
        }
    if source.document_sha256 and source.document_sha256 != digest:
        raise ValueError("A different PDF is already registered for this source version. Create a new version instead of overwriting it.")

    if reader_factory is None:
        from pypdf import PdfReader
        reader_factory = PdfReader
    try:
        reader = reader_factory(BytesIO(pdf_bytes))
        if getattr(reader, "is_encrypted", False):
            raise ValueError("Encrypted PDFs are not supported; provide an accessible official copy.")
        pages = reader.pages
        page_count = len(pages)
        if page_count < 1 or page_count > MAX_PDF_PAGES:
            raise ValueError("PDF must contain between 1 and 1,000 pages.")
        passages_created = 0
        pages_with_text = 0
        pages_requiring_ocr: list[int] = []
        duplicates = 0
        for page_number, page in enumerate(pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                pages_requiring_ocr.append(page_number)
                continue
            pages_with_text += 1
            for offset in range(0, len(text), PASSAGE_CHUNK_CHARS):
                chunk = text[offset:offset + PASSAGE_CHUNK_CHARS].strip()
                if not chunk:
                    continue
                _, created = ingest_passage(
                    db,
                    source_id=source_id,
                    page_start=page_number,
                    page_end=page_number,
                    section_label=f"PDF page {page_number}",
                    language=source.language,
                    content_text=chunk,
                )
                passages_created += int(created)
                duplicates += int(not created)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("The PDF could not be read. Check that it is a valid, accessible PDF.") from exc

    for page_number in pages_requiring_ocr:
        issue = db.scalar(select(CurriculumIngestionIssue).where(
            CurriculumIngestionIssue.source_id == source_id,
            CurriculumIngestionIssue.issue_type == "ocr_required",
            CurriculumIngestionIssue.page_number == page_number,
        ))
        if issue is None:
            db.add(CurriculumIngestionIssue(
                source_id=source_id,
                issue_type="ocr_required",
                page_number=page_number,
                detail=f"No extractable text was found on PDF page {page_number}; OCR and review are required.",
            ))
    source.document_sha256 = digest
    source.ingestion_status = "extracted" if pages_with_text else "ocr_required"
    db.flush()
    return {
        "status": "extracted_needs_review" if pages_with_text else "ocr_required",
        "document_sha256": digest,
        "page_count": page_count,
        "pages_with_text": pages_with_text,
        "pages_requiring_ocr": pages_requiring_ocr,
        "passages_created": passages_created,
        "duplicate_passages": duplicates,
        "passages_verification_status": "unreviewed",
        "raw_pdf_retained": False,
        "note": (
            "Extracted text is stored as unreviewed page passages. The original PDF bytes are not retained. "
            "Scanned or empty pages require OCR and human review before publication."
        ),
    }
