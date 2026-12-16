# AOIS Plan v2.2 · Installable academic intelligence plugin

**One installation. One personal profile. Multiple universities. Persistent academic intelligence.**

16 December 2026 · [Decision 0004](../decisions/0004-aois-v2.2.md) replaces the delivery order in [v2.1](implementation-plan-v2.1.md). This is a product plan. The configuration, workflow and handoff policy remain at 2.1. See the [register](../manager/REGISTER.md) for what has passed.

The first user experience is a private installation. In a new conversation a user asks AOIS to set up a workspace, chooses optional connections, supplies a CV, summary or interests and confirms facts. The user can then investigate each selected university, compare findings and resume later without managing scripts or JSON. First prove this with two fictional universities and simulated providers. Live research requires a separate instruction.

## 1. Product and non-negotiable scope

Deliver the workbench as a plugin that users can install with their own accounts. Keep one current profile per workspace, with separate versions and one case per university. Reuse the academic skills and engine across applicants. Inputs are a university, private CV/background, keywords/interests, target routes and preferences. The maintainer's private case is the first real pilot, not a production persona. Other users bring their own stores, credentials and goals.

Discovery and ranking are separate; researcher discovery and vacancy discovery are separate. Retain plausible and uncertain researchers, including weak fit, no opening, unknown funding, sparse publications, unexpected units, junior/emeritus/affiliate roles and supervision authority that remains unknown.

Map the institution as a graph. Screen all mapped top-level units; traverse relevant/uncertain departments, institutes, centres, groups, labs, programmes, doctoral schools, campuses, affiliates and joint units. Reconcile official structures, CRIS portals, directories, project teams, theses/news, scholarly affiliations and external/local-language searches. No single provider, researcher count or sitemap proves completeness.

Keep current calls, programmes/cycles, grants/projects, historical recruitment, supervision/theses and future hypotheses distinct. Cover PhD/direct/integrated/industrial/collaborative/joint/network routes; research Master's/MRes/MPhil and funded thesis work; RA/GRA/scientific/project/research-engineering roles; TA/RA/combined graduate assistantships; scholarships/fellowships/bursaries/fee waivers/remission; internships, visiting, exchange, host and appropriate research-career routes. Retain unfunded/partial routes and later-career intelligence with eligibility clearly qualified.

## 2. Clients and responsibilities

| Client | Role | Proof required |
|---|---|---|
| Local computer A | Codex, Python, manual skill, offline panel | Approved commit, private setup, fresh save and recovery |
| Local computer B | Same release in an independent clone | Read A’s checkpoint, accept handoff, return a revision and reject stale edits |
| ChatGPT Work web | Interactive investigation, audit and review | Load pinned resources, use authorized sources, save and resume through Drive |
| Dot cloud | Delegated one-time research and later optional scheduling | Verify its own permissions, private reads and writes, cloud resources and both-computers-off execution |

Other browsers and phones can review downloaded exports or request a private summary. An optional private Space can point to the last accepted snapshot. It must show its revision and age. No separate project copy becomes authoritative.

Keep AGENTS.md as the only repository instruction file. Author the procedure once under .agents/skills/aois. Until a tested cloud package is available, use the [manual handoff](../runbooks/workspace.md) from an exact GitHub commit. A local login, enabled connector or successful interactive run cannot certify cloud execution. No new hosting, API inference or separate scheduler service is required for the initial pilot.

For full release, test the same bounded investigation, version checks, file integrity and fresh-session restore on each row. Distinguish blocked, failed and untested routes. Local development may progress while other clients await testing.

### Product boundaries

| Component | Responsibility |
| --- | --- |
| Plugin | Versioned portable package, capability report, guided setup and natural-language entry points. A local demo and a public listing have separate gates. |
| Skills | Select the procedure for setup, investigation, comparison, resumption and draft preparation. Preserve reasoning, provenance and unresolved questions. |
| Python | Reusable operations behind the CLI for profiles, planning, validation, storage, recovery and views. Return structured JSON results, errors and next steps. |
| Connections | Resolve host tools, permissions and resource limits per account and client. Use the [connection contract](../runbooks/connections.md). |
| Workspace and views | Preserve canonical private records. Rebuild interactive HTML and safe CSV from the same revision. Show source age, connection status and incomplete checks. |
| Future MCP adapter | Expose narrowly scoped operations after I24 review. No new hosting or privileged access during plugin development. |

Use the [plugin lifecycle](../runbooks/plugin.md) to test activation and resources outside the checkout. The installed skill must be self-contained. Record the build commit, package version, environment, operation and evidence. A manual fallback remains labelled manual.

## 3. Private storage, authority and handoff

