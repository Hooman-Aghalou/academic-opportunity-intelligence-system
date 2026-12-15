# AOIS-I01 capability matrix · blank template

Copy privately. Expand every row for each operation. Keep unknown fields explicit. Never commit a filled matrix. Dates use UTC. Revision means the exact workflow Git commit, not a floating branch.

| Surface | Operation | State | UTC | Observer | Client / version | Revision | Safe evidence | Limitation | Next action |
|---|---|---|---|---|---|---|---|---|---|
| local-a | repository | not-tested | — | — | unknown | unknown | — | Unobserved | Run doctor on A |
| local-b | repository | not-tested | — | — | unknown | unknown | — | Unobserved | Run doctor on B |
| chatgpt-work-web | repository | not-tested | — | — | unknown | unknown | — | Unobserved | Open pinned files in Work |
| dot-cloud | repository | not-tested | — | — | unknown | unknown | — | Unobserved | Verify cloud access in Dot |

Use passed for witnessed success, failed for an incorrect result, blocked for an inaccessible prerequisite, not-tested for unobserved work and not-applicable only when the operation does not apply. An observed row needs a date, observer, method and evidence. Record a concrete next step for any unresolved check.

Include repository, runtime, file discovery, instruction activation, skill activation, manual procedure loading, configuration, local save and restore, browser and panel, search and fetch, Drive root access, save, reload, resume, restore, computers-off operation, provider credentials and allowances, and schedule visibility separately. The [runbook](../docs/runbooks/tool-readiness.md) describes the checks. The CLI produces the full private matrix automatically.
