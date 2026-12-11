# Curriculum Intelligence Engine

## Non-negotiable learning boundary

For a learner who chooses a school or entrance-exam goal, every assigned learning objective, lesson, practice question, revision task and progress milestone must map to the learner's selected official curriculum or official target-exam syllabus. A supporting source may explain a difficult word or concept in a clearer way, but it must not silently add unrelated learning objectives or redirect the learner outside the selected syllabus.

The product must distinguish:
- **Curriculum content:** the official source and its exact version, class, subject, unit, topic, subtopic and learning outcome.
- **Explanatory support:** a reviewed dictionary, reference book, diagram, video or open educational resource used only to clarify a mapped curriculum concept.
- **Generated practice:** AI-created questions and examples, clearly labelled as generated and mapped to a verified topic; never presented as official questions.
- **Unverified content:** material not yet checked against the authoritative source. It cannot be used to claim complete syllabus coverage.

## Authority and source hierarchy

1. Nepal Curriculum Development Centre (CDC) publications and official notices for Grade 11–12 school curricula.
2. Medical Education Commission (MEC) publications for MECEE-BL/MBBS entrance syllabus, notices, dates and official exam information.
3. Official NEB publications and notices where relevant to assessment and examination arrangements.
4. Approved textbooks and teacher-reviewed references as explanatory material.
5. Other reputable open educational resources only after subject-expert review and explicit mapping to a curriculum concept.

The Grade 11–12 school curriculum and a target entrance-exam syllabus are separate, versioned tracks. For example, an MBBS goal must map to the current MEC undergraduate entrance syllabus as well as any NEB subjects the learner is studying. Never assume that a Grade 11–12 chapter list is identical to the MEC entrance syllabus.

## Complete coverage model

Do not hardcode a short list of five Science subjects and call it the complete Grade 11–12 catalogue. Build the catalogue from official CDC source documents and record compulsory/elective status, subject code, grade, stream/track, language/version, effective academic year and source revision.

Each course should be represented as a versioned hierarchy:
- Curriculum / examination framework
- Grade or examination level
- Stream / programme
- Subject and subject code
- Unit / section
- Chapter
- Topic
- Subtopic / concept
- Vocabulary term and definition
- Learning outcome / competency
- Prerequisite concepts
- Worked example / diagram / practical where applicable
- Assessment objective and question mapping

Each node stores its source document, issuer, version/date, page or section, source URL, checksum, ingestion date, reviewer, verification status and supersession relationship. Retain older versions so historical student records are not silently remapped when a syllabus changes.

## Word-level and concept-level help

A learner can ask about any word, phrase, formula symbol, diagram label or sentence within a mapped topic. The tutor should:
1. Identify the selected course/topic and the exact term or passage.
2. Give a plain-language definition, Nepali/English equivalent where useful, pronunciation or symbol meaning where applicable.
3. Explain the concept in more than one way (simple explanation, analogy, worked example, diagram/steps).
4. Identify prerequisite concepts and diagnose which one is causing difficulty.
5. Retrieve supporting explanations from the approved source library and cite the source/page.
6. Give a short understanding check and a next step within the same mapped topic.
7. If the learner's context is unclear, ask which subject/chapter they mean rather than guessing.

External explanatory material is allowed only as scaffolding for the mapped curriculum concept. Show source labels and do not present an outside source as an official CDC/NEB/MEC statement.

## Ingestion and completeness assurance

- Discover all relevant official CDC Grade 11–12 documents, including compulsory subjects, Science, Management, Humanities, Education, Law, vocational/technical and all electives actually listed by CDC.
- Capture the official subject catalogue and curriculum documents before populating the app's final catalogue.
- Parse born-digital PDF/HTML; use OCR for scanned documents and flag low-confidence text.
- Preserve tables, equations, diagrams, page boundaries and Nepali Unicode.
- Deduplicate by document checksum and version metadata.
- Run schema, hierarchy, duplicate, broken-reference and source-page checks.
- Compare every official subject and every topic against the ingested hierarchy using a coverage matrix.
- Require subject-teacher review for low-confidence OCR, equations, learning outcomes and high-stakes entrance mapping.
- Publish a curriculum version only after required sections are accounted for and reviewed. Display coverage percentages and missing/under-review sections honestly.

## Retrieval and answer quality

Use hybrid retrieval: exact phrase/term lookup, keyword search and semantic retrieval, filtered by grade, subject, curriculum version and topic. Prefer the exact official passage for curriculum claims; retrieve reviewed explanatory sources for alternate explanations. Answers should carry citations to document, page/section, issuer, version and verification status.

If no verified source is found, say so, request the chapter/page or offer a general explanation explicitly marked as not yet syllabus-verified. Never fabricate chapter names, page numbers, weightage or official outcomes.

## Initial official source register

