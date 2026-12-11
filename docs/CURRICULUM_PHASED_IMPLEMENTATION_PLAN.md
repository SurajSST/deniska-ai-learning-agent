# Phased Grade 11–12 Curriculum Completion Plan

**Project:** Deniska AI Learning Companion  
**Owner workflow:** Work on `development`; do not merge to `main`, publish to production, or replace existing work without explicit owner approval.  
**Curriculum authority:** Nepal Curriculum Development Centre (CDC), with official subject-specific bodies used where a technical/vocational programme is governed by another authority.  
**Core promise:** A learner can choose any published Grade 11 or Grade 12 subject, study every published lesson in understandable language, ask questions, solve worked problems, practise, and track mastery.

## Non-negotiable accuracy rules

1. A subject name or a source-register entry is not a completed curriculum.
2. Do not invent chapters, outcomes, formulas, practicals, marks, or exam requirements to fill a gap.
3. Keep grade, stream/programme, subject code, curriculum version/year, language, source URL, source page and document checksum with every imported item.
4. Separate official curriculum outcomes and syllabus coverage from original teaching explanations, examples, worked solutions and practice questions.
5. Only fully ingested, page-mapped, coverage-checked and reviewer-approved sources can be labelled **verified/published**.
6. Clearly label draft, incomplete, unverified, superseded and published content. Never silently mix versions.
7. Respect copyright: link/reference official documents and create original explanations, worked examples, diagrams and practice material; only reproduce source text when permission/licence allows.
8. For numerical problems, validate worked solutions and units; for diagrams/practicals, check labels, safety and scientific accuracy.
9. Every phase has automated tests plus human academic review. No production publication without owner approval.

## Phase 0 — Foundation and coverage inventory

**Goal:** Establish exactly what exists and what is missing before claiming coverage.

