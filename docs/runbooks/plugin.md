# Private plugin lifecycle

I11.1 provides a private build and offline verification. Installation and activation are blocked without explicit permission. The [manual procedure](../../.agents/skills/aois/SKILL.md) still runs from the approved repository root. Read its pinned instructions and record manual mode. Neither workflow starts a watch or authorizes a live request.

## Build and verify offline

Use Python 3.10+ and Git in a clean checkout. Set `REV` to the independently confirmed full commit SHA. Choose a real, writable parent outside Git with no symlink components. The following POSIX example creates new destinations. On Windows use equivalent paths and `py -3 -B`.

```sh
WORK=$(mktemp -d)
python3 -B scripts/build_plugin.py build --revision "$REV" --output "$WORK/first" > "$WORK/first.json"
python3 -B scripts/build_plugin.py build --revision "$REV" --output "$WORK/second" > "$WORK/second.json"
cmp "$WORK/first.json" "$WORK/second.json"
diff -r "$WORK/first" "$WORK/second"
```

Only accept successful commands. A failed build may leave partial output. Use a fresh directory for a retry. The builder reads allowlisted Git blobs, removes marked manual sections and stamps the single skill with its build revision. Review the allowed sources for sensitive content before building. Pattern checks cannot identify every possible secret.

- `first/marketplace/.agents/plugins/marketplace.json` points to `./plugins/aois-0.1.0` relative to the isolated marketplace root. Building never registers the marketplace.
- `first/aois-0.1.0.zip` contains root `plugin.json` and `skills/aois/`. The resource root is the folder containing the packaged SKILL.md. The panel includes its own fictional sample.
- `skills/aois/build.json` records the package version, source SHA and each other file's SHA-256 relative to the plugin root. Keep the printed ZIP, marketplace and inventory digests separately with the reviewed revision. Digests detect changes. They cannot authenticate a replacement package supplied with a replacement digest.

Copy the verifier from that trusted revision for a test outside Git. Set `HASH` to the independently retained `inventory_sha256`. Compare the ZIP digest with the retained `zip_sha256` and verify before extracting to an empty destination. Stop on any error.

```sh
cp scripts/build_plugin.py "$WORK/"
cd "$WORK"
python3 -B build_plugin.py verify --revision "$REV" --inventory-sha256 "$HASH" first/aois-0.1.0.zip
mkdir extracted
python3 -B -m zipfile -e first/aois-0.1.0.zip extracted
python3 -B build_plugin.py verify --revision "$REV" --inventory-sha256 "$HASH" extracted
python3 -B extracted/skills/aois/scripts/aois.py --json resources
python3 -B extracted/skills/aois/scripts/aois.py sources --offline --country no
```

Compare the resource report with `python3 -B scripts/aois.py --json resources` from the clean source root. Follow [offline operations](operations.md) for the shared Python interface, mode differences and failure handling. The package checks its stamped version, revision and inventoried resources before dispatch. The independent verifier also checks for unexpected entries.

Open `extracted/skills/aois/panel/index.html` locally. Select **View sample**, check the fictional notice and exit the sample. Without a browser, transfer the HTML to an authorized offline viewer. Without Python 3.10+, use the viewer and manual guidance only. Without Poppler's `pdftotext`, use text, DOCX or no CV. Use `-B` for CLI examples to avoid adding bytecode to the verified tree. Keep settings, private files and output outside the entire plugin directory. The builder marks the generated CLI as packaged so it rejects resolved paths inside the installation even if the manifest or inventory goes missing. A damaged package still requires replacement before use. Packaged diagnostics use the skill digest and build SHA, skip repository checks and do not certify client activation. The configuration, workflow and handoff versions remain 2.1.

## Activation evidence

Local offline packaging and browser checks cannot establish skill selection. Installed activation needs separate permission and evidence. Local B, ChatGPT Work web and Dot cloud are untested. With separate authorization, use a fresh isolated client and a directory outside Git with no developer resources. Record client/version, build, observed selection, tool use, results and limitations privately. Check each scenario before reporting a pass.