- CDC Grade 11–12 compulsory curriculum (updated publication dated 5 Bhadra 2082): https://moecdc.gov.np/content/160/secondary-education-curriculum--2077-grade-11-12-part/
- CDC Mathematics and Science Division mandate (curriculum, textbooks and reference materials across Grades 1–12): https://www.moecdc.gov.np/pages/19/
- MEC Bachelor Level Common Entrance Examination syllabus, revised 2026 (published 29 April 2026): https://mec.gov.np/en/detail/syllabus-for-bachelor-level-common-entrance-examination-2020-revised-2026
- MEC syllabus catalogue: https://mec.gov.np/en/category/syllabus

This register is a starting point, not proof that all Grade 11–12 subjects or all MECEE-BL content have already been ingested.

## Implemented ingestion, review and retrieval foundation

The backend now includes versioned source records, source-linked hierarchy nodes, page-addressable passages, curated vocabulary terms and an audited table-of-contents coverage manifest. Admin-only endpoints support:
- Syncing the official source discovery register into the database without overwriting reviewed records.
- Importing extracted page passages and vocabulary entries. Imports are always marked unreviewed.
- Registering expected document sections and verifying the table-of-contents manifest.
- Reviewing individual hierarchy nodes, passages and vocabulary entries.
- Requesting source publication; publication is blocked unless the required section manifest, hierarchy node types, page citations and review states are complete.

Student curriculum search requires an authenticated student session and returns only passages/terms whose source version, mapped node (when present), passage and vocabulary record are verified. Results include issuer, source title, version, URL, page range and section. Natural-language questions are tokenized for exact glossary lookup; passage lookup remains a simple lexical match, not semantic/vector search. No result means the backend cannot yet verify the term.

Key endpoints:
- GET /api/v1/curriculum/search?query=... — authenticated, verified-only lookup.
- GET /api/v1/admin/curriculum/sources — admin source inventory.
- POST /api/v1/admin/curriculum/sources/sync — idempotent source registration.
- POST /api/v1/admin/curriculum/passages and /terms — unreviewed imports.
- POST /api/v1/admin/curriculum/coverage-sections — add an expected table-of-contents section.
- POST /api/v1/admin/curriculum/{nodes|passages|terms}/{id}/verify — reviewer confirmation.
- POST /api/v1/admin/curriculum/sources/publish — fail-closed publication gate.

These endpoints create the workflow foundation; they do not mean any official CDC/MEC document has already been downloaded, parsed or reviewed. PDF download/OCR, automatic table-of-contents extraction, bulk import UI, and teacher subject-expert review are still pending. The current lexical search does not yet provide semantic search, vector embeddings, or automatic bilingual translation.
### PDF extraction
An admin-only PDF upload endpoint now extracts born-digital text page by page (20 MB / 1,000 page limits), chunks long pages, hashes the source document and creates unreviewed page-cited passages. The original PDF bytes are not retained by this endpoint. Pages without extractable text create persistent OCR-required issues; the source cannot be published until OCR text for each affected page is imported, reviewed and the issue is resolved. A different PDF cannot overwrite an existing source version, and published source versions are immutable.

- POST /api/v1/admin/curriculum/sources/{source_id}/pdf — protected PDF extraction.
- POST /api/v1/admin/curriculum/issues/{issue_id}/resolve — resolve an OCR gap only after a verified passage exists for that page.

Automated OCR is not yet integrated. The workflow deliberately exposes scanned-page gaps rather than pretending OCR was successful.
## Expanded CDC discovery findings (20 November 2026)

The official CDC general-education curriculum category has paginated records across pages 1–9. The current register now includes all nine index pages as discovery-only records, not as a complete subject list. Specific Grade 11–12 items identified in those listings include Computer Science (2083), Social Studies (2082), Environmental Science (2082), Mathematics (2078), languages, Political Science, horticulture and arts/design subjects. Individual documents must still be opened, version-checked, downloaded and reviewed before their content is treated as verified.

Direct official curriculum pages identified in this research:
- Environmental Science, Grades 11–12, Curriculum 2082: https://moecdc.gov.np/content/487/syllabus-2082--environmental-science-class--11th--/
- Mathematics, Grades 11–12, Curriculum 2078: https://moecdc.gov.np/content/178/secondary-education-course--204-class-11-12-mathematics/
- CDC general-education curriculum catalogue, page 1 (pagination links to further pages): https://moecdc.gov.np/category/course--g-/?page=1
- CDC Grade 11–12 elective curriculum Part 2: https://moecdc.gov.np/content/159/secondary-education-curriculum-2076-grade-11-12-part-2/
- CDC Grade 11–12 elective curriculum Part 3: https://moecdc.gov.np/content/158/secondary-education-curriculum-2076-grade-11-12-part-3/
- CDC Grade 11–12 elective curriculum Part 4: https://moecdc.gov.np/content/157/secondary-education-curriculum-2076-grade-11-12-part-4/
- CDC Grade 11–12 elective curriculum Part 5: https://moecdc.gov.np/content/156/secondary-education-curriculum--2076-grade-11-12-part/
- CDC Grade 11–12 elective curriculum Part 6: https://moecdc.gov.np/content/155/secondary-education-curriculum-2076-grade-11-12-part-6/

Discovery of a catalogue entry is not the same as confirmation that it is current, compulsory, offered by a particular stream, or fully ingested. The official curriculum document and its revision/effective date remain the source of truth.