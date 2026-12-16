# Connections & Integrations

**Design for I11.3–I11.5 and I08.4.** Today the [offline diagnostic](tool-readiness.md) and [source registry](source-registry.md) identify required checks. They do not connect accounts. No connector installation, account creation, token issuance, quota use or live test follows from this guide.

## Onboarding and settings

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
