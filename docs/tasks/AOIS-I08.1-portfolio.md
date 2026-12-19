# AOIS-I08.1 · Offline university portfolio

## Assignment

Phase B, owner assigned after I11.6 PR #16. One dedicated Codex implementer on `aois-i08-1-portfolio` in Hooman-Aghalou/academic-opportunity-intelligence-system, base `65be10be8acbc16cf22e17aee94559683991cc3d`. One integrated PR to main. Stop for independent review and owner acceptance before merge.

F59 and F72 cover [private case snapshots](../runbooks/cases.md), empty and fictional modes, responsive navigation, summary, filtering, sorting, pending work, revisions, stale assessments and safe filtered CSV. Preserve aois-panel/1 and the single packaged skill. No dossier, evidence or provider health expansion, installation, real applicant data, live work or monitoring.

## Worker return

- The PR records the exact head and diff. Added case portfolio and aois-portfolio/1 validation, updated panel, operating guides, skill and synthetic tests. No stored case changes. Roll back by reopening the prior viewer with legacy exports. Retain private outputs separately.
- Run `python3 -B -m unittest discover -s tests` with a temporary home. Require all tests including packaged parity, private paths, stale flags, invalid shapes, same-name cases and embedding checks to pass.
- In offline local Chrome, exercise the empty panel, sample, long multilingual labels, duplicate names with distinct IDs, filters, switching, sample exit and close. Check focus and overflow at 1280, 375 and 320 pixels. Require no page errors or external requests. Local Chrome 159 passed these synthetic checks over a temporary debugging pipe. The optional `node tests/readiness_browser.cjs` regression script needs existing Playwright and Chrome and was not run here.
- An initial restricted Chrome launch failed and one suite run was interrupted. Isolated reruns passed. No installed client, physical phone, second computer, cloud or live integration tested. HTML, CSV and JSON remain sensitive, static and unauthenticated.

## Review and disposition

| Revision | Reviewer role | Severity and reproduction | Disposition and fix | Retest evidence |
| --- | --- | --- | --- | --- |
| `cd355545a1dd23239913b61b7595c76fc5bd7b9d` | Independent reviewer | Low · Python accepted a U+FEFF-only name but browser import rejected it | Aligned both viewer formats with Python whitespace semantics | Added U+FEFF, U+0085 and U+001C–U+001F checks for both formats. Independent retest pending |

Manager recommendation, owner disposition, accepted revision, merge, cleanup and client synchronization pending. I08.2 needs separate assignment.
