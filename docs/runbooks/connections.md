# Connections & Integrations

**Design for I11.3–I11.5 and I08.4.** Today the [offline diagnostic](tool-readiness.md) and [source registry](source-registry.md) identify required checks. They do not connect accounts. No connector installation, account creation, token issuance, quota use or live test follows from this guide.

## Offline settings walkthrough

I11.4 offers fictional connections during setup and later through “Show my AOIS connection settings”. **Use locally** requires no connections. **Skip for now** makes no change. Storage and research are independent. Choose either, both or neither. For a simulation, first [create or reopen](workspace.md) the confirmed private local workspace and compare its pins. Ask which client, service and fictional account to use. Never ask for credentials. A client label only partitions this rehearsal.

Use the following operator example from the resource root. Read each result before continuing. Use the current settings `revision` as SETTINGS, initially `new`, and the selected opaque `account` as ACCOUNT. Keep them private. Never pass a provider identifier. Stop on a failed step and review status. The owner need not run commands or edit JSON.

```sh
python3 -B scripts/aois.py --json connections "$ROOT" "$WORKSPACE" local-a drive status
python3 -B scripts/aois.py --json connections "$ROOT" "$WORKSPACE" local-a drive select alpha inspect --expected "$SETTINGS"
```

Show the selected account, client, service, intended operation, benefit, possible data, simulated permission and $0 policy. Nothing leaves the machine. Choosing a different operation or account replaces this service's selection and clears earlier authorization and verification. Confirm replacement first. Only after explicit consent for this exact selection, run authorization, then verify the same operation using the newly returned revision.

```sh
python3 -B scripts/aois.py --json connections "$ROOT" "$WORKSPACE" local-a drive authorize --consent "$ACCOUNT" --expected "$SETTINGS"
python3 -B scripts/aois.py --json connections "$ROOT" "$WORKSPACE" local-a drive verify inspect --expected "$SETTINGS"
```

- Repeat independently for each requested service. Clients are `local-a`, `local-b`, `chatgpt-work-web` and `dot-cloud`. Accounts are `alpha` and `beta`. Use `status` for available operations and permissions on `drive`, `native`, `openalex`, `firecrawl` or `apify`. For example select `beta works` on `openalex`. No Actor runs.
- Status reads local observations only. Confirm the fictional alias in `selected` before consenting again. It is derived from the local reference and becomes null after forget. Enabled means a connection was requested and has not been disabled. Inspect observed state, authorization, verification, UTC check and expiry, blocked operation and next step separately. Fictional grants expire after one hour. Verification never extends them. This assumes a trusted UTC clock. Read-only status cannot remember an expiry across a clock rollback. If the clock changes unexpectedly, stop and reconnect with fresh consent after correcting it. Allowance stays unknown and live access stays false.
- To rehearse a failure append `--simulate` and one of `unavailable`, `signed-out`, `wrong-account`, `wrong-scope`, `denied`, `expired`, `revoked` or `failed` to authorize, reconnect or verify. A failed observation stops this binding and invalidates prior success. No queue or live action exists. Keep earlier findings and unresolved work.
- Review status and obtain fresh consent before `reconnect --consent "$ACCOUNT" --expected "$SETTINGS"`. Verify anew. Use `disable --expected "$SETTINGS"` to retain the selection without active checks, or `forget --expected "$SETTINGS"` to remove it locally. Neither revokes access at a provider. Actual revocation belongs in the provider or host account controls.
- Before each simulated authorization, verification or reconnection, AOIS saves a blocked revision. If this save fails, no adapter check runs. If a check or its final save is interrupted, read status in a fresh process. An `interrupted` binding cannot reuse its earlier grant. Confirm the account and obtain fresh consent to reconnect using the new revision. Disable and forget also remain available.
- Keep local settings outside transfers and exports. Each service and client has a separate owner-only file in the workspace root. Writes lock the workspace marker and replace settings atomically. On interrupted writes, recheck status and reconcile before retrying. Never promote temporary files. Preserve damaged files for private recovery. Checksums cannot prevent rollback or malicious changes by the same OS user. Disconnected or damaged settings do not block local records.

