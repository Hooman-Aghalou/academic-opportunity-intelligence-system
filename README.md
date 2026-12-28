# Academic Opportunity Intelligence System

**AOIS Plan v2.2 · 16 December 2026 · Manual operation**

**One installation. One personal profile. Multiple universities. Persistent academic intelligence.**

AOIS is becoming an installable academic research plugin for ChatGPT, Codex and Dot. Users will be able to set up a private profile, connect optional research tools, investigate universities and reopen a portfolio in a fresh conversation.

**Available today** — a manual skill, offline Python tools, a private offline portfolio and versioned private handoff. The planner prepares queries without contacting universities. The [private package builder](docs/runbooks/plugin.md) is available for offline review. Installation, integrated research, real provider access and four-client recovery still need testing.

See [delivery status](docs/manager/REGISTER.md), [plugin lifecycle](docs/runbooks/plugin.md) and [Connections & Integrations](docs/runbooks/connections.md). The product plan is v2.2. Existing settings and transfer files continue to use 2.1.

## Start here

Ask the [manual skill](.agents/skills/aois/SKILL.md) “Set up AOIS for me” for [guided local setup](docs/runbooks/workspace.md) on POSIX. Choose a CV, a summary or neither. Reopen with the same private location. Use [local cases](docs/runbooks/cases.md) to list saved universities, export the portfolio and resume one by ID. Drive is optional. The [offline walkthrough](docs/runbooks/plugin.md#reproduce-the-offline-portion) tests recovery with two fictional universities. Installed chat activation remains unverified.

1. Open [panel/index.html](panel/index.html) locally in a browser. Use **View sample** for fictional records or **Open JSON** for a private portfolio export. Download the file first if a cloud preview shows source text. The panel runs offline and exports filtered CSV.
2. For optional shared storage, follow [Workspace setup](docs/runbooks/workspace.md) to install a private Drive configuration outside Git on each device. Run `python scripts/aois.py status` with Python 3.10 or later. A valid configuration proves only that local settings were read.
3. For an explicit one-time investigation, use the [AOIS skill](.agents/skills/aois/SKILL.md) with the [charter](docs/PROJECT_CHARTER.md). On the web, load the resources from the same commit manually until cloud packaging passes verification.
4. Save private findings outside this public repository. Open a snapshot or build a self-contained HTML copy with `python scripts/aois.py panel INPUT.json OUTPUT.html`. Use private paths for both files.

**Checks, reminders and notifications are off.** No university, researcher or position is enrolled. Opening the panel or investigating a target never schedules anything. This release has no scheduler, autonomous collector, automatic sync, CV generator or mail sender.

For “Map this university”, follow the [institution map](docs/runbooks/institution-map.md). The offline review links unit decisions to private records and source checks, then reports unfinished branches and languages.

For “Find researchers”, follow the [offline researcher pass](docs/runbooks/researchers.md) to reconcile people from mapped sources, author affiliations and dated roles.

For “Find opportunities” or historical recruitment, use the [offline opportunity review](docs/runbooks/opportunities.md) to check calls, routes, application steps and past signals independently.

For a one-time [offline investigation](docs/runbooks/investigation.md), use a verified local case and frozen evidence bundle. Resume by revision and review partial coverage in private JSON, HTML and CSV.

For “Audit this investigation”, use the [offline research audit](docs/runbooks/research-audit.md) to review coverage, evidence, identities, recruitment and changes between passes.

## Offline operations

Use `python3 -B scripts/aois.py --json resources` to compare versions and resource hashes. The [operation guide](docs/runbooks/operations.md) covers the Python interface, structured errors and next steps in manual and packaged modes. Existing text commands remain available.

For a validated private research graph, open [university and researcher dossiers](docs/runbooks/research-records.md#open-a-university-or-researcher-dossier). Follow roles and listed contacts by finding ID, then export the matching directory or one researcher’s linked records as CSV. Choose [Evidence and dates](docs/runbooks/research-records.md#review-evidence-and-dates) to examine call status, deadlines, coverage and cited passages offline.

Ask “Show connection health” for an [offline snapshot](docs/runbooks/connections.md#review-connection-health) of simulated permissions, shared usage, remaining allowances and setup guidance. No live service is checked.

## Readiness checks

With the private configuration installed, run the following from the checkout on computer A. Use `local-b` on the second computer.

```sh
python3 scripts/aois.py doctor --offline --surface local-a --private-root ~/AOIS-private/readiness
```

This saves a new private report with separate entries for both local systems, ChatGPT Work web and Dot cloud. Only observed local operations can pass. See the [I01 runbook](docs/runbooks/tool-readiness.md) for private paths, browser checks, Drive recovery and the fresh-session protocol. Do not upload a real diagnostic report to GitHub.

## Private local storage

Run `python3 scripts/aois.py store init` to initialize an owner-only local directory. Use the [storage guide](docs/runbooks/private-storage.md) for per-machine configuration, saving with revision checks, exporting state and testing recovery. Keep development fixtures synthetic. Use the separate private intake workflow for a real applicant.

## Review a private background

Follow the [I05 intake guide](docs/runbooks/profile-intake.md) for a PDF, DOCX, text summary or optional CV-free start. Use the private HTML review and approve factual claims individually. New documents require fresh review. PDF extraction needs Poppler. Original CVs remain outside Git. The optional private scope export keeps research topics and opportunity terms separate for each university.

## Prepare private research terms

Use the [field vocabulary guide](docs/runbooks/field-vocabulary.md) and `python3 scripts/aois.py expand INPUT.json OUTPUT.json` to prepare separate research and academic unit searches. The ledger keeps original seeds, unknown terms, language gaps and remaining directions. It executes no searches.

## Inspect the source registry offline

Run `python3 -B scripts/aois.py sources --offline --country no` to validate the [Norway pack and source checklist](docs/runbooks/source-registry.md). It checks local definitions only. Candidate sources and free access still need verification before live use.

The [offline benchmark rehearsal](docs/runbooks/benchmark.md#i091-offline-rehearsal) tests interruption, recovery and evidence scoring on fictional sources. A separate bounded three-arm pilot ran with partial coverage. The [performance review](docs/runbooks/benchmark-pilot.md#i094-offline-performance-review) leaves incremental benefit undetermined.

## Implementation status

[AOIS-I01](docs/tasks/AOIS-I01-tool-readiness.md) supplies the diagnostic and handoff tests. I02 adds [local checkpoints, backups and recovery](docs/runbooks/private-storage.md). I03 adds [research records and offline validation](docs/runbooks/research-records.md) to the checkpoint store. I10 adds [verified private handoff](docs/runbooks/handoff.md) with a frozen sender and explicit receipt. I04 adds an offline field pack and query ledger. I05 adds private background intake and owner decisions. I06 adds an offline source registry and Norway pack. I07 adds the [offline query planner](docs/runbooks/query-planner.md) with separate discovery passes and resumable page budgets. A first bounded investigation and evidence audits follow later. Later, each finding can anchor a new truthful CV and a personalized message for review. Scheduled monitoring is optional and requires a separate instruction.

| Reference | Use |
|---|---|
| [Plan v2.2](docs/architecture/implementation-plan-v2.2.md) | Architecture, privacy, operating modes and release criteria |
| [Decision 0004](docs/decisions/0004-aois-v2.2.md) | Private plugin first, MCP decision before publication |
| [Roadmap](docs/ROADMAP.md) | Dependencies and acceptance gates |
| [Requirements](docs/FEATURE_COVERAGE.md) | F01–F76 and verification targets |
| [Operating protocol](docs/manager/OPERATING_PROTOCOL.md) | Revision control, review and ownership |
| [Agent instructions](AGENTS.md) | Mandatory repository behavior |

Use `python -m unittest discover -s tests` for offline checks. The public repository holds reusable logic and synthetic examples only. Each applicant supplies private storage, credentials and preferences. No license for public skill redistribution has been selected.