GitHub holds code, instructions, skill source, field/country/source definitions, schemas, synthetic fixtures/tests, evaluation definitions, public-safe development reports and release artifacts. It holds no real CV/profile, person-level researcher inventory, applicant's opportunities, dossier, evidence cache, private assessment, correspondence or application state. Do not publish raw reviewer attachments that may contain credentials or personal details.

Private local example categories: profiles/<profile-id>, institutions/<internal-id>, runs/<run-id>, watch/<watch-id>, exports and backups. The private root is outside the checkout and configured per machine; actual paths/account/file IDs stay in private client configuration. Use stable internal IDs; ROR is an optional evidenced mapping, not a required folder identity.

Local use requires no Drive connection. Private Google Drive is the preferred shared authority for accepted revisions after transport verification. Store the root and seven folder IDs only in the private configuration. Use the same portable file on both systems. Test folder/file access and exact usable bundle fidelity; a connector's search ability or ability to edit Google Docs does not prove JSON/HTML/checkpoint upload and reload. Do not auto-convert canonical files into Google document formats.

I11.6 will bind a workspace to an approved profile revision and index each university by stable ID, accepted case revision and pending run. Keep the case store’s opaque identifiers separate from the profile document ID. Record the explicit association and check it on every reopen. Preserve earlier evidence when an updated profile makes a comparison stale. Rebuild the index from verified records after interruption. Never join cases by name.

A bundle includes profile/run/institution IDs, schema/data/workflow/field/country/policy versions, base revision, owner/session and authority epoch, work queue/cursors, claim/evidence records, budgets/health and artifact hashes. It contains no credentials. JSON is the structured master; HTML/CSV/XLSX are reproducible views. Restricted snapshots remain private with retention/rights metadata.

For each institution, record one active writable authority: local or Drive. Other locations hold frozen copies/proposals, never competing mutable masters. Initial transport uses explicit checkpoint export/import and ownership handoff:

1. Current owner completes an atomic checkpoint and records revision/hash and completed/remaining work.
2. Persist and verify the transfer bundle in the destination store.
3. Record the destination owner/surface and a new authority epoch; freeze the source writer before destination writes.
4. Destination verifies hash, versions, baseline and ownership; it refuses stale proposals instead of overwriting.
5. Return handoffs follow the same procedure. Reuse a verified accepted baseline and refresh stale claims.

Local mutual exclusion uses a tested deterministic lock primitive, atomic replacement and expected-revision checks. Timeout alone never authorizes takeover. Verify the original writer has stopped or use a storage-enforced fencing protocol before recovery. Do not rely on advisory instructions as proof against concurrent writers.

Drive/file transport may lack transactional compare-and-swap. Use a tested serialized owner protocol and unique immutable revision bundles; do not claim distributed locking it does not enforce. If overlapping writers become necessary, stop and review a narrow service/transactional store.

Cloud watch runs use unique append-only run IDs beneath their watch/run area, reading a frozen institution baseline. They do not mutate a local investigation, take over its ownership, or maintain a conflicting copy of its current revision. Comparison baselines live in the approved cloud watch state. Accepted watch findings are imported through a revision-checked proposal/handoff.

Local backups are versioned, encrypted where supported and stored off the source disk. Drive copies are not a substitute for a restore test. Test corrupted/interrupted save and restoration from the last successful revision. No live synchronized SQLite or blind local/Drive two-way folder sync.

## 4. CV use, field vocabulary and privacy

The owner permits CV and investigation content to be sent to the OpenAI models performing the work. Do not require training opt-outs, a local LLM or minimizing model context before a run. This permission does not authorize secrets in context, public publication, sending raw documents to unrelated services, professor outreach or application submission.

Private intake keeps document/version/page provenance, self-reported versus corroborated facts, original strings, dates, publication/language status and missingness. Interests can be aspirational and need not appear in the CV. Individualized eligibility, funding sufficiency and claims about experience require approved facts; broad discovery can run without a CV.

Use field packs with exact aliases, broader/narrower/related concepts, methods, modalities, applications, research locations, original-language labels and query families. OpenAlex topics, Wikidata labels, ESCO and other reviewed vocabularies can help author proposals. Routine run-local query expansions retain their rationale without a human approval ceremony; canonical vocabulary changes go through review.

No embedding pipeline, vector database, vector/semantic similarity scoring, embedding-based identity/researcher matching or semantic-search feature is planned at any stage. LLM interpretation of inspected evidence and ordinary text/topic/identifier search remain available. A provider's opaque internal ranking is not an AOIS embedding implementation.

The initial technical pack retains AI/ML/deep learning, CV/image analysis, LLMs/RAG/agents/tool use/evaluation, GeoAI/GIScience/GIS/geoinformatics/geomatics/spatial data science, EO/remote sensing/SAR/InSAR/multi- and hyperspectral/thermal imagery, LiDAR/point clouds, photogrammetry/SfM/3D geometry/reconstruction, geodesy/GNSS/surveying/mapping, robotics/SLAM/autonomy, environmental/climate/hydrology/forestry/agriculture, urban/transport/mobility/smart cities/digital twins and meaningful adjacent work. AI/CV/agents and spatial/EO are independent discovery branches, not mandatory keyword conjunctions.

