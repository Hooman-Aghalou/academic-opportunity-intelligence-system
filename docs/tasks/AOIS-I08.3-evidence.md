# AOIS-I08.3 · Offline evidence and dates

## Assignment

Phase B, assigned after owner acceptance of offline I08.2 at `17e1d2d74775e8f89ae3a4b7d0d6c98b46683ffa`. PR #18 merged at base `b7ac64a4168b0f66325a38b5032810be9b0dd10a`. One Codex implementer on `aois-i08-3-evidence` in Hooman-Aghalou/academic-opportunity-intelligence-system. One PR to main. Stop for independent review of the pinned revision and owner acceptance.

F33 and portions of F25–F28, F34 and F53. Add [dated evidence](../runbooks/research-records.md#review-evidence-and-dates), call triage, provenance and mapped-unit coverage to the offline dossier. Preserve storage, legacy panel, portfolio and directory formats. No I08.4 views, provider access, real applicant data, installation, research, scheduling or spending.

## Worker return

- See PR for head and diff. Optional dossier --evidence, private JSON, offline HTML and browser CSV, manual skill and documentation. Roll back by returning to the previous panel and regenerating directory-only exports from verified originals.
- Run `python3 -B -m unittest discover -s tests` with an isolated home. Require passing synthetic graph, privacy, assessment, malformed input, path, legacy and extracted-package checks.
- Run `node tests/readiness_browser.cjs` with existing Playwright and Chrome, isolated home and temporary files outside Git. Require local JSON and HTML, keyboard navigation, safe CSV and links, coverage, tamper rejection, responsive widths 1280, 375 and 320, no external requests or script errors.
- Initial synthetic example moved retrieval after a linked verification. I03 rejected the inconsistent dates. Corrected the fixture and reran the checks. Local synthetic evidence only. No live currency, complete map, physical phone, other client, installation or cloud recovery verified.

## Review and disposition

| Revision | Reviewer role | Severity and reproduction | Disposition and fix | Retest evidence |
| --- | --- | --- | --- | --- |
| `b2abebd0f4c6f8452bc494c01cd6f8a10bb93235` | Independent reviewer | Medium. A malformed percent escape in a host or trailing U+FEFF in a path could qualify a call in Python and prevent Chrome from loading the dossier | Withhold unsupported links in the projection. Validate the same restricted URL format on both surfaces. I03 unchanged | Python and Chrome checks cover both URL fields, withheld links, recomputed revisions and multilingual paths. Independent retest pending |
| `b2abebd0f4c6f8452bc494c01cd6f8a10bb93235` | Independent reviewer | Low. Reordering two opportunities and recomputing the digest passed Python but failed Chrome | Validate assessments by ASCII finding ID on both surfaces | Python and Chrome regression with reversed opportunities. Independent retest pending |

Manager recommendation, owner disposition, merge, local verification, cleanup and client synchronization pending. I08.4 requires separate assignment.
