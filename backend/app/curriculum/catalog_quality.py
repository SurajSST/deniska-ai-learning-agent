from __future__ import annotations

from collections import Counter
from typing import Any

PUBLISHABLE_SOURCE_STATES = {"verified"}
PUBLISHABLE_INGESTION_STATES = {"reviewed", "complete"}
REQUIRED_NODE_TYPES = {
    "subject", "unit", "chapter", "topic", "subtopic",
    "vocabulary", "learning_outcome",
}


def evaluate_publication_readiness(
    source: dict[str, Any],
    nodes: list[dict[str, Any]],
    required_sections: list[str],
    covered_sections: list[str],
    low_confidence_threshold: int = 90,
) -> dict[str, Any]:
    """Fail closed: a source cannot be published while coverage or review is incomplete."""
    issues: list[str] = []
    if source.get("verification_status") not in PUBLISHABLE_SOURCE_STATES:
        issues.append("source_not_verified")
    if source.get("ingestion_status") not in PUBLISHABLE_INGESTION_STATES:
        issues.append("source_not_fully_reviewed")

    missing_sections = sorted(set(required_sections) - set(covered_sections))
    if missing_sections:
        issues.append("required_sections_missing")

    unreviewed_nodes = [
        str(node.get("node_code", "unknown"))
        for node in nodes
        if node.get("verification_status") != "verified"
    ]
    if unreviewed_nodes:
        issues.append("nodes_not_verified")

    low_confidence_nodes = [
        str(node.get("node_code", "unknown"))
        for node in nodes
        if node.get("extraction_confidence") is not None
        and int(node["extraction_confidence"]) < low_confidence_threshold
    ]
    if low_confidence_nodes:
        issues.append("low_confidence_extraction_requires_review")

    node_types = Counter(str(node.get("node_type", "")) for node in nodes)
    missing_node_types = sorted(REQUIRED_NODE_TYPES - set(node_types))
    if missing_node_types:
        issues.append("hierarchy_types_missing")

    total = len(required_sections)
    coverage_percent = round((100 * (total - len(missing_sections)) / total), 1) if total else 0.0
    return {
        "publishable": not issues,
        "status": "ready_for_publication" if not issues else "blocked",
        "issues": issues,
        "required_sections": total,
        "covered_sections": total - len(missing_sections),
        "coverage_percent": coverage_percent,
        "missing_sections": missing_sections,
        "unverified_nodes": unreviewed_nodes,
        "low_confidence_nodes": low_confidence_nodes,
        "node_type_counts": dict(sorted(node_types.items())),
        "missing_node_types": missing_node_types,
        "low_confidence_threshold": low_confidence_threshold,
    }


def validate_node_source_consistency(nodes: list[dict[str, Any]]) -> list[str]:
    """Return node codes whose parent is missing or belongs to another source."""
    by_id = {str(node.get("id")): node for node in nodes if node.get("id") is not None}
    invalid: list[str] = []
    for node in nodes:
        parent_id = node.get("parent_id")
        if not parent_id:
            continue
        parent = by_id.get(str(parent_id))
        if parent is None or parent.get("source_id") != node.get("source_id"):
            invalid.append(str(node.get("node_code", "unknown")))
    return invalid