## Rehearse provider readiness offline

I11.5 tests fictional facts only. The operator runs the commands for the owner. Use a new synthetic workspace and the settings walkthrough above. Never use a real identity or enter credentials. A settings check alone proves no allowance. Each provider attempt checks the current verified binding under lock, rehearses readiness and saves at most one fictional page. No research, transfer, external request, watch or charge occurs.

| Service and operation | Fixture and required proof | Negative examples for `--simulate` |
| --- | --- | --- |
| `drive readback` | Selected account, owner-only root and children, exact original bytes | `wrong-account`, `shared-root`, `shared-child`, `changed-bytes` |
| `openalex works` | Authenticated two-page cursor handoff and free requests | `anonymous`, `pagination`, `unknown` |
| `firecrawl map` | Exposed operation, allowed terms, free credits, bounded $0 cost and no auto-purchase | `unavailable`, `terms`, `paid`, `uncertain`, `top-up` |
| `native inspect` | Same permitted public page after a recorded Firecrawl gap, bounded page allowance | `insufficient` |
| `apify map` | Same gap, separate approval of the sample Actor and exact inputs, known units and $0 maximum | `exhausted`, `paid` |

Select, authorize and verify the exact operation first. Use `one` or `two` as the fictional run. Each primary service has its own three-page English source per run. Keep the settings revision in BINDING. Read the provider result’s `revision` into RUN and `cursor` into PAGE, initially `new` and `0`. Supply `--permit` only after approval of this one simulation, including the source, page, operation, account and cost bound.

```sh
python3 -B scripts/aois.py --json provider "$ROOT" "$WORKSPACE" local-a firecrawl map one status
python3 -B scripts/aois.py --json provider "$ROOT" "$WORKSPACE" local-a firecrawl map one attempt --binding "$BINDING" --expected "$RUN" --cursor "$PAGE" --permit --simulate rate-limit
```

Read status again after any failure. A failed attempt can advance the run revision and spend simulated units. Check `history`, historical `gaps`, retained `evidence` and current `pending`. Report missing source, language and pages. A settings change requires a new binding pin. Rehearse revoked access via `connections verify` with `--simulate revoked`. A provider account mismatch also invalidates the binding. Reconnect with consent and verify again, using the original alias to resume. Forgetting drops the local binding only. A different fictional account cannot read or resume that run. Use the original selection to inspect it again.

Only a current public Firecrawl gap on the same run and pending page permits fallback. Eligible reasons are unavailable service, quota or cost block, rate limit, timeout or failure. Terms and identity refusals do not qualify. No automatic fallback. With explicit permission, verify the alternative on the same alias and client of use, take **its** settings revision and the existing run pins. For native use `native inspect` with `--fallback-from firecrawl`. For Apify first show the gap, Actor `sample-map`, input `sample-public` (only this run’s current page), terms and $0 ceiling. Obtain separate run approval. Inspection permission is insufficient.

```sh
python3 -B scripts/aois.py --json provider "$ROOT" "$WORKSPACE" local-a apify map one status --fallback-from firecrawl
python3 -B scripts/aois.py --json provider "$ROOT" "$WORKSPACE" local-a apify map one attempt --fallback-from firecrawl --binding "$ALTERNATIVE" --expected "$RUN" --cursor "$PAGE" --permit --approve-actor sample-map --inputs sample-public
```

### Shared synthetic accounting

