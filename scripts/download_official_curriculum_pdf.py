"""Download a CDC-hosted curriculum PDF with host, redirect and file-signature checks."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOSTS = {"moecdc.gov.np", "www.moecdc.gov.np", "lib.moecdc.gov.np"}
MAX_BYTES = 100 * 1024 * 1024


def _check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("Only HTTPS URLs on official CDC domains are allowed.")


def download_official_pdf(url: str, output: Path, *, max_bytes: int = MAX_BYTES) -> dict:
    _check_url(url)
    request = Request(url, headers={"User-Agent": "DeniskaCurriculumIngest/1.0"})
    digest = hashlib.sha256()
    total = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".part")
    try:
        with urlopen(request, timeout=30) as response, temporary.open("wb") as handle:
            final_url = response.geturl()
            _check_url(final_url)
            prefix = response.read(5)
            if prefix != b"%PDF-":
                raise ValueError("CDC URL did not return a PDF file.")
            handle.write(prefix)
            digest.update(prefix)
            total += len(prefix)
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError("PDF exceeds the configured download size limit.")
                handle.write(chunk)
                digest.update(chunk)
        temporary.replace(output)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {
        "output": str(output),
        "official_url": url,
        "final_url": final_url,
        "size_bytes": total,
        "sha256": digest.hexdigest(),
        "download_status": "downloaded_unverified",
        "note": "Verify title, grade, subject, version and page count before ingestion.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Exact PDF URL copied from an official CDC page or E-Library record")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = download_official_pdf(args.url, args.output)
    except Exception as exc:
        parser.error(str(exc))
    import json
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
