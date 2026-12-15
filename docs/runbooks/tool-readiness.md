# AOIS-I01 · Readiness runbook

Use synthetic files only. Nothing here enrolls a target, starts a watch, needs a CV, runs an Actor or requests new accounts. A successful local diagnostic qualifies that machine for local development. Web execution, transfer, recovery and monitoring have distinct tests.

## 1. Local diagnostic

Check the remote and working tree. Record the full commit from `git rev-parse HEAD`. A dirty checkout may differ from that revision. Finish or isolate edits before comparing clients. Follow [workspace setup](workspace.md) and keep all personal files outside Git.

Ubuntu or macOS shell on local A

```sh
python3 -B scripts/aois.py doctor --offline --surface local-a --private-root "$HOME/AOIS-private/readiness"
```

PowerShell example on local B

```powershell
py -3 -B scripts/aois.py doctor --offline --surface local-b --private-root "$HOME\AOIS-private\readiness"
```

Choose the label by computer, independent of OS. Requires Python 3.10+, Git and a private filesystem supporting hard links. If Python cannot start, record the runtime as blocked using the manual matrix. Never label this CLI as a cloud run.

Each invocation creates a unique i01-… directory beneath the selected private root. It stores report.json plus synthetic files. It checks Python, the local Git HEAD, AGENTS.md and skill resource content, private configuration, exclusive creation, duplicate refusal, two damaged copies, recovery from intact r1 after r2, safe panel generation and browser names on PATH. It reads no remote service and launches no browser. The report records observed operations and leaves other clients untested. Exit 0 means the required local checks passed. Browser discovery is advisory. Exit 1 indicates an unmet required check or setup failure. If no report appears, inspect directory permissions and configuration, and retry with a new run. Never edit a previous report.

## 2. Client discovery and panel

Run separately on each computer and cloud client. Capture UTC, operator, the exact commit, client/version or unknown, and proof for each operation. In a **fresh** session before opening files manually, inspect loaded instructions and the skill list for AOIS. A file on disk proves readability only. Next explicitly load AGENTS.md, .agents/skills/aois/SKILL.md, the plan and the workspace runbook at that commit. Confirm the manual scope, disabled scheduling and private transfer rules. Record manual loading separately. A blind inference from an agent’s wording is insufficient for a pass on automatic loading.

Open panel/index.html in an offline browser. Import the [r1 JSON](../../tests/fixtures/readiness/aois-i01-r1.json), check one fictional researcher and search for نمونه. Import [r2](../../tests/fixtures/readiness/aois-i01-r2.json) and expect an empty portfolio. In a disposable r1 copy, place literal HTML in the title and check it displays as text. Change the URL to a non-HTTP scheme and expect a rejected import with the previous view intact. Check narrow width and CSV formula handling.

Optional repeatable check with existing Playwright and Chromium available to Node

```sh
node tests/readiness_browser.cjs
```

Set AOIS_CHROME to an installed Chrome executable if needed. No package installation is necessary for the doctor or manual checks.

## 3. Cloud transfer and recovery

Repeat independently in ChatGPT Work web and Dot cloud. Do not depend on connected desktops, prior chat uploads or local-only tools. The repositories, cloud runtime and connectors may have different permissions. Only run this nonpersonal probe in the owner’s private test area.

1. With both computers offline, start a cloud-only session. Resolve the same repository and commit. Verify the execution location. Confirm private root and each of the seven child pointers, ownership and absence of unexpected sharing. If ambiguous, stop before upload.
2. Use the three files from [the fixture directory](../../tests/fixtures/readiness) at that commit. The [manifest](../../tests/fixtures/readiness/SHA256SUMS) is authoritative. Record which revision supplied the manifest. Use unmodified UTF-8 bytes with LF endings.
3. Create a unique private test folder beneath runs. Upload r1 JSON and HTML, then r2 JSON as separate ordinary files. Verify parent, access and MIME types application/json and text/html. No cloud document conversion. Preserve original names. Do not write to accepted investigations.
4. Download the three original files to fresh storage. Use the raw download route if the revision text reader rejects JSON. Hash the downloaded bytes, with no text decoding or newline normalization. Never paste signed URLs into chat or logs. With the checkout available, use `python3 scripts/aois.py verify-probe PRIVATE_DOWNLOAD_DIRECTORY`. Otherwise use SHA-256 in the current runtime and compare each digest directly with the pinned manifest.
5. In a **new chat** give only the commit and the private probe folder reference. Keep both computers off. Locate r2 and recover the original r1 pair from Drive. Save as new files with distinct names, redownload and verify them against the r1 hashes. Never regenerate the restored content from Git. Check that r2 is unchanged. Record the new chat separately.
6. In a disposable copy remove one byte or one file. Require a mismatch and retain the intact original. A missing connector, blocked download, unavailable hashing runtime or need for a local relay leaves the relevant operation blocked. A matching file size alone cannot establish recovery.

### Handoff prompt for a fresh cloud session

> Run only AOIS-I01 for this cloud client. Record the client and UTC time. Read Hooman-Aghalou/academic-opportunity-intelligence-system at the exact supplied commit and follow docs/runbooks/tool-readiness.md. Test synthetic files only. Use private Drive, no connected computer, no account changes, no schedules, no messages and no paid tools. Return the operation matrix privately. For a resume test use the supplied private folder and retrieve the original bytes from Drive.

## 4. Additional connection checks

Check native search and fetch on a public reference. Record permission, account and free limits separately. With explicit approval, use at most three nonpersonal OpenAlex requests. A keyless singleton response proves public connectivity only. For Firecrawl, inspect balance metadata first. Without verified free coverage, skip retrieval. Otherwise at most one known public page. Apify metadata only. Inspect the scheduler list without creating any task. Never include secret values or auth URLs in evidence.

## 5. Private result format

Use one row per operation per client, following the [matrix template](../../templates/capability-matrix.md). Keep a separate dated observation file alongside the immutable report for manual and connector checks. Recheck after a client, authorization, workflow or storage change. Share only synthetic or sanitized evidence in Git.