- Inventory all Grade 11 and Grade 12 compulsory subjects, electives, streams, technical/vocational programmes and language variants from current official catalogues. The CDC Library separates general, technical, Sanskrit, audio, local, mother-tongue and older curricula, so Phase 0 must classify these collections instead of assuming one Science/Management/Humanities list is exhaustive.
- Start with the [CDC curriculum catalogue](https://lib.moecdc.gov.np/catalog/opac_css/index.php?id_rubrique=177&lvl=cmspage&pageid=6), [Grade 11–12 general curriculum collection](https://lib.moecdc.gov.np/catalog/opac_css/index.php?id=56&lvl=etagere_see), and [CDC current curriculum index](https://moecdc.gov.np/category/course--g-/).
- Track recently updated entries separately: the CDC index currently lists Social Studies Curriculum 2082 for Grades 11–12 and revised elective curriculum volumes. Older 2076/2077/2078 PDFs must not be assumed current without comparing amendments and applicability.
- Capture official document title, issuing authority, curriculum year/version, grade, subject code, PDF/source URL, publication date and retrieval date.
- Deduplicate documents and identify amendments, replacement versions and missing/broken source links.
- Create a coverage matrix: grade × programme/stream × subject × curriculum version × chapters/units × learning outcomes × practicals/project work × assessment requirements.
- Mark each item `identified`, `downloaded`, `extracted`, `mapped`, `reviewed`, or `published`.
- Add a visible learner-facing coverage indicator so unavailable subjects are not mistaken for completed ones.

**Exit gate:** A reviewed inventory with every official subject classified and gaps explicitly listed. No claim of complete coverage.

## Phase 1 — Source collection and document ingestion

- Collect official curriculum PDFs and approved source documents, retaining their original files and checksums.
- Extract text, tables, equations, figures, learning outcomes, practical work and assessment structures.
- Preserve page numbers and section headings; OCR scanned pages where needed.
- Detect missing pages, garbled text, duplicated pages, extraction errors and broken equation/table layouts.
- Map each extracted item to grade, subject, curriculum version, chapter/unit, topic and outcome.
- Produce a per-source ingestion report and a per-subject coverage manifest.

**Exit gate:** Every required page/section is accounted for; extraction and coverage checks pass; a reviewer can trace each syllabus item back to its official page.

## Phase 2 — Build complete subject learning content

For every chapter and topic, create a consistent lesson package:

1. Lesson title and where it sits in the official syllabus.
2. Prerequisites and measurable learning outcomes.
3. Clear explanation in student-friendly language; Nepali and English support where appropriate.
4. Key terms, definitions, laws, principles and formulae with units.
5. Step-by-step worked examples, including reasoning and common mistakes.
6. Diagrams, labelled figures, tables, demonstrations and practical/lab instructions where relevant.
7. Real-life applications and connections to earlier/later topics.
8. A concise revision summary and glossary.
9. Practice questions at recall, understanding, application and higher-order levels.
10. Fully explained answer keys and marking guidance, checked by a subject reviewer.

**Subject-specific standards:**
- Mathematics/accounting/physics/chemistry: show every calculation step, formula substitution, units, assumptions and answer checks.
- Biology/geography/environment: accurate labelled diagrams, processes, examples and practical interpretation.
- English/Nepali/languages: reading, vocabulary, grammar, writing models and rubrics.
- Social studies/economics/business: concepts, data interpretation, case studies and balanced examples.
- Computer science: algorithms, worked code, tracing, exercises and safe practicals.
- Technical/vocational subjects: competency outcomes, tools/materials, procedures, safety and performance checklists.

**Exit gate:** Every syllabus topic has a reviewed lesson package or is explicitly flagged as awaiting content. No empty chapter marked complete.

## Phase 3 — Student learning experience (frontend + backend)

- Grade 11/12 selection, programme/stream and subject catalogue with truthful coverage status.
- Subject overview with syllabus outcomes, chapters, estimated learning path and completion progress.
- Chapter/topic navigation and readable lesson pages (mobile-first, low-bandwidth friendly).
- Nepali/English content-language selection when reviewed translations exist.
- Save/resume, bookmarks, notes and lesson completion.
- Search across published lessons, glossary, formulae and worked examples.
- Accessible equations, diagrams, captions and keyboard/screen-reader navigation.
- APIs enforce authentication and return only the learner-authorized, published curriculum version.

**Exit gate:** A student can navigate from grade to subject to every published chapter/topic and read it reliably on mobile.

## Phase 4 — AI teacher and problem-solving

- Ask a question from any lesson with context restricted to that subject, topic and published sources.
- Explain at the learner's level; support Nepali/English and follow-up questions.
- Give hints before revealing a full solution; allow step-by-step solution requests.
- For maths/science/accounting, check intermediate steps and identify where an error occurred.
- Generate additional practice from reviewed learning outcomes, with validated answers.
- Cite the lesson/source page used; say when evidence is missing rather than guessing.
- Add guardrails against fabricated syllabus claims and incorrect worked answers.

**Exit gate:** Curated test set across subjects passes answer accuracy, citation, step-solving and language-quality review.

## Phase 5 — Practice, examinations and progress

- Topic-level quizzes, question banks and explanations.
- Timed tests and configurable mock examinations aligned to the verified assessment structure.
- Marking rubrics, score history, mastery indicators and targeted revision.
- Teacher/admin tools to review, correct, version and publish learning materials.
- Student progress dashboard and recommendations based on gaps, not unsupported AI guesses.

**Exit gate:** Assessment content maps to verified outcomes and marking rules; score/progress calculations are tested.

## Phase 6 — Complete coverage, quality assurance and release

- Repeat the subject pipeline until the official inventory is fully accounted for.
- Run API, database, frontend, accessibility, security, performance and regression tests.
- Run academic reviews by subject and grade; record reviewer, date and corrections.
- Compare coverage manifest against the official source after every curriculum revision.
- Release in controlled subject batches; keep incomplete subjects visibly marked.
- Keep rollback/version history and do not overwrite older curriculum editions.

**Exit gate:** Every subject in the approved inventory is either fully published with evidence or explicitly identified as blocked with a reason. The overall platform is not called complete while any required subject remains blocked.

## Delivery batches

1. **Batch A:** Phase 0 inventory and coverage dashboard; validate the current curriculum data model and explorer.
2. **Batch B:** Complete source ingestion and lesson packages for one compulsory subject in Grade 11, end-to-end, as a quality pilot.
3. **Batch C:** Grade 11 remaining compulsory subjects, one subject at a time.
4. **Batch D:** Grade 12 compulsory subjects, one subject at a time.
5. **Batch E:** Elective subjects across streams and programme groups.
6. **Batch F:** Technical/vocational curricula and additional official programme-specific content.
7. **Batch G:** AI tutor, question banks, mock exams and progress refinements across the full published catalogue.

A batch is accepted only after its source manifest, lesson coverage, reviewer sign-off, UI flow and tests are complete. Do not use the pilot as a substitute for full national curriculum coverage.

## Current known status

- Verified-only curriculum browsing API and student curriculum explorer have been added on the development branch.
- Source-register records for Social Studies 2082, Computer Science (Grades 11–12) listed by CDC in 2083, and several CDC index/catalogue locations are **identified/unverified**, not complete lessons. The Computer Science listing is a new discovery; its direct document, status as compulsory/elective, and full subject coverage still require verification.
- The complete official Grade 11–12 source set has not yet been ingested and teacher-reviewed.
- This plan is a delivery contract; it does not assert that any not-yet-reviewed lesson already exists.
