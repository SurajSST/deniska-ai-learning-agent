# CDC curriculum library — verified Biology curriculum increment

## Navigation model

The public Learning Hub links to `website/curriculum.html`. The page supports Grade 11/12 and Biology, Physics, Chemistry, Nepali and English. Biology now displays the official CDC 2076 curriculum's unit sequence and paraphrased study outline. The other subjects remain catalogue entry points until their exact source editions and contents are verified.

## Official Biology source verification

Primary source: [CDC Secondary Education Curriculum 2076 — Biology, Grades 11 and 12 (PDF)](https://moecdc.gov.np/storage/gallery/1672125632.pdf)

Official catalogue record: [CDC Library — Biology: Grades 11 and 12](https://lib.moecdc.gov.np/catalog/opac_css/index.php?id=12079&lvl=notice_display)

The official document identifies:
- Subject codes Bio.201 (Grade 11) and Bio.202 (Grade 12)
- 5 credit hours
- 160 working hours
- 32 hours for the practical course
- Grade-wise scope and sequence for Botany and Zoology

The structured JSON follows the CDC scope-and-sequence unit titles and hour allocations for both grades. Each grade contains five Botany units and five Zoology units. The unit-hour allocations total 128 theoretical/content hours per grade; the 32-hour practical course is separately represented. The page labels these as **curriculum units**, not as a verified commercial textbook table of contents.

The dataset is an original, paraphrased study guide. It is not a verbatim reproduction of the CDC publication. Its source URL, catalogue record, verification date, and verification scope are embedded in `website/data/biology-curriculum-2076.json`. The official CDC PDF remains authoritative for exact wording and future revisions.

## Remaining source work

1. Verify the exact current textbook edition and table of contents for each non-Biology grade/subject combination before showing textbook chapter names.
2. Check whether the curriculum year/edition selected by the school matches the student's actual textbook.
3. Keep any future learning content linked to source/version metadata and the reviewed backend ingestion workflow.
4. Have a Biology teacher review the paraphrased topic/outcome summaries before treating them as classroom-approved teaching material.

## Important implementation boundary

The Biology curriculum unit outline is source-checked against the official 2076 CDC curriculum. This does **not** mean the separate textbook chapter order, textbook page numbers, later revisions, or teacher approval have been verified. The curriculum library is not yet a complete textbook-content repository.
