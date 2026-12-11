from backend.app.main import app


def test_curriculum_api_routes_are_mounted_under_versioned_prefix():
    paths = set(app.openapi()["paths"])
    assert "/api/v1/curriculum/subjects" in paths
    assert "/api/v1/curriculum/catalog" in paths
    assert "/api/v1/curriculum/nodes/{node_id}" in paths
    assert "/api/v1/curriculum/search" in paths
    assert "/api/v1/curriculum/source-register" in paths


def test_curriculum_explorer_is_served_as_a_static_website_asset():
    # The website deployment publishes this page from the website directory;
    # the API app intentionally does not expose private curriculum drafts.
    from pathlib import Path

    page = Path(__file__).resolve().parents[1] / "website" / "curriculum-explorer.html"
    assert page.is_file()
    html = page.read_text(encoding="utf-8")
    assert "/curriculum/search?" in html
    assert "citation.title" in html
    assert "citation.page_start" in html