- All simulated clients and both runs use one private POSIX workspace, one marker lock shared with settings and one account budget per service and alias. A busy lock returns `storage`. Recheck before retrying. The separate I07 planner ceiling still applies to future research.
- Each account starts with four fictional units on first observation. A five-minute observation can be `unknown`, `stale`, `insufficient` or `exhausted`. Try those names with `--simulate`. After unknown or stale, explicitly request a fresh synthetic observation with `--refresh` on a permitted attempt. No refresh, selection, retry or reconnect refills a balance. Use a separate fresh fictional workspace for an independent rehearsal.
- Before a new observation, save a temporary block on the page and shared allowance. If this save fails the observation never starts. Only a successful identity and operation proof can refresh a balance. A failed first proof leaves it unknown. Request a fresh observation explicitly after correcting the failure. If interrupted after the block is saved, stop even with zero reserved units. The earlier balance and fallback gap cannot authorize retries. Preserve the ledger for reconciliation. Other accounts and unrelated pages retain their own state.
- Reserve two before retrieval. Default `success` uses one. `full-use` uses two. `rate-limit` uses zero. `failed` and `timeout` have explicit one-unit receipts. Release the difference. Failed pages stay pending. `interrupted`, `overrun` and missing receipts freeze the reservation and affected work. Stop and preserve the entire private ledger for reconciliation. No automatic release or recovery is supported.
- Keep `.synthetic-provider` private with the workspace, outside transfers, exports and packages. Missing or damaged ledger contents under this directory block work. Never remove it, restore older state, promote temporary files or copy the workspace between clients. This rehearsal trusts the local user, clock and filesystem. Checksums cannot detect total deletion, rollback or deliberate rewriting by the same user. It proves no distributed lock, actual balance, authorization, client compatibility or live readiness. Live checks wait for separate I09.2 authorization.

## Review connection health

Ask “Show connection health”. Confirm the local workspace and client as above. On POSIX choose fresh absolute JSON and HTML destinations in an owner-only directory outside workspaces, Git and the installation. For example, for the local-a simulation run

```sh
python3 -B scripts/aois.py --json health "$ROOT" "$WORKSPACE" local-a "$JSON"
python3 -B scripts/aois.py --json panel "$JSON" "$HTML"
```

Open the HTML offline or use **Open JSON** in the panel. Under **Return to setup** compare the revision privately with the creation result. The aois-health/1 SHA-256 covers the canonical storage encoding including the UTC export time, excluding the revision itself. It detects accidental edits. It cannot authenticate the sender, prove freshness or detect rollback. Use only trusted private exports. **Export health CSV** downloads all five services from that revision. Choose private storage and import as text. Keep all three plaintext files private.

- Read the snapshot as of export. Each card names the provider operation under review. A different permission, even verified, cannot cover it. Check enabled, observed, authorized and verified separately. A client label identifies a simulation only. No real authorization, provider observation or request occurs.
- Recorded use sums reconciled units across runs and clients for the selected fictional account. Holds are separate. Zero recorded use can mean no account or no receipts. Unknown, stale and interrupted allowances conceal the remaining amount. A fresh observation can still be insufficient or exhausted. Never add different units together.
- Pending errors show the last failure per service on each unresolved page for this client and selected account, without run or page details. A failed cost or terms check can coexist with an earlier balance. Blocked means stop. Review and fallback-only still need a separate page review, fresh checks, explicit permission and any fallback approvals above. No metered activity or automatic refresh. Keep the hard $0 limit.
- Use **Return to setup** for instructions. Ask AOIS to reopen the same local workspace. Review status privately before any separately requested change. Preserve settings, receipts and pending work on interruption, corruption, clock errors or mismatched pins. Stop and reconcile against the original workspace and verified backup. Never retry a held page automatically. Generate a new export after changes or expiry.

## Provider requirements for later live work

Offer **Use locally**, **Connect storage**, **Add research tools** and **Skip for now**. Reopen these choices in settings. Show the benefit, information sent, permissions and cost policy before each authorization. Drive and research tools can be selected independently. A disconnected provider never blocks viewing previous research. Avoid a dependency on an embedded sign-in form. Use the supported host connection screen or a provider-managed flow.

