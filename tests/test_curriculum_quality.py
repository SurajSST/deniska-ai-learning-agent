from backend.app.curriculum.catalog_quality import (
    evaluate_publication_readiness,
    validate_node_source_consistency,
)
from backend.app.curriculum.source_register import source_register_status


REQUIRED = ["grade11", "grade12"]
NODES = [
    {"node_code": "S", "node_type": "subject", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "U", "node_type": "unit", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "C", "node_type": "chapter", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "T", "node_type": "topic", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "ST", "node_type": "subtopic", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "V", "node_type": "vocabulary", "verification_status": "verified", "extraction_confidence": 100},
    {"node_code": "LO", "node_type": "learning_outcome", "verification_status": "verified", "extraction_confidence": 100},
]


def test_complete_verified_catalogue_can_pass_publication_gate():
    result = evaluate_publication_readiness(
        {"verification_status": "verified", "ingestion_status": "complete"},
        NODES, REQUIRED, REQUIRED,
    )
    assert result["publishable"] is True
    assert result["coverage_percent"] == 100.0


def test_publication_is_blocked_for_missing_coverage_and_unverified_source():
    result = evaluate_publication_readiness(
        {"verification_status": "unverified", "ingestion_status": "identified"},
        NODES, REQUIRED, ["grade11"],
    )
    assert result["publishable"] is False
    assert "source_not_verified" in result["issues"]
    assert "source_not_fully_reviewed" in result["issues"]
    assert result["missing_sections"] == ["grade12"]
    assert result["coverage_percent"] == 50.0


def test_low_confidence_or_unreviewed_nodes_block_publication():
    nodes = [dict(node) for node in NODES]
    nodes[3]["extraction_confidence"] = 65
    nodes[3]["verification_status"] = "unreviewed"
    result = evaluate_publication_readiness(
        {"verification_status": "verified", "ingestion_status": "complete"},
        nodes, REQUIRED, REQUIRED,
    )
    assert result["publishable"] is False
    assert "low_confidence_extraction_requires_review" in result["issues"]
    assert "nodes_not_verified" in result["issues"]


def test_nodes_must_not_reference_missing_or_cross_source_parents():
    nodes = [
        {"id": "parent", "source_id": "source-a", "node_code": "P"},
        {"id": "child", "source_id": "source-b", "parent_id": "parent", "node_code": "C"},
        {"id": "orphan", "source_id": "source-a", "parent_id": "missing", "node_code": "O"},
    ]
    assert validate_node_source_consistency(nodes) == ["C", "O"]


def test_source_register_never_claims_ingestion_or_catalogue_completeness():
    result = source_register_status()
    assert result["status"] == "discovery_only"
    assert result["complete_catalog_ready"] is False
    assert all(item["ingestion_status"] == "identified" for item in result["sources"])
    assert {item["framework"] for item in result["sources"]} == {
        "CDC_GRADE_11_12", "MEC_UG_ENTRANCE"
    }


def test_public_source_register_endpoint_discloses_incomplete_status():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as client:
        response = client.get("/api/v1/curriculum/source-register")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "discovery_only"
    assert payload["complete_catalog_ready"] is False
    assert len(payload["sources"]) >= 7
    keys = [(item["source_key"], item["version_label"]) for item in payload["sources"]]
    assert len(keys) == len(set(keys))
    index_pages = {int(item["source_url"].split("page=")[1]) for item in payload["sources"] if "category/course--g-/" in item["source_url"] and "page=" in item["source_url"]}
    assert set(range(1, 10)).issubset(index_pages)
