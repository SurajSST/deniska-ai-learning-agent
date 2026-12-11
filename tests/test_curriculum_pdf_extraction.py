import json
from pathlib import Path

import pytest
from pypdf import PdfWriter

from scripts.extract_curriculum_pdf import extract_pdf


def test_extractor_rejects_non_https_source(tmp_path):
    pdf = tmp_path / "source.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    with pdf.open("wb") as handle:
        writer.write(handle)
    with pytest.raises(ValueError, match="HTTPS"):
        extract_pdf(
            pdf, tmp_path / "out.jsonl", source_key="cdc-test", version="2082",
            official_url="http://example.test/source.pdf", grade="11",
            subject_code="TEST", language="en",
        )


def test_extractor_rejects_image_only_or_blank_pdf_and_never_publishes(tmp_path):
    pdf = tmp_path / "scanned.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    with pdf.open("wb") as handle:
        writer.write(handle)
    with pytest.raises(ValueError, match="OCR workflow"):
        extract_pdf(
            pdf, tmp_path / "out.jsonl", source_key="cdc-test", version="2082",
            official_url="https://example.test/source.pdf", grade="11",
            subject_code="TEST", language="en",
        )
    assert not (tmp_path / "out.jsonl").exists()
