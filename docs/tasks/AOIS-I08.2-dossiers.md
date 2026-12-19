# AOIS-I08.2 · Offline university and researcher dossiers

## Assignment

Phase B. Owner assigned after accepting I08.1 at `29862343d37eec44743a03223a4016bdeb740b53`. PR #17 merged at base `a56b9d5141a94bb2f5c739fe854c4a9b6de6c761`. One Codex implementer on `aois-i08-2-dossiers` in Hooman-Aghalou/academic-opportunity-intelligence-system. One integrated PR to main. Stop for independent review of the exact revision and owner acceptance before merge.

F33 and the directory portion of F53. Add [dossier projection and navigation](../runbooks/research-records.md#open-a-university-or-researcher-dossier) from a validated private I03 graph. Keep same-name people separate, stable finding IDs, dated roles, explicit contacts and unknowns. Preserve aois-panel/1, aois-portfolio/1 and the single authored skill. No joining case notes, evidence engine, provider access, searches, real profiles, installation or scheduling.

## Worker return

- See the PR for exact head and diff. Added the dossier operation, browser views, CSV scopes, package resources, instructions and synthetic checks. Storage unchanged. Roll back by opening older portfolio formats with the previous panel. Keep accepted graphs and private exports separately.
- Run `python3 -B -m unittest discover -s tests` with an isolated home. Require all tests to pass including malformed graphs and projections, unchanged IDs, path restrictions, no private metadata and extracted-package parity.
- Run `node tests/readiness_browser.cjs` with existing Playwright and Chrome, an isolated home and a private temporary location outside Git. Require keyboard navigation, same-name separation, offline HTML and JSON, revision checks, safe CSV, responsive widths at 1280, 375 and 320 pixels, no page errors or external requests. The first Chrome run rejected a temporary location containing a Git marker. A rerun outside that location passed with the guard unchanged.
- Local synthetic checks only. The revision covers the projection. It cannot certify the source or detect rollback. Physical phones, other clients, installed activation, live evidence and cloud recovery remain untested.

## Review and disposition

| Revision | Reviewer role | Severity and reproduction | Disposition and fix | Retest evidence |
| --- | --- | --- | --- | --- |
| PR head | Independent reviewer | Pending | Pending | Pending |

Manager recommendation, owner decision, merge, cleanup and client synchronization pending. I08.3 requires separate authorization.
