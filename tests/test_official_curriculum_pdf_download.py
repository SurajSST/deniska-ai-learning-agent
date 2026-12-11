import hashlib
from io import BytesIO

import pytest

from scripts.download_official_curriculum_pdf import download_official_pdf


class FakeResponse(BytesIO):
    def __init__(self, content, url):
        super().__init__(content)
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def geturl(self):
        return self.url


def test_downloader_accepts_pdf_from_cdc_domain_and_records_checksum(tmp_path, monkeypatch):
    content = b"%PDF-1.7\nmock pdf bytes"
    monkeypatch.setattr(
        "scripts.download_official_curriculum_pdf.urlopen",
        lambda request, timeout: FakeResponse(content, "https://lib.moecdc.gov.np/item.pdf"),
    )
    output = tmp_path / "cdc.pdf"
    result = download_official_pdf("https://moecdc.gov.np/item.pdf", output)
    assert output.read_bytes() == content
    assert result["sha256"] == hashlib.sha256(content).hexdigest()
    assert result["download_status"] == "downloaded_unverified"


def test_downloader_rejects_non_cdc_host(tmp_path):
    with pytest.raises(ValueError, match="official CDC"):
        download_official_pdf("https://example.org/file.pdf", tmp_path / "bad.pdf")


def test_downloader_rejects_redirect_outside_cdc_domains(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "scripts.download_official_curriculum_pdf.urlopen",
        lambda request, timeout: FakeResponse(b"%PDF-1.7\n", "https://evil.example/file.pdf"),
    )
    with pytest.raises(ValueError, match="official CDC"):
        download_official_pdf("https://moecdc.gov.np/redirect", tmp_path / "bad.pdf")
    assert not (tmp_path / "bad.pdf").exists()


def test_downloader_rejects_non_pdf_response(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "scripts.download_official_curriculum_pdf.urlopen",
        lambda request, timeout: FakeResponse(b"<html>", "https://lib.moecdc.gov.np/item"),
    )
    with pytest.raises(ValueError, match="did not return a PDF"):
        download_official_pdf("https://lib.moecdc.gov.np/item", tmp_path / "bad.pdf")
