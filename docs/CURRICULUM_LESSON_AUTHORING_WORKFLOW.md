# Grade 11–12 lesson authoring and publication workflow

## Required lesson structure

1. Verified learning outcomes copied faithfully from the official CDC curriculum.
2. Student-friendly explanation, section by section.
3. Key terms with Nepali/English equivalents where useful.
4. Worked examples with every solution step and cited pages.
5. Guided practice with hints and a fully explained solution.
6. Independent practice at easy, medium and challenge levels.
7. Complete answer key with reasoning, not only final answers.
8. Common misconceptions and corrections.
9. Nepal-relevant applications and practical/project tasks when the curriculum calls for them.
10. Recap, self-check and assessment rubric.

## Automated authoring gates

The lesson_packages module creates a blank, source-linked draft and validates completeness. It never fills missing official chapter names or outcomes with guesses. Every explanation, worked example, practice task and answer-key item must cite a verified page passage. Draft completeness is not official approval.

Publication requires a verified and completely ingested source version, verified curriculum node and passages, a qualified subject reviewer, source-page comparison, independent answer-key checking, and explicit publication approval.

## AI Tutor, Quiz and progress

The Tutor receives only verified curriculum passages and, when a learner selects a topic, the selected lesson's source version and exact page ranges. An unpublished selected topic is rejected rather than answered under a false CDC attribution.

The quiz engine draws only verified questions tied to verified curriculum nodes and page passages. Scoring is server-side. Topic mastery requires repeated evidence and delayed recall; one high score does not mark a topic mastered.

## PDF acquisition and extraction

Follow CURRICULUM_PDF_INGESTION_RUNBOOK.md and scripts/extract_curriculum_pdf.py. Keep original PDFs in controlled storage, record SHA-256 and page count, preserve each page as a separate extraction record, and manually compare OCR output with page images. Do not commit copyrighted source PDFs to the repository.

## Current limitation

CDC catalogue records have been identified, but official PDF binaries have not yet been acquired. No official chapter hierarchy or learning outcome has therefore been populated from those documents. The workflow and validation gates are ready; content completion awaits the source files and subject review.