| Service | Purpose | Proof required before use |
| --- | --- | --- |
| Local workspace | Private profile and findings | Owner-only root outside Git, successful save, reload and rollback |
| Google Drive | Optional shared storage | Correct account, owner-only root and children, original byte readback and [authority handoff](handoff.md) |
| Native research tools | Public search and page inspection | Available operations, terms, source visibility and bounded usage |
| OpenAlex | Work-level affiliations, authors, institutions and topics | Approved API route, separate authenticated pagination proof and known remaining free allowance |
| Firecrawl | Authorized website mapping and extraction | Exposed operation, verified current free credit coverage, cost ceiling and applicable access rules |
| Apify | Bounded fallback for documented gaps | Gap, approved Actor and inputs, exact cost bound, terms and separate authorization before a run |
| ORCID, Crossref, ROR, DBLP, Semantic Scholar | Additional academic identity or enrichment evidence | Check each public route and applicable conditions at I19.n. Request credentials only when necessary |
| Docs, Sheets, Calendar, Gmail | Later editable outputs, derived views, events or drafts | Explicit feature and account permissions. Each external write has its own action boundary |

Prefer supported host authorization. If needed and approved, use a per-user key through a secure credential store. [OpenAlex authentication](https://help.openalex.org/api/authentication/) describes personal and assistant-key flows. An assistant-key request may trigger an email. Only use it with permission and a protected path for the returned key. No credentials in prompts, application logs, shell history, URLs retained as evidence, snapshots, Git, Drive configuration or exported artifacts. If this path is unavailable, report the operation blocked. Never ask for a pasted key in chat.

## Provider operations

Keep a single interface for CLI, plugin and any future MCP adapter. Every request names the workspace, client, provider and intended operation. A local opaque account reference resolves only within its workspace. Return structured data or a redacted error with an actionable next step. Credentials stay in the host or credential store.

| Operation | Behavior |
| --- | --- |
| Discover | Enumerate visible tools and capabilities locally. Never infer sign-in from presence |
| Connect or reconnect | Request a specific scope with consent and confirm the intended account. Never silently change users |
| Verify | Check the selected operation with the smallest authorized probe. Record observation date, client and scope |
| Allowance | Obtain remaining free units, unit type, reset or expiry, and maximum incremental cost. Treat missing values as unknown |
| Retrieve | Require investigation authority, permitted access and an available shared budget. Save source, cursor, results, errors and usage |
| Disable or forget | Stop future calls and cancel queued use of this binding. Preserve research, invalidate checks and retain unresolved work. Distinguish local removal from provider revocation |

Show enabled state separately from observed state (unavailable, visible, authorization needed, verified, expired, revoked or failed). Show allowance separately (unknown, sufficient, insufficient or exhausted). Include last check, expiry, blocked operation and suggested remedy. Display a dated, redacted projection only in HTML. Refresh using the authorized host, never through an automatic request on opening a dossier.

## Failure and spending policy

- Recheck account, scope and authorization after a move, reconnection or expiry. On mismatch, preserve the current workspace, stop the affected calls and offer account selection. Never import another user's history.
- Follow the [Firecrawl credit usage reference](https://docs.firecrawl.dev/api-reference/endpoint/credit-usage). A balance alone does not establish zero incremental cost. Check pricing, operation bounds and top-up behavior. No paid overages or auto-purchase.
- Serialize metered work against one verified allowance per provider account across active runs. Reserve the upper bound before starting, reconcile observed usage and release the unused amount. If shared accounting is uncertain, pause metered operations. The I07 offline page ceiling is a separate constraint.
- On timeouts, rate limits, unclear terms or exhausted quota, save the cursor and typed gap. Preserve prior evidence. Use an authorized alternative only within the original data scope and cost limit. Report missing sources, languages and pages.
- I11 tests use synthetic adapters and secret canaries. Test two users, unavailable tools, a false positive sign-in, wrong scope, revoked access, missing quota, parallel reservations, expired checks, retry and reconnection. Verify no real calls. Follow I09.2 for separately approved live checks.
