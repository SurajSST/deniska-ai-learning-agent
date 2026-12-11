# CDC source acquisition log — Grade 11–12

Updated: 2026-11-21

This log records official catalogue evidence separately from actual PDF acquisition. A catalogue entry is not considered an ingested or verified curriculum.

## Confirmed catalogue records

| Subject | CDC E-Library resource ID | Official discovery source | Current state |
|---|---:|---|---|
| Environmental Science, Grades 11–12, 2082 | 11296 | [CDC E-Library 2082 collection](https://lib.moecdc.gov.np/elibrary/pages/search.php?access=&archive=&display=list&foredit=&k=&modal=&noreload=true&offset=0&order_by=field8&per_page=240&recentdaylimit=&restypes=&search=%21collection18397&sort=DESC) | Catalogue record confirmed; PDF bytes and page count not yet acquired |
| Social Studies, Grades 11–12, 2082 | 11319 | [CDC E-Library 2082 collection](https://lib.moecdc.gov.np/elibrary/pages/search.php?access=&archive=&display=list&foredit=&k=&modal=&noreload=true&offset=0&order_by=field8&per_page=240&recentdaylimit=&restypes=&search=%21collection18397&sort=DESC) | Catalogue record confirmed; PDF bytes and page count not yet acquired |
| Computer Science, Grades 11–12, listed 18 Sawan 2083 | Not located | [CDC curriculum index, page 2](https://moecdc.gov.np/category/course--g-/?page=2) | CDC listing confirmed; direct document and E-Library record remain unverified |

## Official CDC landing pages

- [Environmental Science 2082, Grades 11–12](https://moecdc.gov.np/content/487/syllabus-2082--environmental-science-class--11th--/)
- [Social Studies 2082, Grades 11–12 — CDC curriculum index page 2](https://moecdc.gov.np/category/course--g-/?page=2)
- [Computer Science, Grades 11–12 — CDC curriculum index page 2](https://moecdc.gov.np/category/course--g-/?page=2)

## Latest official index verification\n\n- CDC index page 2 lists Computer Science Grades 11 and 12 (published 18 Sawan 2083) and Social Studies Curriculum 2082 Grades 11–12 (published 6 Sawan 2083). This confirms official listing dates, not PDF acquisition or the effective academic year.\n- The E-Library 2082 collection lists Environmental Science resource 11296 and Social Studies resource 11319 as PDF documents.\n\n## Acquisition blockers and controls

- The CDC E-Library search listing exposes the two resource IDs and identifies both as PDF documents, but the current automated browsing route did not expose a reliable direct file URL. Do not manufacture a download URL from a resource ID.
- The CDC Environmental Science landing page timed out during automated retrieval. Retry through an official browser/download path before extraction.
- Social Studies and Environmental Science remain `identified`, not `downloaded`, `reviewed`, or `published`.
- Do not use third-party mirrors as authoritative source files.
- Once an official PDF is obtained, record its exact HTTPS file URL, retrieval date, SHA-256, page count, language and any revision/effective-date note. Then run `scripts/extract_curriculum_pdf.py` and review page-addressable output.
- Scanned PDFs require OCR and human comparison against the original pages. Extraction alone never marks content verified.

## Next execution sequence

1. Obtain the official PDF bytes for resource 11296 and 11319 using CDC's own E-Library record.
2. Obtain the direct official Computer Science 11–12 document and verify requirement and effective year.
3. Extract page text and map subject → unit → topic → learning outcome → practical/project/assessment.
4. Have a subject reviewer compare every mapped outcome and page citation with the source.
5. Only then author lesson packages, worked examples, practice sets and answer keys. Keep unreviewed material out of student search.

## Additional official Computer Science evidence

- Located an official CDC-hosted historical PDF: [Secondary Education Curriculum 2076, Grade 11–12, Part 4](https://moecdc.gov.np/storage/gallery/1672125632.pdf).
- Its Computer Science section identifies Grades 11 and 12, subject codes Com. 231 and Com. 232, 5 credit hours and 160 working hours; it contains separate grade-wise learning outcomes and scope/sequence (PDF printed pages 182–194).
- This is a 2076 legacy curriculum, not proof that the separate Computer Science curriculum listed in 2083 is identical or currently effective. It is registered as a separate unverified source and must be reconciled with the newer CDC listing before student publication.
