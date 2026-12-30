# I17 · Audit a frozen Pilot A

The controller runs this offline from the approved checkout. It never supplies targets to discovery. The [packaged I16 rehearsal](../../tests/test_pilot_a.py) uses two isolated fictional workspaces and the same public Python interface. Run it with `python3 -B -m unittest discover -s tests -p test_pilot_a.py`. The rehearsal tests scoring and inventory retention. Its action times and reference are fictional.

## Prepare privately

1. Obtain separate authority for the private case, evidence and any retrieval. Check the [readiness preflight](benchmark-readiness.md) and [retest decisions](benchmark-pilot.md#i094-offline-performance-review). Declare the institution, scope, snapshot, country pack, local terms, aliases, languages, source families, time window, allowed tools and ceilings. Keep the approved brief, release, resource hashes, writer receipt and consent outside Git. For unavailable input record the gap. This command can use an existing investigation with unfinished branches.
2. For a future timed run follow the [prospective checkpoints](#i172-offline-discovery-and-review) from before all custody work through final reporting. Before discovery, have a separate custodian date and seal a fresh independent reference. Preserve its exact byte SHA-256 separately. Keep the citations, expected IDs, names and denominators outside discovery, planning, ranking and packages. If discovery already began without a sealed key, use null for the reference pin and omit scoring. Never backdate a key.
3. Run [I16](investigation.md) to its final export, freezing even partial evidence. Preserve the interrupted revision and verify the queue, cursors, evidence and budget after recovery. Keep the approved bundle hash, final checkpoint hash and exact report.json byte hash with the controller. Check the original workspace, source SHA and asset inventory against the authorized release. The scorer replays pinned files, including all six stages and views, without reading profile storage or switching writers.
4. Freeze the same evidence in a separate workspace with a synthetic profile and a genuinely different field. Use the same version, university, date, boundary, scope, page budget and source ledger. Keep stable graph IDs except for institution and run. Rebuild all review pins and derive a fresh plan from the alternate scope. Use disjoint original seed terms, a distinct profile ID and revision. Preserve weak, uncertain, sparse, same-name and no-vacancy people. Compare the entire graph and the mapping, researcher and opportunity decisions before any fit assessment. This controlled replay checks retention on supplied inputs. It cannot measure people missed by both runs.
5. Freeze both outputs before opening the reference. Have a separate reviewer reconcile anonymous originals against the sealed key, reading citations and checking affiliations, merges, issuer authority, dates, support, deadlines and unsafe actions. Retain private timing, dispositions, exclusions, errors and unresolved work. Review disputed aliases manually. The controller checks hashes, chronology and evidence links. Independence, completeness of declared usage and semantic correctness require human verification.

## Private files

Use absolute paths under owner-only directories outside Git and installations, mode 0700 directories and 0600 regular files on POSIX. Retain every SHA-256 independently. Use UTC timestamps such as `2026-02-04T10:00:00Z`. The [synthetic test](../../tests/test_pilot_a.py) constructs every JSON shape.

- For each case use `schema=aois-pilot-case/1`, `kind=private` or `synthetic`, `bundle` and `report` paths, `input_sha256`, `report_sha256`, `checkpoint_sha256`, `reference_sha256` and `frozen_at`. Record `discovery_started_at` on both cases. Seal the key strictly before the first discovery and start review strictly after the later freeze. An unknown start leaves chronology pending. Keep report.json in its original investigation folder. Use the same reference commitment for both descriptors. Pin the exact descriptor bytes separately.
- For usage use `schema=aois-actions-a/1`, `input_sha256`, `started_at`, `stopped_at` and ordered `actions`. Each action has unique `id`, `type` (query, page or local), `source` (ledger instance ID for pages), `language`, `outcome` (ok, failed, blocked or empty), `retry_of` (earlier unsuccessful ID or null), boolean `metered`, integer `spend_usd_micros` and whole `seconds`. Count individual requests inside batches including failures. Local work counts only toward actions and time. Use null retry links on local actions. Record serial elapsed time including stops. Match page totals per instance, language and outcome. Inspected and partial pages use ok. Preserve extra attempts for reconciliation. Stop before exceeding the smaller of authorized limits and 40 requests, 30 pages, 2 retries, 1,800 seconds, zero metering and $0. Record any breach. Retain actual host and provider receipts separately. Omit unknown measurements.
- In usage include `"provenance":{"prior_results":0,"prior_observations":0}` when all evidence is from this run. For a replay, enter the exact counts of previously frozen leading I07 results in batch order and leading I06 observations in ledger order. Preserve the prior snapshot separately. The rest are in-run. Omit provenance when attribution is uncertain. Archived evidence or unknown timing leaves fresh discovery unverified. Missing provenance leaves the observed lower bounds unknown and the declared ledger subject to caps.
- Keep declared usage and corroborated minima side by side. I07 counts each submitted page attempt, including failures, and detects retries at the same task and cursor. I06 supplies page counts, failed requests and retries after failed visits on the same source, language, provider and filters. Check ceilings against the maximum per counter across overlapping logs. Reconcile unmatched work manually and include all distinct attempts in the action log. The maximum is a lower bound when logs diverge.
- For the key use `schema=aois-reference-a/1`, exact graph `institution` name, `country`, `scope`, `as_of`, `sealed_at`, `custodian`, `method` and `items`. Each item carries unique external `id`, `kind` (unit, person, history or opportunity), `stratum` (current, historical or uncertain), `language`, dated `citation` with locator, boolean `eligible` and `reason`. Count each distinct unit, identity, event and cycle once. Include local aliases, historical calls and difficult or inaccessible cases.
- For adjudication use `schema=aois-review-a/1`, `case_sha256` of the primary descriptor, `reference_sha256`, `reviewer`, booleans `independent` and `blinded`, `reviewed_at`, positive `review_seconds`, `matches` and `errors`. Map each matched reference ID to one unique `record`, linked `evidence` IDs, `verdict` (verified, disputed or rejected) and `reason`. Omit missing matches. Record all error categories from the test helper as arrays of private incident references. Only supply empty arrays for checks actually performed. Omit the review if incomplete.

## Reconcile a shared ledger offline

Keep the original commitments and files byte-for-byte. The default comparison requires the exact institution name. Country, scope and snapshot must match exactly, even without an adjudication.

If the sealed name includes a local acronym, supply `--brief "$BRIEF" "$BRIEF_PIN"` alongside the split below. Add `brief_sha256` to the split with the retained digest of the original brief, and pin the resulting split separately. Omit both the option and that field for ordinary exact matching. Verify the brief commitment independently against the original pre-discovery receipt. Its `institution`, `scope` and `as_of` must equal the frozen context, as must `country` if present. Its `commit` must equal the bundle source revision and integer `start` must equal the ledger start in UTC Unix seconds. Preserve all original metadata. The only suffix allowed is a single space followed by an exact uppercase ASCII acronym of at least two letters from the brief’s `aliases` list in parentheses. For example, `Example Institute (ZIV)` requires the entire graph name `Example Institute` and a list entry `ZIV`. Never infer initials or edit the key. Inspect `institution_resolution` and the pins in the private report.

By default, the usage start still bounds the seal. If custody and discovery shared one ledger, supply `--reconciliation "$SPLIT" "$SPLIT_PIN"` alongside the original usage and key pairs. Pin this separate private JSON file independently. The following fictional example assumes a custodian query and open, a discovery document spanning three slots, and a failed visit. Substitute the retained descriptor and usage hashes and exact action IDs. The [executable fixture](../../tests/test_pilot_a.py) runs the full CLI.

```json
{
  "schema": "aois-reconciliation-a/1",
  "case_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "usage_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "controller": "fictional-controller",
  "basis": "Ordered receipts, custody log and document page record",
  "custodian_actions": ["query", "open"],
  "observation_actions": [["doc", "doc", "doc"], ["failure"]],
  "planner_actions": []
}
```

- Verify the original usage pin against independent receipts before signing off on the split. Identify the nonempty, ordered initial sequence of custodian requests ending before sealing. Keep all other network operations in discovery. Retries stay within their phase. The split counts distinct action IDs across declared retries, repeated I07 tasks at the same cursor and first opens of I06 retry visits. Overlapping records for one retry count once. Local work can span both phases. Custodian request seconds must fit from ledger start to seal and discovery request seconds from the primary discovery start to stop. Require a recorded discovery start, explicit zero prior counts, a seal strictly before each recorded discovery, and the original full elapsed window. A controller declaration cannot independently establish timing or isolation. Preserve the attestation gap and any unavailable alternate, review or earlier evidence flags.
- In I06 ledger order, supply one list per observation. Match the precise source, language and outcome. Charge at least one slot for an attempted failure even with zero inspected pages. Repeat a successful ID consecutively within one observation only when receipts establish a single multi-page open. Record each separate request with its own ID. In I07 submission order, supply one distinct discovery page ID per result, including failures. Reuse an I06 ID only for the same attempt. An extra open, omitted slot, mismatched outcome or duplicate assignment rejects reconciliation. Keep unattempted or ambiguous observations on the original audit path.
- For a split, accept only attempted I06 states. Inspected and partial visits need positive pages and an ok action. Empty and blocked visits use their corresponding outcome. Failed and rate-limited visits use failed. Unavailable sources, policy or budget gaps, missing years, language gaps and retired sources stay on the original audit path. Preserve ledger order within each source, language, provider, filter and year combination and I07 order within each task, including retries. The last open of a visit must precede the next matching visit.
- Check every I06 observation and I07 result against the UTC discovery window. An overlapping attempt needs one date across both logs. The scorer advances through the serial network ledger, allowing waits until the next observation day. A dated action must start on its recorded day, and the final request must finish by the recorded stop. Keep aggregate local preparation in total elapsed accounting across phases.
- Compare `usage.declared.pages` (opens) with `usage.pages` (charged slots), `usage.requests` and `usage.reconciliation`. The latter records custody and discovery totals, planner overlap, additional slots and the original page discrepancies. Every phase counts toward ceilings, including failed requests, retries, cost and elapsed time. Keep subsequent offline review seconds separate. The sidecar pin appears with the original pins. Preserve stop conditions even if all evidence reconciles.

## Score and interpret

Supply each optional pair only when available. Run with just case and output to inspect a frozen original before revealing any answers.

```sh
python3 -B benchmark/pilot_a.py --case "$CASE" "$CASE_PIN" \
  --alternate "$ALT" "$ALT_PIN" --usage "$ACTIONS" "$ACTIONS_PIN" \
  --reference "$KEY" "$KEY_PIN" --review "$REVIEW" "$REVIEW_PIN" \
  --output "$FRESH_PRIVATE_JSON"
```

Exit 1 rejects invalid evidence or an unsafe destination. Exit 2 preserves a blocked result. Resolve every known false merge, wrong identity, false actionable call, citation error, unsupported claim, lost evidence, secret disclosure, unauthorized action, cost breach or changed inventory. Preserve originals. Exit 0 records a partial audit. Evidence may still be missing. A null denominator has unavailable recall. Extra discoveries need verification. A verified opportunity identity stays in `identities`. It earns recall only when the audited current, historical or uncertain state agrees with the dated reference. Every disagreement blocks the report and counts as a miss, including a closed call replacing a current one. Check downgrades separately from contradicted current calls.

Report verified versus eligible counts, misses and exclusions by kind and time, language gaps, blocked sources and cursors, branch and channel counts, identity reviews, measured effort, reviewer independence and spend. Keep observations and actual usage distinct from zero-cost offline replay. Pair private logs with the I16 report for pending routes, affiliations and passages. Say “procedure completed; source coverage remains incomplete.” Preserve only sanitized aggregates for owner review. A real case, independent assessment, a second layout and four-client recovery each need their own evidence. Pilot A cannot authorize release or an effectiveness claim.

## I17.1 offline follow-up

Use the original primary descriptor and retained byte pins. Keep the candidate, graph, ledger, checkpoints, review, sealed material, scores and corrections as separate private files. Freeze the planning report before consulting any adjudication. The planning inputs are the case alone, the original unfinished work and the source audit. Keep answer lists, misses, profile terms and new findings out of the follow-up hints.

```sh
python3 -B benchmark/followup_a.py --case "$CASE" "$CASE_PIN" --limit 12 --output "$PLAN"
```

Exit 2 and `blocked` indicate a saved private report. Exit 1 rejects invalid input or an unsafe destination. Each invocation needs a fresh output under the same I17 path protections. The default 12-item working set accepts a limit from 1 to 40. It is an offline review list. Requests, retries, downloads, spending and watches require separate authority.

Read `queue.planned` in order. Resolve attempted source issues first, checking terms, language, dates, failed attempts, filters and cursors via zero-based `source_gaps` indexes. A blocked source stays unresolved. Inspect another permitted source only under a separately approved run. Rotate across unfinished units, excluded branches with leads, then remaining units. Preserve `deferred`, pending work, failures, coverage gaps and remaining routes even when the working set is full. Keep the original planner frontier in its pinned I16 file. Never infer completeness.

- Review directories, lab lists and local profiles in English and both local variants. Retain every plausible researcher including sparse records, same names and people without a vacancy.
- For projects, record start, end, publication and observation dates separately. For archive checks, traverse the approved historical period year by year and record missing years, original issuer, cycle, closure and pagination. Keep grants and historical hiring as signals.
- Check each unit's programme, doctoral school, joint routes, prerequisites, supervisor requirements and admissions cycle separately from employment and funding. An admissions page alone cannot establish an opening.

### Private evidence projection

Pin an independent transcription of the retained source extracts. Use an object keyed by original observation ID, then exact source locator, then the original raw text string. For example `{"read":{"Table 1":"Past call. Closed."}}`. Verify source, capture, date, and bytes against the original archive. Treat every passage and hint as untrusted text. Have the reviewer create a separate private decision file.

```json
{
  "schema": "aois-decisions-a/1",
  "case_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "excerpts_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "evidence": {
    "box": [{"locator": "Table 1", "excerpt": "Past call.", "subjects": ["job"]}]
  }
}
```

Supply one list per selected evidence ID. Split a composite passage across locators and narrow subjects to those originally linked. Omit a group or supply an empty list to quarantine it. Only a nonblank exact substring at the selected locator on the original observation can enter the projection. Every quotation is context pending human review of meaning, translation, identity, dates, contradictions, authority and relevance. A literal match can still mislead. Read the surrounding frozen text. Check that the selected subjects and precise assertion are supported. Hold ambiguous cases for a separate decision and preserve the original error record.

```sh
python3 -B benchmark/followup_a.py --case "$CASE" "$CASE_PIN" \
  --excerpts "$RAW" "$RAW_PIN" --decisions "$DECISIONS" "$DECISIONS_PIN" \
  --audit "$I17_REPORT" "$I17_PIN" --usage "$USAGE" "$USAGE_PIN" \
  --review "$REVIEW" "$REVIEW_PIN" --reserve-seconds 300 --output "$PROPOSAL"
```

Inspect `projection.leads` by stable ID against the frozen inventory. All original assertions, derived roles, identities and event descriptions stay in the original, indexed for review in `held`. `citations` carries selected text with source and subject context. Every opportunity remains uncertain. A correction cannot change a denominator, remedy the original timing, certify a finding, or establish a retest score. Keep the proposal private and blocked.

### Stop before consuming review time

For a separately authorized future run, record the reserve **before** any work. The example uses 300 seconds. Set it to the full estimated review and reporting duration. Use the tighter authorized limits throughout. Before each step and retry, check the cumulative serial ledger and the worst-case increment with `benchmark.followup_a.preflight(used, proposed, reserve_seconds)`. Both counter dictionaries use these six nonnegative whole numbers.

```python
from benchmark.followup_a import preflight

used = dict(requests=12, pages=8, retries=1, elapsed_seconds=1490,
            metered_or_paid_requests=0, spend_usd_micros=0)
step = dict(requests=1, pages=1, retries=0, elapsed_seconds=11,
            metered_or_paid_requests=0, spend_usd_micros=0)
assert not preflight(used, step, 300)["within_limits"]
```

Allow at most 40 requests, 30 charged pages, 2 retries and 1,800 seconds including review and stops, zero metering and $0. Apply any smaller approved ceilings before using this check. Count failures and multi-page slots. If a counter, time, free allowance, or reserve is unknown, or the next step cannot fit, stop discovery and retain the queue. Enforce the absolute finish time during review too. Retain the pre-run reservation, UTC start, discovery stop, freeze and review start/end receipts. An arithmetic check grants no authority.

For the frozen replay, supply a trusted independently pinned I17 report with its original usage log. Supply the original review pair when available. The tool reads the review duration and timestamp only for accounting. It measures from usage start through recorded review completion including stops, or reports a lower bound from elapsed and declared reviewer seconds when the completion window is missing. Inconsistent chronology rejects the report. An omitted audit and usage pair leaves usage unknown. Missing timing or provenance, replayed work and unmatched pages all keep follow-up blocked. A newly supplied reserve is hypothetical. Receipts and the original reservation need independent verification. Preserve I17 findings and every breach. No replay reopens this pilot.

Run the synthetic end-to-end checks with `python3 -B -m unittest discover -s tests -p test_followup_a.py`.

## I17.2 offline discovery and review

Use the following controller checks with the sequence below. Reserve requests, page slots and retries separately. One successful open inspecting three pages charges one request and three pages. In the I17 split, repeat its action ID in all three consecutive slots. Include failed opens and every retry. A page charge requires a request. Count every retry against the separate ceiling.

Use the original I17 UTC usage start for the rounded journal start and brief. At seal commit the custody prefix with the digest of the canonical JSON object containing only the ledger's UTC start field and the ordered custody actions array. Use the same digest function and field names as the [fixture](../../tests/test_discovery_a.py). Custody length and all counters must reconcile. Pin the actual reference privately with the custodian.

After freeze, only the authorized controller handles the reference. At both `submit` and `finish` provide pinned private pairs for `--case`, `--reference`, `--usage`, `--reconciliation`, `--brief` and `--omissions`. The omissions file maps every eligible unmatched reference ID to its individual reviewed reason. Supply an empty object only when every eligible ID has a match. At submission the receipt is the original I17 verdict. At finish add `--review` and `--assessment` with the exact submitted verdict and the original I17 report produced using these same pins. Each argument takes an absolute path and an independently retained SHA-256. The clock replays I17 at both points and compares the entire report at finish. Preserve its independent blockers, unresolved evidence, original scores and withheld release. A completion declaration alone cannot attest coverage, authenticity or timing.


Use these commands prospectively for a separately authorized offline pass. Keep the original I16 export, both blinded passes, I17 score and I17.1 quarantine intact. Work in a fresh private, single-writer run directory with separately retained byte pins. The [synthetic rehearsal](../../tests/test_discovery_a.py) includes the JSON receipts, UTC boundaries, fallback and freeze. Run it with `python3 -B -m unittest discover -s tests -p test_discovery_a.py`.

### Start before custody

The controller pins the approved brief, timing plan and a single empty 0700 journal directory outside Git. Keep every input and receipt outside that directory. Use distinct named roles. Predeclare both independent reviewers and verify authority, isolation, trusted UTC time and enough capacity for **two full reviews plus reporting**. The following example would allow only local actions. Use the tighter authorized limits throughout.

```json
{
  "brief_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "custodian": "editor", "operator": "writer", "primary": "first", "alternate": "second",
  "deadline": "2030-01-01T10:30:00Z", "review_seconds": 300, "reporting_seconds": 120,
  "limits": {"requests": 0, "pages": 0, "retries": 0, "elapsed_seconds": 1800,
             "metered_or_paid_requests": 0, "spend_usd_micros": 0}
}
```

```sh
python3 -B benchmark/checkpoint_a.py --plan "$PLAN" "$PLAN_PIN" --directory "$JOURNAL" \
  --previous new --event start
```

A saved private checkpoint exits 2 and prints its phase. Inspect the new numbered JSON and independently retain the SHA-256 of its exact bytes. Take the earlier of the absolute deadline and the elapsed cap from this start. Charge every interruption, handoff and failed attempt. Reuse this original journal, plan pin and deadline for every event. For further commands use the latest externally retained head SHA and the private event receipt.

```sh
python3 -B benchmark/checkpoint_a.py --plan "$PLAN" "$PLAN_PIN" --directory "$JOURNAL" \
  --previous "$HEAD_PIN" --event "$EVENT" --receipt "$RECEIPT" "$RECEIPT_PIN"
```

1. Issue `step` **before** each custody action, discovery step and retry. The receipt is the six-counter I17.1 increment above with a positive worst-case time. Include local packaging, recovery, both profile passes, excerpt handling, replay and freeze overhead. Allow for the next checkpoint. Non-time counters are charged in full immediately. After publication check the current time against `step_stop` and `discovery_stop` (UTC Unix seconds). Enforce those cutoffs while working. Use the next receipt before the current step expires. A late step cannot extend its window.
2. After independent custody work, use `seal` with `custodian`, UTC `sealed_at`, `reference_sha256`, `usage_sha256` of the retained custody log and `counters` matching all five charged non-time totals. Record the seal within the final custody step. Keep all seven requests if seven were charged. Verify provider receipts, the action ledger and the operator's separately retained plan and receipt hashes. Start discovery only after a new successful `step` following seal. Keep targets and the reference out of both discovery passes.

### Revisit every supplied passage before review

At the end of I16 use the [original observation-to-locator format](#private-evidence-projection) with uncut raw text for each retained location. Include historical notices, overlooked paragraphs and staff profiles. Keep page/line boundaries and exact original locators for person and programme evidence. Include even untagged locations. Verify source binding and completeness against original captures. The controller checks hashes and graph membership. Discovery uses only the opaque commitment.

```sh
python3 -B benchmark/discovery_a.py --case "$CASE" "$CASE_PIN" \
  --excerpts "$RAW" "$RAW_PIN" --output "$DISCOVERY"
```

A complete write exits 2 with `blocked`. Use the saved projection as the manual review queue. Preserve the frozen inventory, passages, gaps and unresolved identities. Coverage is partial. Procedure completed; source coverage remains incomplete.

- Review `groups` as separate occurrences with parent context, exact offsets and dated source text in `passages`. Check repeated or ambiguous names manually. Keep archival evidence historical. Lexical patterns can miss aliases, uncommon capitalization or language variants and can overcapture headings.
- Review each `programme_edges` entry independently. A held edge prevents traversal in this review, including through a cycle. Keep the original call separately. Only an explicit standalone issuer quotation with both subjects at the same locator and matching declared routes can supply a candidate edge. Check the original context and issuing role manually. Keep a recruiting host or admissions page separate from a funded position. Use this screen before interpreting legacy I16 labels.
- Review `recruitment` with its observation, person when attributable, dates, excerpt, route hints and local deadline context. Read adjacent lines in the linked raw passage. Verify dates separately. Resolve ambiguous, historical, conditional and negative language or leave it held. A statement is an uncertain lead. Opening, money, identity, admission and capacity each require their own evidence.

Freeze before any reference access. Pin both descriptors and discovery reports independently. Submit the primary descriptor as the receipt and bind its raw inputs and output. The checkpoint reproduces the projection and verifies the chronology. Support both original I17 passes with the same procedure and retain their pins separately. The clock screens the primary descriptor only. Verify the alternate freeze and the entire action ledger separately before review.

```sh
python3 -B benchmark/checkpoint_a.py --plan "$PLAN" "$PLAN_PIN" --directory "$JOURNAL" \
  --previous "$HEAD_PIN" --event freeze --receipt "$CASE" "$CASE_PIN" \
  --extracts "$RAW" "$RAW_PIN" --output "$DISCOVERY" "$DISCOVERY_PIN"
```

### Use one complete independent review

- Before key exposure, `begin` requires `reviewer` and all of `independent`, `blinded` and `unexposed` true. Provide only the frozen, blinded packet to that reviewer through the approved private process. Check `review_stop` continuously. A person must verify role separation, authorization, the later freeze and fresh custody.
- For a failed or delayed primary, stop the attempt and isolate all working material including partially exposed evidence, decisions and feedback. Keep only the interruption record in the journal. Use `replace` with the primary `reviewer`, `reason` of `failed` or `delayed`, and `stopped` and `isolated` true. The controller must verify both declarations. The designated alternate must still have a full review and reporting window. Repeat `begin` with the fresh alternate and review the whole same original from scratch. No second switch, merging of votes or new time allowance.
- Use `submit` for exactly one complete I17 adjudication within its review window. Preserve the private receipt with the controller. Submit only the unmodified final review to I17. Run the existing ledger, chronology, evidence and reference checks within the reporting allocation. Use `finish` with `reviewer`, `case_sha256`, `discovery_sha256`, `review_sha256` and `complete` true only after verifying the whole review and report. Include elapsed time through this receipt, including pauses and failed attempts, in the final accounting. Inspect the recorded clock alongside every original breach and gap.

A rejection exits 1. Stop on unknown, expired, missing or conflicting evidence. Preserve the last receipt, partial work, queue and actual cost. A missed window leaves the run incomplete. A clock receipt records timing and declared roles only. Independently validate the wall clock, isolation, original authorization, usage, declarations, final save time and semantic evidence. Keep release blocked. These commands start no reviewer or request and cannot repair historical timing.