Queries sent to search/retrieval providers are short task-appropriate phrases or identifiers. Record seed, relation, source/rationale, language, query family, results and remaining frontier. Budget exhaustion checkpoints the frontier and leaves coverage partial.

## 5. Evidence, identity, time and comparison contracts

Use stable institution/unit/person/role/output/project/grant/programme/opportunity/cycle/source/observation/claim/evidence/history/coverage/run/identity-decision concepts with explicit relationships. Every MVP concept needs a serialization and validation mapping, whether embedded or stored separately.

Claims have typed subject/predicate/value, supporting/refuting evidence, verification/confidence, effective time, observation/verification dates and contradictions. Important facts need inspected passages, original/resolved URLs, source authority, language/fidelity/read depth and workflow/extractor versions. Snippets are leads. Actionable calls, deadlines, rules and support need original issuer/delegated official evidence.

Add stated-availability claim types: accepting/not accepting specified student/role routes, join-us wording and recruitment conditions. Preserve the exact statement, date, route scope and uncertainty. Student/team lists are activity evidence, not proof of remaining supervision capacity or money.

Identity resolution is non-destructive and reversible. Provider IDs/author clusters are mappings requiring evidence; names/email alone do not justify merges. Separate current/former/multiple affiliations. A conflicting ORCID or move is reviewed; it never rewrites old grants/publications.

Preserve event, publication, capture, retrieval and first-observed time. Programmes and annual cycles differ. Rolling/recurring are attributes; reopened is a change event. Keep date-only values and unknown timezones. Funding records preserve amount/currency/period/gross-net/fee basis/duration/benefits/recipient share and unknown components.

Research compatibility, current opportunity evidence, historical potential, eligibility, funding adequacy, urgency, confidence, preferences and readiness remain separate private views. Missing evidence is unknown, not zero. No global admission probability, prestige/citation exclusion, private-personality prediction or grant-to-opening inference.

## 6. Discovery and source strategy

Map official sources and CRIS/portal families explicitly: Pure, Converis, Esploro, VIVO, NVA, relevant repositories/DiVA and institutional research portals. Use only documented/permitted access; source branding does not establish an open API. ROR and sitemaps seed identity/entry points, not complete department or page denominators.

Include scholarly institution-and-topic/text discovery in the MVP, with OpenAlex access tested before it becomes a dependency. Use topic-filter, text-query, institutional and historical passes; a recent-year window is a priority pass, never the edge of the inventory. Extract authors linked to the target institution in the specific work, retain ambiguous leads and verify current roles officially. Supplement sparsely publishing/new people through directories, appointments, teams and ORCID where useful. Do not treat OpenAlex or ORCID as a staff census.

Official degree/HR/lab/project/funder sources and delegated systems such as Jobbnorge, Varbi/ReachMee and institution-linked ATS belong in opportunity checks. Verify delegation, actual call text, attachments, dates and lifecycle; JSON-LD is supporting source content, not sufficient proof of current openness. Aggregators supply leads and corroboration. Targeted archives and thesis/supervision records preserve history.

DART-Europe is closed and is not a live integration. Current NVA/access/funder details are tested for the actual country. Community API clients, Wayback client defaults and example endpoints do not establish provider contracts.

Default stack: available native search/fetch; user-authorized OpenAlex access; Firecrawl within verified free allowance; Apify only as an audited bounded fallback. ROR/Crossref/ORCID/DBLP and country sources are added as justified read routes. Semantic Scholar is optional enrichment and never an MVP key dependency. No additional paid account or automatic credit purchase.

Measure per-provider free balances/reset times, requests/credits, host usage/limits, pages, retries and wall time. Hard incremental spend is $0. Included subscriptions/credits remain finite resources. Unknown cost bounds stop the relevant metered action; use a safe alternative or report a gap. Controls and queues are shared across runs.

## 7. First usable output and quality gates

The current portfolio panel opens an empty workspace, a separate fictional sample or an aois-panel/1 export. Select an institution, filter findings, sort by deadline or title, open sources and download formula-protected CSV. The static viewer has no write access to Drive. Use a private, versioned HTML copy for offline review. Findings retain IDs for future actions. This projection does not replace the claim and evidence records.

The first complete investigation prototype produces structured JSON, self-contained HTML and CSV together. HTML has a concise summary first, polished readable typography/layout, responsive and keyboard-usable navigation, sortable/filterable researcher and opportunity tables, current versus historical sections, funding/deadline views, coverage/gap/source-health panels and clickable claim evidence.

