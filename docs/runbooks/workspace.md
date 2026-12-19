# One workspace across two computers, ChatGPT and Dot

## Choose a workspace

Ask “Set up AOIS for me” using the approved skill. In manual mode load the pinned procedure first. This offline path needs Python 3.10+, a single private POSIX account and local disk with hard links, atomic rename and file locks. Windows ACLs cannot be checked by guided setup yet. Without these capabilities, offer manual guidance and the sample viewer only. Drive is optional. [Connections](connections.md) explains shared storage and research tools. No accounts, providers, searches, reminders or alerts are activated.

## Guided local start

Confirm a new absolute path under an existing user-owned directory on private encrypted storage outside Git, the installation and sync folders. Each owner uses a separate OS account. Keep files private and back up separately. Use the following operations from the resource root. The operator supplies paths and reads the results for the user.

```sh
ROOT="$HOME/AOIS-local"
python3 -B scripts/aois.py --json onboard create "$ROOT" --no-cv
# Instead of --no-cv, use --source "$FILE" for each approved CV or summary
python3 -B scripts/aois.py --json onboard reopen "$ROOT" "$WORKSPACE" "$REV"
```

Use owner-readable regular files with absolute paths and no links. Modes 400 and 600 work in user-owned folders. For 644 use a private 700 parent. Group or public writes are unsafe. Extraction stores plaintext passages, names and hashes. Originals stay unchanged. Offer DOCX, a UTF-8 .txt summary or no CV if pdftotext is missing or PDF extraction fails. A visible reader does not prove successful extraction. No facts are approved. Offer optional interests and a private review via [intake](profile-intake.md). Always supply profile --root "$ROOT/profiles" or store --root "$ROOT/storage" before their subcommands. Keep exports elsewhere. Never infer case ownership from setup. Use [local university cases](cases.md) for saved universities and new work. Reserve raw store commands for independent checkpoints.

Use the returned workspace ID as WORKSPACE and profile revision as REV. Compare the profile ID too. In a new session confirm the account and exact root again. Use both saved pins when available. With only a confirmed root, run onboard reopen "$ROOT" for a private status check and reconcile the returned identity and current revision with the owner before proceeding. After intentional profile changes check against the new revision. A workspace ID alone also pins the selection while checking the current revision.

Creation reserves a new directory exclusively. Repeating it refuses even an empty directory. Reopen verifies the local marker, storage endpoint and sole profile history under the profile lock. It never imports legacy folders or changes the selected head. These checks assume a trusted local account and filesystem. They cannot authenticate a malicious same-account replacement or detect a complete rollback without independent pins.

On failure keep everything. Check access, 700 directories, 600 files, the original location and writer. Wait for active writers to exit, then reopen. A failure after publication can leave a usable workspace. If the marker is missing, history is incomplete or multiple profiles exist, stop and reconcile with a verified private backup. Never delete locks, reconstruct by timestamp, retry into partial state or silently switch destinations. Start elsewhere only by explicit choice.

## Existing commands

For local use, follow [private storage](private-storage.md) and [profile intake](profile-intake.md). The current setup and status commands specifically validate a Drive configuration. Local planning and the sample viewer work without it. Keep config and workflow fields at 2.1 under the v2.2 product plan.

For shared use, connect Drive separately on each supported client. Follow [Connections & Integrations](connections.md) for optional provider setup and limits. A Drive folder cannot transport authentication.

<!-- manual-only -->
The [plugin walkthrough](plugin.md) describes activation checks.

## Existing owner setup

Use the same account that owns **AOIS Private**. In the folder root locate **aois.private.json**. Match the root and all seven folder IDs against Drive. Resolve duplicates or a different signed-in account before continuing. Folder IDs are private pointers. They grant no authentication. Never paste an access token into a chat, this file or the public checkout.

On each computer open the existing AOIS checkout. Where no checkout exists, clone once.

```sh
git clone https://github.com/Hooman-Aghalou/academic-opportunity-intelligence-system.git AOIS
cd AOIS
```

On an existing checkout inspect `git status -sb`, confirm the origin, preserve any work, and update clean main with `git pull --ff-only origin main`. Confirm `git rev-parse HEAD` matches the approved revision. Download the private JSON outside the checkout. Use Python 3.10+ and a local filesystem supporting hard links.

```sh
python3 -B scripts/aois.py setup "$HOME/Downloads/aois.private.json"
python3 -B scripts/aois.py status
```

PowerShell equivalent

```powershell
py -3 -B scripts/aois.py setup "$HOME\Downloads\aois.private.json"
py -3 -B scripts/aois.py status
```

