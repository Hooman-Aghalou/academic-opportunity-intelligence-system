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
