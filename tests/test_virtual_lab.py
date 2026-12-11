from fastapi.testclient import TestClient

from backend.app.main import app


def test_virtual_lab_page_and_assets_are_served():
    with TestClient(app) as client:
        page = client.get("/virtual-lab")
        assert page.status_code == 200
        assert "virtual laboratory" in page.text.lower()
        assert "/virtual-lab-assets/virtual_lab.css" in page.text

        css = client.get("/virtual-lab-assets/virtual_lab.css")
        js = client.get("/virtual-lab-assets/virtual_lab.js")
        assert css.status_code == 200
        assert js.status_code == 200
