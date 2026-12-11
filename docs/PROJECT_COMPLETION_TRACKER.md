# Deniska AI Learning Companion — Completion Tracker

Last reviewed: 2026-11-24
Working branch: `development`
Product learning scope: **Nepal +2 Science, Grades 11 and 12 only**
Device architecture: **Raspberry Pi 4 Model B is the sole active controller**
Release branch: `main` (do not modify or merge without explicit approval)

The project is deliberately narrowed to +2 Science. Do not build or populate Humanities, Management, Education, technical/vocational, Sanskrit/Gurukul or other non-Science curriculum tracks. Subject selection and compulsory/elective status must be checked against the latest CDC/NEB documents before publication.

## In-scope learning catalogue

- Physics — Grades 11 and 12
- Chemistry — Grades 11 and 12
- Biology — Grades 11 and 12, with Botany and Zoology mapped as curriculum sections/tracks where the official syllabus defines them
- Mathematics — Grades 11 and 12
- Computer Science — Grades 11 and 12 only after confirming the latest CDC version and its applicability to +2 Science
- Compulsory English and Nepali — Grades 11 and 12

The exact subject combinations, codes, versions, course hours and compulsory/elective status are not inferred from this list; verify them from the current official CDC/NEB source for each grade.

## Entrance preparation

Maintain entrance preparation as a separate syllabus framework, not as a substitute for the NEB Grade 11–12 curriculum.

- IOE Engineering: Physics, Chemistry and Mathematics.
- MEC/MBBS: Physics, Chemistry, Botany, Zoology and Mental Agility.

Only map questions to a current official IOE/MEC syllabus. Label generated questions as original practice, never as official past questions unless sourced and licensed appropriately.

## Current verified implementation

| Area | Implemented capability | Remaining acceptance condition |
|---|---|---|
| Scope | This tracker and coverage matrix are +2 Science focused | Enforce Science-only stream/subject selection in every API and UI entry point |
| PDF intake | CDC-host allow-listed downloader, PDF signature/size checks, SHA-256 | Obtain exact official PDFs for each in-scope subject/version |
| PDF extraction | Page-addressable JSONL; empty pages retained and flagged | OCR scanned pages; compare all pages against original PDFs |
| Import | Idempotent page importer; source key, version, URL, hash and page-count checks | Import each in-scope PDF and verify page coverage |
| Coverage audit | Page, section, node, issue and publication-readiness audit | Register and review actual +2 Science TOCs and page ranges |
| Curriculum hierarchy | Source-linked nodes with page ranges and learning outcomes | Map Grade 11/12, subject, Botany/Zoology, unit, chapter, topic and outcomes |
| Lesson authoring | Structured lesson package draft and citation/publication validation | Author cited explanations, definitions, worked examples, exercises and reviewed answer keys |
| Question bank | Source/node/passage-linked MCQ and true/false creation, review and verification | Build topic-wise NEB practice and separate IOE/MEC banks |
| Student assessments | Server-scored attempts, ownership checks, answer review and mastery evidence | End-to-end tests using published +2 Science lessons |
| Progress | Goals, activity records, topic mastery, delayed recall and private overview | Validate Grade 11-to-12 progression and entrance preparation journeys |
| AI Tutor | Verified curriculum retrieval and selected-lesson context helpers | Ensure tutor uses retrieved pages, cites evidence and declines unsupported syllabus claims |
| Admin review | Admin-only source, passage, node, question and publication review endpoints | Review actual source content and teacher approval workflow |
| Frontend | Curriculum explorer and learning views exist | Restrict learner onboarding, filters, dashboard and navigation to +2 Science |
| Raspberry Pi 4 hardware | Hardware-independent display/joystick logic, optional I²C LCD and MCP3008 adapters, Pi runtime heartbeat/capability APIs, private admin status view | Physical Pi tests for LCDs, joystick/ADC, CSI camera, audio and servo safety |
| Pi device management | Authenticated runtime metadata and capability contract; legacy records retained for compatibility | Implement secure Pi-local identity/credential storage and optional student account linking |
| Release | No deployment or main-branch merge performed | Security, accessibility, backup/restore, performance and release sign-off |

## Official source discovery — not yet ingested

The coverage matrix `docs/CURRICULUM_COVERAGE_MATRIX.csv` now contains only +2 Science subjects and the two entrance frameworks. Its records are discovery leads, not proof of completed ingestion. In particular:
- CDC E-Library records previously identified Environmental Science and Social Studies 2082, but these are outside this +2 Science product scope and are not part of the learning catalogue.
- The older Computer Science 2076 PDF is historical only; do not treat it as current.
- Current Computer Science applicability/version, Physics, Chemistry and Biology subject-specific PDFs, Mathematics applicability, and compulsory language versions require exact official-document verification.

## Required completion sequence

1. Acquire the exact official CDC/NEB PDF for each in-scope subject and grade/version; retain URL, title, checksum and page count.
2. Extract every page; OCR scanned pages and resolve extraction issues.
3. Import page-addressable passages and run the coverage audit.
4. Register real table-of-contents sections and map subject → grade → unit → chapter → topic → learning outcome.
5. Verify all mappings and citations against the official PDF.
6. Author lessons with explanation, terminology, examples, worked solutions, guided practice, easy/medium/challenge exercises, answer keys and rubrics.
7. Build separate NEB, IOE and MEC question banks with source/version/topic mapping.
8. Connect verified content to AI Tutor, quizzes, feedback, spaced revision and student mastery.
9. Complete Science-only frontend onboarding, dashboards, teacher review and admin publishing.
10. Run backend/frontend/security/accessibility and mocked Pi hardware-adapter tests in CI; perform physical Pi hardware tests locally.
11. Release only after explicit approval.

## Blockers that cannot be fabricated

- Exact official PDFs and page counts for all in-scope Science subjects have not yet been acquired and ingested.
- The actual chapter/outcome mapping, explanations, worked examples and answer keys need source-based verification and subject-teacher review.
- CI unit tests cannot verify actual Pi GPIO/I²C voltage, LCD addresses, ADC wiring, camera sensor operation, microphone input, speaker output, servo mechanics or power stability.

Never invent chapter titles, official learning outcomes, page citations, exam weightage or official question status. AI-generated content remains draft until checked against the official syllabus and reviewed.

## CI and branch policy

- Backend CI: Python 3.12 and 3.14.
- Hardware CI: Python unit tests and mocked Pi adapters only; physical GPIO, I²C, ADC, camera, audio and servo tests must run on the actual Pi.
- All changes go to `development`.
- Do not merge to `main`, publish curriculum content or deploy without explicit approval.
