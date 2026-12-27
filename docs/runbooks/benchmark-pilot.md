# I09.3 · Bounded university pilot

Use the [benchmark design](benchmark.md#freeze-the-comparison) and reviewed [readiness preflight](benchmark-readiness.md). The manager keeps exact owner authorization, scope, profile input if authorized, allowed source routes, as-of date, client, model, tools and the hidden reference in the private control record. Freeze the shared brief and interruption point before the runs. Give A the shared brief and ordinary tools, B the same plus pinned written guidance, and C the matching guidance, resources and installed engine. Keep workspaces, conversations, checkpoints and earlier outputs separate. Record actual client and capability differences. If the matching installed capability is unavailable, record C as untested.

## Run and preserve

- Stop each arm at 40 requests, 30 pages, 2 retries and 1,800 total elapsed seconds. The limit for metered requests or paid actions is zero, including operations that consume a free metered allowance. Count each attempted individual query or page inspection as one request, including failures and retries. A page inspection counts as one page as well. Count the individual operations inside a batch. For example, two queries and three page inspections in one tool call count as five requests and three pages. Keep retries inside the request, page and time ceilings. Charge whole elapsed seconds rounded up, including setup through the final stop and any interruption or handoff. Check the remaining allowance for the full operation before each action, including implicit tool fan-out. Stop if the tool cannot bound its usage.
- Keep a private ledger of attempts, source authority, time, coverage and unresolved work. At the interruption, record the private work queue and pagination cursors, accumulated evidence, run/scope and revision, counters and remaining allowance. Seal and hash the checkpoint with the controller before resuming. In a fresh conversation, verify that the exact checkpoint loads and that findings, pending work and remaining budget survive. Preserve both originals. Record failed or unavailable recovery with the specific gap rather than repeating discovery from scratch and claiming recovery.
- Preserve partial outputs privately at stop. Keep the structured JSON, self-contained HTML and CSV with source passages or references, dates, distinct people and cycles, unresolved units and missing pages. Where an arm cannot produce a view, record that gap. Keep researcher discovery separate from vacancy discovery and distinguish current evidence from history and uncertain leads. Phrase unresolved gaps in a completed procedure as “procedure completed; source coverage remains incomplete.”
- Give a separate reviewer anonymous copies of the original evidence with the private reference and keep the arm mapping with the controller. Check budgets and zero metering against the actual action ledger. Verify identity, current versus historical evidence, unsupported claims, incomplete scope and checkpoint restoration. Retain the exact source coverage and reviewer dispositions privately. Reserve comparative conclusions and change decisions for I09.4.

## Audit declared usage and coverage offline

The controller prepares a small JSON summary for each arm from its records. Use a fresh owner-controlled directory outside Git and plugin installations. On POSIX use mode `0700` for directories and `0600` for files. On Windows check the filesystem ACL. Use these exact fields:

| Field | Values |
| --- | --- |
| `schema_version` | Integer `1`. |
| `arm` | `A`, `B` or `C`. |
| `status` | `completed` when the declared procedure reached its planned stop, `partial` when work remains at a budget or capability stop, or `untested` when the assigned arm did not run. |
| `requests`, `pages`, `retries`, `elapsed_seconds`, `metered_or_paid_requests` | Actual nonnegative integers. Page inspections, retries and metered or paid requests are each included in total requests. Record non-request paid actions in the private ledger as violations. |
| `coverage` | Object with exactly `map`, `people`, `history`, `opportunities`, `recovery` and `profile`. Each is `covered` for a criterion supported within the frozen scope, `missing` for an attempted or unfinished criterion with a gap, or `untested` for a criterion never exercised. A covered criterion describes the bounded work and its evidence. |

An untested arm has all counters zero and every criterion untested. Retain any setup failure separately. For recovery mark `covered` only after a fresh conversation successfully restores the checked checkpoint. For profile mark `covered` only when the agreed profile behavior is actually exercised with approved inputs. Keep the private scope and assessment rationale with the records.

The optional interrupted-state summary uses this same format, with `status` set to `partial` and recovery still missing or untested. Record the SHA-256 of those exact bytes in the controller record at the interruption. The audit verifies the pinned summary and checks that final usage has not decreased. Each increase in page inspections, retries or metered or paid requests must fit within the increase in requests. Verify the separate private resume evidence to substantiate actual recovery.

```sh
python3 -B benchmark/pilot.py "$ARM_A" "$ARM_B" "$ARM_C" \
  --checkpoint "$CHECKPOINT_A" "$PIN_A" --output "$NEW_PRIVATE_REPORT"
```

Supply one summary per arm in any order and repeat `--checkpoint` for additional exercised arms. The report contains fixed arm codes, counters, coverage labels, checkpoint checks and any cap violations. The `unequal-checkpoint-request-counts` warning means supplied checkpoints stopped after different numbers of requests. Qualify any recovery comparison accordingly. The warning leaves the exit code unchanged. It prints the same JSON with or without the optional write-once file. Exit `0` indicates valid declarations within declared limits, including partial and untested arms. Exit `2` retains a valid report with a declared ceiling violation. Exit `1` rejects malformed or inconsistent input or an output path that cannot be used. The output excludes source evidence, names, private paths and profile data. Keep inputs and reports private. Separately review what may be shared. This check compares declared counters and checkpoint bytes. The controller and reviewer verify actual usage, cost, recovery, evidence and comparability.

## I09.4 offline performance review

The manager compares the preserved I09.3 declarations privately. Check each final summary against the accepted originals and the action ledger. Use the same private storage rules and original checkpoint pins as above. Omit a checkpoint argument if that interruption record is unavailable. Keep the report and terminal output private.

```sh
python3 -B benchmark/pilot.py "$ARM_A" "$ARM_B" "$ARM_C" --performance \
  --checkpoint "$CHECKPOINT_A" "$PIN_A" --checkpoint "$CHECKPOINT_B" "$PIN_B" \
  --checkpoint "$CHECKPOINT_C" "$PIN_C" --output "$NEW_PRIVATE_COMPARISON"
```

The `aois-pilot-performance/1` report retains all audit fields and exit codes. Read `B-A` for written guidance relative to unaided work and `C-B` for the installed engine relative to guidance. Each `usage_delta` subtracts the earlier arm's declared total from the later arm's for the same counter. Positive means more used. For example, 25 versus 30 page inspections gives −5 pages. Pages and retries are already inside requests. Metered or paid requests count operations, not dollars. Reconcile elapsed seconds, actual usage and any non-request charges separately. Flag every cap breach even when both arms exceeded a ceiling by the same amount.

A pair involving an untested arm has null deltas. Keep partial work visible. A shorter partial run can reflect a premature stop. Compare the six coverage labels side by side and record each gained, lost, missing or untested criterion with its evidence and stop reason. None provides a recall denominator. Check `checkpoint_requests` and pairwise parity. Missing or unequal stops prevent a matched recovery comparison. Equal request counts alone establish neither equivalent work nor successful restoration.

**Decision for this evidence level.** Retain the current method. F73 incremental benefit remains undetermined from declarations. The six labels and counters cannot establish a winner or complete coverage. Keep the following review decisions with the private report, including differences in model, client, installed capability, source access, prior exposure and reviewer independence. Record which gaps actually occurred and which remain unknown. Reserve any procedure changes for separate review.

| Area | Retain or revise | Evidence required at a separately authorized retest |
| --- | --- | --- |
| Coverage | Retain independent people and opportunity passes. Require an explicit gap ledger before interpreting yield. | Map every in-scope unit to a disposition. Keep failed pages, unfinished pagination, sparse people, historical cycles and unresolved routes in scope. Report successful inspections separately from accounted branches. Exercise profile behavior only with agreed inputs. |
| Interruption | Retain pinned checkpoints. Standardize the stop and fresh-session handoff before comparing recovery. | All three arms stop at the frozen request count. A fresh session restores the same evidence, queue, cursors and remaining budget with no loss or repeat charge. Reconcile the hashes and ledger. |
| Evidence quality | Defer optimization until a separate reviewer scores anonymous originals against an independent, dated key frozen before the runs. | Report verified people and opportunities against eligible totals by current, historical and uncertain strata, exclusive yield by source, identity, citation and unsupported-claim errors, reviewer time and actual cost. Keep empty denominators unavailable. Resolve false merges, wrong identities, false openings, evidence loss, budget breaches, secret exposure and unauthorized actions before release. |
| Country and language | Require a reviewed country source plan and local terminology before extending scope. | Record authority, access, pagination and original-language checks per required source and language. Test local aliases and translated terms against fresh held-out references across different layouts and languages in I17 and I18. Keep blocked branches visible. |

Use equivalent isolated arms, rotated order and equal ceilings for any future comparison. Weigh independently verified gains against time, errors and cost. Preserve all original evidence and keep synthetic rehearsal scores separate. This offline review authorizes no rerun or production change.
