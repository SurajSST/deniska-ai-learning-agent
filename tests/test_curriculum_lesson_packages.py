from types import SimpleNamespace

from backend.app.curriculum.lesson_packages import build_lesson_package_draft, validate_lesson_package


def records():
    source = SimpleNamespace(
        id="source-1", issuer="CDC", title="Grade 11 Biology", version_label="2082",
        source_url="https://cdc.gov.np/example.pdf", document_sha256="a" * 64,
        verification_status="verified", ingestion_status="complete",
    )
    node = SimpleNamespace(
        id="node-1", source_id="source-1", node_code="BIO-CELL",
        title="Cell structure", node_type="topic", grade_level=11,
        stream="Science", subject_code="BIO", learning_outcome="Explain cell structure.",
        verification_status="verified", page_start=12, page_end=14,
    )
    passage = SimpleNamespace(
        id="passage-1", source_id="source-1", node_id="node-1",
        page_start=12, page_end=14, section_label="Cell structure",
        verification_status="verified",
    )
    return source, node, passage


def complete_package():
    source, node, passage = records()
    p = build_lesson_package_draft(node=node, source=source, passages=[passage])
    p.update({
        "learning_outcomes": [{"outcome": "Explain cell structure.", "citation_ids": ["passage-1"]}],
        "key_terms": [{"term": "organelle", "definition": "A specialised cell structure.", "citation_ids": ["passage-1"]}],
        "explanations": [{"title": "Cell", "body": "A cell is a basic unit.", "citation_ids": ["passage-1"]}],
        "worked_examples": [{"problem": "Identify the boundary.", "solution": "Cell membrane.", "steps": ["Locate boundary."], "citation_ids": ["passage-1"]}],
        "guided_practice": [{"task": "Label a cell diagram.", "answer": "Labels checked.", "citation_ids": ["passage-1"]}],
        "independent_practice": {
            "easy": [{"task": "Name a cell part.", "expected_answer": "Nucleus", "citation_ids": ["passage-1"]}],
            "medium": [{"task": "Compare two organelles.", "expected_answer": "Comparison.", "citation_ids": ["passage-1"]}],
            "challenge": [{"task": "Explain cell adaptation.", "expected_answer": "Reasoned explanation.", "citation_ids": ["passage-1"]}],
        },
        "answer_key": [{"question": "Name a cell part.", "answer": "Nucleus", "explanation": "Contains genetic material.", "citation_ids": ["passage-1"]}],
        "misconceptions": [{"misconception": "All cells are identical.", "correction": "Cells vary.", "citation_ids": ["passage-1"]}],
        "nepal_applications": [{"context": "Agriculture", "application": "Plant cell study.", "citation_ids": ["passage-1"]}],
        "assessment_rubric": [{"criterion": "Accuracy", "levels": {"excellent": "Accurate", "developing": "Partly accurate"}, "citation_ids": ["passage-1"]}],
        "recap": "Cells are structural and functional units of life.",
        "self_check": "Can you identify the main parts of a cell?",
    })
    return p


def test_draft_is_blank_but_retains_source_page_references():
    source, node, passage = records()
    p = build_lesson_package_draft(node=node, source=source, passages=[passage])
    assert p["status"] == "draft"
    assert p["learning_outcomes"] == []
    assert p["worked_examples"] == []
    assert p["citations"][0]["page_start"] == 12
    errors = validate_lesson_package(p)
    assert any("learning_outcomes" in e for e in errors)
    assert any("worked_examples" in e for e in errors)


def test_complete_lesson_package_passes_structural_gates_without_auto_publishing():
    p = complete_package()
    assert validate_lesson_package(p) == []
    assert p["status"] == "draft"


def test_unverified_citation_blocks_lesson_package():
    p = complete_package()
    p["citations"][0]["verification_status"] = "unreviewed"
    errors = validate_lesson_package(p)
    assert any("verified source passage" in e for e in errors)
    assert any("unverified passage" in e for e in errors)


def test_each_practice_level_requires_tasks_and_verified_page_citations():
    p = complete_package()
    p["independent_practice"]["challenge"] = []
    p["independent_practice"]["easy"][0]["citation_ids"] = ["unknown"]
    errors = validate_lesson_package(p)
    assert any("independent_practice.challenge" in e for e in errors)
    assert any("independent_practice.easy" in e for e in errors)


def test_publication_requires_subject_reviewer_source_and_answer_key_checks():
    p = complete_package()
    p["status"] = "published"
    errors = validate_lesson_package(p)
    assert any("subject reviewer" in e for e in errors)
    assert any("publication approval" in e for e in errors)
    p["review"].update({
        "subject_reviewer": "Qualified Biology Teacher", "source_pages_checked": True,
        "answer_key_checked": True, "publication_approved": True,
    })
    assert validate_lesson_package(p) == []


def test_incomplete_source_cannot_be_published_even_after_review():
    p = complete_package()
    p["status"] = "published"
    p["review"].update({
        "subject_reviewer": "Reviewer", "source_pages_checked": True,
        "answer_key_checked": True, "publication_approved": True,
    })
    p["source"]["ingestion_status"] = "identified"
    assert any("completely ingested" in e for e in validate_lesson_package(p))



def test_every_lesson_section_requires_a_verified_page_citation():
    p = complete_package()
    p["key_terms"][0]["citation_ids"] = []
    p["nepal_applications"][0]["citation_ids"] = ["unknown"]
    errors = validate_lesson_package(p)
    assert any("key_terms[0] needs page citations" in e for e in errors)
    assert any("nepal_applications[0] cites a missing or unverified passage" in e for e in errors)