The command installs a user-only file on Unix under `$XDG_CONFIG_HOME/aois/` (default `~/.config/aois/`) or in the Windows user profile under `%APPDATA%\aois\`. Repeating setup with the same configuration is safe. A conflicting file is preserved for manual comparison. Keep a separate private backup. A new applicant must create their own private folder tree and IDs using the [defaults](../../config/defaults.json) and the structure in [the setup tests](../../tests/test_aois.py).

Authenticate Git and provider tools per device. Use connected apps for Drive and GitHub on each client, and use secure credential storage for any required API keys. Retain the zero incremental cost policy. No login sessions are bundled. This helper validates structure offline. It cannot grant permissions or perform automatic synchronization.

## Starting a new ChatGPT or Dot session

Use the following handoff, pinning the checked Git revision for the duration of a run.

> Open Hooman-Aghalou/academic-opportunity-intelligence-system on GitHub. Verify main and report its commit. Read AGENTS.md, the AOIS skill, Plan v2.2 and this runbook from that commit. If I have connected Drive, verify AOIS Private/aois.private.json, the accepted data revision and any active writer before resuming. Otherwise report which local records are available and leave shared state unchanged. Keep all monitoring, reminders and delivery disabled. Report mismatches or unavailable tools. Wait for my investigation target.

Local skills need a connected computer. For cloud-only work, provide the same files through a tested cloud-accessible route. Manually loading a skill is distinct from installation. Never depend on a previous conversation containing the files. See [Dot connections](https://learn.chatgpt.com/docs/dots/computers-and-apps) and [scheduled task limitations](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt).

<!-- /manual-only -->

## Private layout and handoff

| Folder | Contents |
|---|---|
| profiles | [Private profile versions](profile-intake.md), decisions, interests and supporting facts |
| institutions | Accepted university versions, inventory, sources, evidence and gaps |
| runs | Work queues, resumable checkpoints, budgets and source health |
| proposals | Changes pending acceptance, including conflicting offline edits |
| exports | Versioned portfolio JSON, HTML dossiers and CSV reports |
| applications | Finding-specific CV versions, messages and application progress |
| watch | Reserved for explicitly authorized future runs, initially empty |

Use a single publisher and unique immutable revision names. Record the accepted revision, writer generation, hashes, workflow SHA, profile version, gaps and next steps in a private manifest when the storage protocol lands. Use the [local checkpoint store](private-storage.md) on one machine. Follow the [I10 handoff protocol](handoff.md) with the owner for each change of writer. Never choose by filename or modification time alone. If both machines read r12 and A publishes r13, B must reconcile its proposal against r13 before publishing. Preserve the previous good version when a transfer fails.

## Reading and generating the panel

Download the HTML and open it locally. Sample records are fictional and separate from imported records. The viewer performs no network synchronization or background checks. Use **Open JSON** to replace the current view in memory. A reload returns to the embedded snapshot. **Export CSV** saves the selected university’s filtered rows. Keep all exports outside Git.

For a private offline copy containing the selected data, run the following with fresh output paths.

```sh
python3 -B scripts/aois.py panel ~/AOIS-private/portfolio-r1.json ~/AOIS-private/portfolio-r1.html
```

Use a new filename per revision. Share the verified pair between authorized devices through private exports. The full JSON inside an HTML copy is readable even when its rows are filtered. Never include a full applicant profile in this projection.

Generate an [offline portfolio from saved cases](cases.md) for the current profile. Use the following legacy format only for independent structured exports.

### Portfolio JSON example

```json
{
  "schema": "aois-panel/1",
  "revision": "sample-r1",
  "asOf": "2026-12-14",
  "universities": [{
    "name": "Example University",
    "country": "Example country",
    "coverage": "Partial",
    "gaps": "Two departments remain unchecked.",
    "findings": [{
      "id": "person-1",
      "kind": "Researcher",
      "title": "Example researcher",
      "status": "Recruitment unknown",
      "detail": "Research interests include computational imaging.",
      "url": "",
      "deadline": ""
    }]
  }]
}
```

Use strings and exactly these fields. Dates use YYYY-MM-DD. Unknown deadline or URL uses an empty string. Use stable finding IDs within each university and one of Researcher, Opportunity, Funding or History. Only mark an opportunity or funding call Open after verifying the official HTTP(S) source as of the snapshot date. The panel displays reported status, and cannot verify evidence or current availability itself. Keep precise deadlines, timezones, passages and historical details in the underlying records.
