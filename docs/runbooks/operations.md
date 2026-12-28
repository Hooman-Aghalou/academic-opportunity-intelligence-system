# Offline Python operations

Run Python 3.10+ from the approved resource root. In manual mode use the repository root. In a verified package use the folder containing SKILL.md. Keep the existing command syntax for text output. Put `--json` first for one JSON object on stdout. In Python, call `operate` with the same arguments as strings, omitting `--json`. Use a fresh interpreter for each release and `-B` to avoid writing bytecode into the package.

```sh
python3 -B scripts/aois.py --json resources
python3 -B scripts/aois.py --json sources --offline --country no
python3 -B scripts/aois.py plan --help
```

```python
from scripts.aois import operate

reply = operate(["sources", "--offline", "--country", "no"])
if reply["ok"]:
    print(reply["result"]["unresolved"])
else:
    print(reply["error"]["code"], reply["next_steps"])
```

The example checks definitions offline. It grants no live permissions. The same handlers support these operations.

| Command | Private output or result |
| --- | --- |
| [onboard create, onboard reopen](workspace.md) | New private local root or verified profile summary. No Drive required |
| [case portfolio](cases.md) | Write a private snapshot from verified cases. Returns creation status, schema, revision and university count |
| [case create, list, resume, save](cases.md) | Rebuild the local index, select a pinned case and checkpoint private work |
| [health](connections.md) | Write a private synthetic snapshot for one client. Returns creation status, schema, projection revision and simulation flags |
| [connections](connections.md) | Fictional per-client settings with separate selection, authorization and operation verification |
| [provider status, provider attempt](connections.md) | Offline readiness, per-account allowance and one permitted synthetic page. Inspect blocked results and fresh pins after failures |
| [setup, status](workspace.md) | Validate local settings and disabled automation. No account test |
| [profile](profile-intake.md) | Intake, propose, decide, status and export. Keep the profile ID and accepted revision |
| [investigate](investigation.md) | Checkpoint a bounded offline pass and publish private JSON, HTML and CSV |
| [audit](research-audit.md) | Cross-check a snapshot, source coverage, claims and second-pass changes privately |
| [opportunities](opportunities.md) | Prepare or audit private opportunities and historical signals offline |
| [researchers](researchers.md) | Generate or reconcile a broad private researcher inventory offline |
| [map](institution-map.md) | Generate a private review template or audit every mapped unit and source check offline |
| [expand](field-vocabulary.md), [sources](source-registry.md), [plan](query-planner.md) | Candidate terms, ledger or audit, plan start and resume. Record the revision and pending work |
| [validate](research-records.md), verify-probe | Check graph structure or three synthetic probe hashes |
| [store](private-storage.md) | Init, new, save, status, export, backup and restore with revision checks |
| [handoff](handoff.md) | Endpoint, status, prepare, verify, extract, release and accept. Transfer files separately |
| [dossier](research-records.md) | Validate one private I03 graph and export an offline directory. Add --evidence for private dated claims, sources, deadlines and coverage. Returns creation status, schema, projection revision and finding count |
| [panel](workspace.md) | Create offline HTML from a validated snapshot |
| doctor, resources | Save a private offline report, or compare the runtime with the approved revision |

## Response contract

`aois-operation/1` is a response format. Existing private data, workflow and handoff policy stay at 2.1. For example, an invalid research graph in packaged mode returns

```json
{
  "schema": "aois-operation/1",
  "mode": "packaged",
  "operation": "validate",
  "ok": false,
  "result": null,
  "error": {"code": "invalid_graph"},
  "next_steps": ["Check the research schema, references, dates and evidence."]
}
```

- CLI exit codes are 0 for success, 2 for usage and 1 for other failures. Use text mode for help. The Python call returns a dictionary without printing or exiting.
- `operation` is the validated command, including a subcommand such as `store.restore` where applicable. It is null before successful parsing. On success `error` is null and `result` holds a summary. Failed connection checks return a redacted status and remedy. Read the new settings revision before retrying. A failed doctor check can still return a summary with issues and a saved report.
- Branch on `error.code`. Fix `usage`, `invalid_input` or `invalid_graph` before retrying. Check local files and tools for `missing`, `permission`, `pdf_reader` or `unavailable`. Preserve existing outputs on `exists`. Review revisions, locks and ownership on `conflict` or `storage`. Inspect the private report on `readiness`. Replace damaged resources on `resources`. Check the last accepted state on `failed`. Follow `next_steps` and never assume a failed write rolled back. In particular, a release can freeze the sender before a receipt write fails.
- Keep results private. Successful summaries can include opaque IDs, revision hashes and counts. Documents, configuration pointers, paths, raw arguments and exception text stay out of JSON diagnostics. Use private files outside Git and the whole installation. Use fresh output names. Do not pass secrets as arguments.

## Comparing modes

Compare `resources` before work. Match the approved source SHA, data versions and raw SHA-256 values for defaults, source and field packs, panel and readiness fixtures. Hashes describe the shipped files, even when an operation selects a private override. The manual command reads local Git HEAD and reports a null plugin version. Check the working tree separately. Packaged mode uses the stamped revision and plugin version, checks the inventory and listed bytes before dispatch and needs no Git. Verify the entire package separately against the independently retained inventory digest before running code. A modified interpreter or replacement entry script cannot be authenticated by self-checks.

With identical inputs, accepted state and permissions, compare the response apart from `mode`, the stated version difference and local diagnostic observations. Compare deterministic exports byte for byte. New saves generate independent IDs, timestamps and revision hashes. Transfers also use fresh nonces. Compare the same accepted revision across interfaces, or verify each chain and compare exported state. Doctor reports describe the actual host, run ID and time. Only manual mode checks Git and repository instructions. Neither mode certifies client activation or remote access.
