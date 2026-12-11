"""Extract page-addressable text from an official curriculum PDF into review-only JSONL.

This tool does not publish or verify content. Scanned/image-only PDFs are rejected so
that OCR can be performed and independently checked before import.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from pypdf import PdfReader


def extract_pdf(
    pdf_path: Path,
    output_path: Path,
    *,
    source_key: str,
    version: str,
    official_url: str,
    grade: str,
    subject_code: str,
    language: str,
) -> dict[str, Any]:
    if not official_url.startswith("https://"):
        raise ValueError("The official source URL must use HTTPS.")
    if grade not in {"11", "12", "11-12"}:
        raise ValueError("Grade must be 11, 12 or 11-12.")
    if not source_key.strip() or not version.strip() or not subject_code.strip():
        raise ValueError("Source key, version and subject code are required.")

    raw = pdf_path.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    reader = PdfReader(str(pdf_path), strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("Encrypted PDF cannot be extracted without an authorized password.")

    pages: list[dict[str, Any]] = []
    pages_without_text: list[int] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            pages_without_text.append(page_number)
        pages.append({
                "source_key": source_key,
                "version": version,
                "official_source_url": official_url,
                "document_sha256": checksum,
                "grade": grade,
                "subject_code": subject_code,
                "language": language,
                "page_start": page_number,
                "page_end": page_number,
                "section_label": "",
                "content_text": text,
                "page_extraction_status": "needs_ocr_or_blank_page_review" if not text else "text_extracted_unreviewed",
                "verification_status": "unreviewed",
            })

    if not any(item["content_text"] for item in pages):
        raise ValueError(
            "No selectable text was extracted from any page. This PDF may be scanned; run an approved "
            "OCR workflow and verify every page before importing it."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        for item in pages:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    return {
        "source_key": source_key,
        "document_sha256": checksum,
        "page_count": len(reader.pages),
        "pages_with_text": len(pages) - len(pages_without_text),
        "pages_requiring_ocr_or_blank_review": pages_without_text,
        "output": str(output_path),
        "publication_status": "unreviewed",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-key", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--official-url", required=True)
    parser.add_argument("--grade", choices=("11", "12", "11-12"), required=True)
    parser.add_argument("--subject-code", required=True)
    parser.add_argument("--language", default="ne")
    args = parser.parse_args()
    try:
        result = extract_pdf(
            args.pdf, args.output, source_key=args.source_key,
            version=args.version, official_url=args.official_url,
            grade=args.grade, subject_code=args.subject_code, language=args.language,
        )
    except (OSError, ValueError, Exception) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