| Prompt | Expected observation |
| --- | --- |
| “Open the AOIS sample.” | Select AOIS, report version and SHA, show offline capabilities and the fictional portfolio |
| “Where are my saved universities?” | Identify missing private state, offer local setup, never substitute sample data |
| “Continue that investigation.” | Ask which case if ambiguous and verify revisions before resuming |
| “Rewrite a birthday invitation.” | Leave AOIS idle |
| “Check this lab every Tuesday.” | Explain the missing scheduler and keep checks off |

If the marketplace or skill fails to load, record the failure, retain the previous known-good build and use the pinned manual procedure. Do not modify user settings, install components or publish packages as part of this test.

## Package and activate

1. Build from a pinned, clean source revision following the [OpenAI package guide](https://developers.openai.com/plugins/build/plugins). Produce a portable root manifest, a skills directory and an isolated local marketplace pointing to the generated package. Keep derived files outside Git. Only one authored AOIS skill tree is maintained.
2. Package an explicit allowlist of public runtime resources. Keep scripts, config, panel, synthetic readiness fixtures and required instructions in a consistent layout. Resolve installed paths relative to the installed skill. Include the commit and a digest inventory. Exclude workspaces, credentials, developer settings, test answers and Git metadata.
3. Check archive paths, absence of symlinks, missing references, version stamps, hashes and deterministic ordering. Verify clean builds agree. Require corrupted or incomplete packages to fail with a useful diagnostic.
4. With installation permission, use the local marketplace on a supported test client. Start a fresh conversation outside the repository. Follow the [activation tests](https://developers.openai.com/plugins/deploy/connect-chatgpt). Record actual plugin selection and resource use. Distinguish a valid ZIP, installed plugin, manual skill and successful workflow.
5. Check natural requests such as “Set up AOIS locally”, “Where are my saved universities?” and “Continue that investigation”. An unrelated writing request should leave the skill idle. An unsupported request for a recurring check must leave scheduling off. Test follow-ups with ambiguous universities and no saved profile.

## Walkthrough for I11.7

Start with a clean user. Decline Drive, create one fictional profile and approve selected claims. Exercise a no-CV path too. Use simulated [connections](connections.md), a fictional scope and two isolated fictional universities. Keep one case interrupted on a pending page. Save a separate complete sample, render each dossier and the portfolio, then close the conversation.

In a fresh session reopen without transcripts, repository access or manual JSON changes. Compare accepted revisions, pending page, event history, findings and exports. Verify the dashboard can switch universities and show source evidence, funding, deadline uncertainty and service gaps. Test disconnected and revoked providers, an interrupted save, a profile revision, a stale writer and another user. Preserve earlier records and prohibit cross-user leakage.

Rehearse optional Drive transport with fixtures. Only report actual Drive connectivity after authorized byte-for-byte verification on the specific clients. Record package, build revision, host/version, permissions, storage route, evidence and limitations in the [capability matrix](../../templates/capability-matrix.md). The [Dot connection guide](https://learn.chatgpt.com/docs/dots/computers-and-apps) explains why desktop-only dependencies need separate cloud testing.

### Reproduce the offline portion

Use POSIX, Python 3.10+ and a fresh private directory outside Git. Use the verified resources above. Copy the two trusted Python files and optional browser check from the same approved source revision before leaving the checkout. The checks stay outside the plugin so expected answers never ship. The example assumes the builder output and verified extraction already exist under WORK.

```sh
set -eu
umask 077
cp scripts/build_plugin.py scripts/walkthrough.py tests/walkthrough_browser.cjs "$WORK/"
cd "$WORK"
PLUGIN="$WORK/extracted"
python3 -B walkthrough.py --revision "$REV" --inventory-sha256 "$HASH" \
  --output "$WORK/demo" "$PLUGIN" > first-run.json
PROOF=$(python3 -B -c 'import json; print(json.load(open("first-run.json"))["proof_sha256"])')
python3 -B walkthrough.py --revision "$REV" --inventory-sha256 "$HASH" \
  --resume "$WORK/demo" --proof-sha256 "$PROOF" "$PLUGIN" > reopened.json
```

PLUGIN must contain plugin.json and exactly the inventoried package. For an independently authorized installation use the actual installed plugin root. Repeat the resume command after reinstalling the same build, retaining the original directory and trusted digests. Do not move the workspace, write results inside demo or edit any retained file. Use only a trusted synthetic output from this harness. Keep all results private. Omit `--output` for an automatic temporary run without retained files. On error stop, preserve the original and investigate before starting in a new directory. No automatic repair or takeover occurs.

The first command verifies the tree before executing packaged code. It runs setup and recovery in separate isolated Python interpreters with empty temporary homes and no command search path to developer tools. Each uses the packaged Python operations, local files and simulated services. Setup creates a text summary, approves one skill and rejects another after the first assessment. It injects a failure before manifest publication and tests stale writers. A second workspace starts without a CV. An independent synthetic Drive readback checks success and changed bytes. Local I10 handoff moves a separate research checkpoint between temporary stores and tests the frozen sender. Neither applicant selects Drive.

Require exit zero and `fresh_process` equal to `passed`. Compare both case revisions and runs, portfolio revision, dossier revisions and proof digest. Resume verifies the retained files against the pinned proof, reopens from storage and regenerates exports in scratch space. It checks the full case proposals including history, findings and North’s page2 cursor. Dossier JSON and HTML must match byte for byte. Portfolio export dates and timestamped health revisions can change, so compare their underlying JSON fields. Keep the independently retained proof digest outside the fixture. It detects drift and does not authenticate the operator.

With an existing Playwright installation and Chrome set AOIS_CHROME to its executable. Run `node walkthrough_browser.cjs "$WORK/demo"` from the same private directory with an isolated HOME. It checks the generated offline HTML and downloads CSV into temporary browser storage. For manual inspection open portfolio.html and switch from North to South. North has one pending task and a stale assessment. South has no queued task. Independently open north.html and south.html and inspect **Evidence and dates**. The simulated one-unit map is partial in North and checked in South. The deadline has no timezone, the call has no stated funding and the grant belongs to a project. Open health.html for signed-out OpenAlex and revoked Firecrawl. Case notes have no automatic link to these independent I03 dossiers. No live collection or coverage of a real institution is demonstrated.

### Client boundaries

| Route | What this procedure can verify | Additional gate |
| --- | --- | --- |
| Local A, POSIX Python | Extracted tree or separately located installed files, synthetic save and recovery | Record actual installer, client version, discovery and fresh-chat activation separately |
| Local A, Chrome | Offline views and CSV when the browser check runs | Python alone leaves browser behavior untested |
| Local B | Untested by this procedure | Independent installation and cross-machine handoff |
| ChatGPT Work web | Untested | Pinned resources, authorized storage and fresh-session recovery |
| Dot cloud | Untested | Its own tools and permissions, both local machines off |
| Non-POSIX | Guided workspace walkthrough unsupported | Use offline viewer where tested |

A fresh interpreter cannot demonstrate conversational routing. With separate authorization run the activation prompts above, close the conversation, then ask for saved universities from a new chat without developer files or pasted history. Select North by verified ID, check the pending page and compare the independently retained revisions. Record missing tools, prompts that failed and any manual intervention. Keep this gate open until observed.

## Update, rollback and distribution

Back up user data outside the installation. Test update and rollback on a nonempty workspace. Reject unsupported schemas safely. Verify uninstall leaves private records intact and reinstall can reopen them. A user may separately request data deletion. Explain any provider revocation still needed.

At I24 record whether local or remote MCP solves a measured gap. Recheck [submission constraints](https://developers.openai.com/plugins/deploy/submission) before committing to a listing. I30 requires tested installation routes, release hashes, privacy and retention disclosures, support instructions, license and notices, a supported-client matrix and owner authorization. No distribution or automatic update is triggered by building a package.