Bundle CSS and required JavaScript locally in the file; no CDN, analytics, remote fonts, tracker or automatic external fetch. Escape untrusted values, validate link schemes, handle long/multilingual content and prevent CSV formula injection. Counts/labels in every view come from the same master revision. XLSX is a later generated view, never another master.

Coverage labels remain coverage-complete, coverage-complete with unresolved gaps, and partial, for a declared institution/scope/as-of date. The gap label always adds “procedure completed; source coverage remains incomplete.” Queued mandatory work, truncated pagination or unfinished mapping is partial. Failures stay in denominators. Separate accounted-for branches from successful inspections and show map confidence.

Use channel overlap, incremental yield and independent audits as diagnostics. Capture–recapture may be an optional separately reviewed experiment, never a completeness guarantee or release gate.

Complete a private installation walkthrough before the first live comparison. Use pinned procedures for unfinished production skills and record any manual steps. It can be honestly partial. Then harden contracts/modules from observed failures and run two audited institutional pilots, held-out known-researcher/history fixtures and different synthetic profiles. Owner-supplied names are optional; expected answer lists never enter production prompts.

Full release needs traceable fresh actionable calls, no known false merges, all mandatory branches accounted for, profile isolation, restore/handoff, reproducible HTML/CSV, and equivalent bounded runs across all four surfaces. A partial prototype does not establish complete university coverage.

## 8. On-demand operation, monitoring and personal materials

The default state has no schedule, targets, checks, reminders or delivery. Setup, opening a panel, a new result or a one-time investigation cannot enable a watch. “Check this person now” runs once. “Monitor this lab every Tuesday for six weeks” defines a potential time-limited watch. Resolve missing scope, cadence, timezone, duration or stop condition and desired reporting before activation. Avoid overlapping watches. Do not silently schedule an example cadence.

After explicit authorization and technical readiness, use one tested cloud scheduler, preferably Dot. Each private watch records the requested university, researcher or position, active period, interval, timezone, budget, last good per-source baseline, next run, owner and paused/expired state. Allow independent cancellation, expiration and health checks. Reminders require their own selected milestones and offsets. External notifications require separate destination, content and recipient approval.

Before activation, test cloud access and restoration with both computers off and review three finite dry runs. Compare known pages and new URLs, including changed deadlines, funding, reopenings and appointments. Store private append-only events keyed by target, cycle and meaningful field change. Ignore cosmetic edits. Test duplicate replay, failed writes, overlapping work, expired permissions, empty responses and access errors. Retain the last good baseline on failure. Report partial, failed and healthy no-change states separately. Never let a watch overwrite an active case.

### Future action from any finding

From any university, researcher, lab, project, opportunity, scholarship or historical lead, select **Prepare CV** or **Prepare message**. Resolve the associated target, intended recipient, route and current evidence. For an expired call or grant, offer an accurate exploratory inquiry rather than suggesting it is open. If essential evidence is missing, display the gap before producing unsupported content.

Create a new CV version using the approved profile, relevant projects, methods, publications and documented selection criteria. Reorder and rewrite for the finding while preserving dates, authorship, qualifications and language levels. Keep a fact-to-source map, differences from the base CV and unresolved requirements. Never overwrite the source CV. Produce editable and PDF versions after layout checks.

Prepare a related private message using verified recipient details, inspected papers or projects, specific applicant evidence and a clear request. Preserve a variant history under applications/profile-id/finding-id/version alongside the profile revision, evidence revision, recipient, attachments and review status. Revalidate when the target or CV changes. Approval to prepare files never authorizes a mailbox draft, sending, follow-up, submission or sharing.

Track linked admission, employment, funding and consent processes, documents, referees, interviews, receipts and outcomes. A calendar is an optional derived view.

## 9. Delivery and comparison

Follow the [roadmap](../ROADMAP.md) and [operating protocol](../manager/OPERATING_PROTOCOL.md). Package and rehearse the private plugin before benchmarking. Compare an unaided agent, the same agent with the written procedure and the installed plugin with its engine under equivalent conditions. Use the [benchmark protocol](../runbooks/benchmark.md). Measure any gain against time, cost and errors before changing the research method.

After the two independent pilots, decide which adapters to add and whether an MCP server is justified. Evaluate local and remote execution separately. Require a reviewed plan for identity, authorization, isolation, recovery, rollback, hosting and costs before deploying services. Recheck directory constraints before first submission. Public distribution requires an owner-selected license, dependency notices, privacy and deletion policies, clean installation and recovery tests, exact-revision review and separate owner authorization for submission and publication.

One install means one AOIS package with guided setup. Each execution environment still needs compatible tools and permissions. Never promise that a desktop install or device credential automatically transfers to another computer, web session or Dot.
