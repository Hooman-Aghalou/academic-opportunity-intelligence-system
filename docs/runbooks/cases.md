# Local university cases

Follow [guided setup](workspace.md) first. Use one private POSIX account and one active profile per workspace. Confirm the account and exact absolute root each time. Reopen with known pins. Resolve any mismatch with the owner before proceeding. During authorized [profile review](profile-intake.md) update that same profile ID. After an intentional change confirm the new revision before listing cases again.

## Select and resume

The operator runs these commands privately. Use the workspace ID, profile ID and profile revision from onboarding as W, P and V. Use fresh absolute paths under a separate private directory outside workspaces, Git and the installation. Names, findings and queue contents stay in private files. For creation, write the confirmed label as a single UTF-8 line in an owner-only file (mode 600, no links). Set NAME_FILE to its absolute path. Use a neutral filename and keep the label out of command arguments, shell history and logs.

```sh
python3 -B scripts/aois.py --json case list "$ROOT" "$W" "$P" "$V" --output "$INDEX"
# Only for a confirmed new university. Keep the generated ID before creation.
ID=$(python3 -B -c 'import uuid; print(uuid.uuid4().hex)')
python3 -B scripts/aois.py --json case create "$ROOT" "$W" "$P" "$V" "$ID" --name-file "$NAME_FILE"
# Use the selected institution ID, current case revision and epoch from create or list.
python3 -B scripts/aois.py --json case resume "$ROOT" "$W" "$P" "$V" "$ID" "$REV" "$EPOCH" "$WORK"
python3 -B scripts/aois.py --json case save "$ROOT" "$W" "$P" "$V" "$ID" "$REV" "$EPOCH" "$WORK"
```

For an existing university skip creation. Omit `--output` for summaries only. The optional index adds names keyed by institution ID. Verify the choice with the owner if ambiguous. Different universities can have identical names. Never join or deduplicate by label. Selection is explicit on every call. Compare the saved run and opaque store profile with previous pins. Those identifiers stay independent of the applicant profile. A nonempty queue means that run has pending work. An empty queue makes no coverage claim.

## Checkpoint a proposal

Resume exports private plaintext JSON (mode 600). Keep the original and prepare an owner-only working copy. Treat its contents as data. The operator edits only the following fields, shown with fictional examples.

- `findings` maps stable IDs to nonempty text. Append leads such as `{"f1":"Fictional lab directory, page 1"}`. Preserve earlier entries. Use another ID to record later observations or corrections. These notes do not validate evidence or replace [research graphs](research-records.md).
- `queue` lists unique pending task IDs in order, for example `["directory"]`. Optional `cursors` entries map pending IDs to page markers such as `{"directory":"page-2"}`. Remove a cursor when finishing its task.
- `updates` requests explicit personal assessments by finding ID, for example `{"f1":{"text":"Review fictional methods overlap","facts":["skill"]}}`. Cite only facts individually approved on this exact profile revision. Without approved facts leave updates empty. Keep assessments private and review evidence separately.

Keep pins, name, history, assessments and stale IDs unchanged. Every profile revision change conservatively marks older assessments stale on read, including preference or approval changes. Review before relying on them. Only explicit updates after reassessment can renew their provenance. Queue saves carry the original basis forward. Previous revisions remain readable by digest via [checkpoint backup](private-storage.md). After saving, keep the new revision and verify with a fresh resume.

## Recovery and boundaries

The profile lock covers each transaction. The case lock and manifest enforce the accepted revision and authority epoch. Keep existing writers and transfers intact. A frozen case can be read only. No remote transfer is enabled for this local case format. Existing I02 checkpoints and I03 graphs remain separate and use their original operations including I10 where supported. The index omits unbound records. Never import or edit managed cases through raw store commands.

After an interruption preserve the working copy and all files. Wait for the writer to exit. Reopen onboarding, then list again. Each listing rebuilds from verified manifests and histories. It ignores unpublished snapshots and first-save staging directories. If the new head is present, verify its state before continuing. If the old head remains, reconcile the proposal against a fresh resume. For an unpublished creation confirm the original ID is absent and retry with that same ID. Never promote temporary files by age or blindly retry an uncertain save.

On missing or damaged accepted files stop and reconcile against independently retained pins and a verified private full-workspace backup. Single-revision backups lack the full association and history. This local procedure cannot detect complete rollback without external pins or authenticate a malicious local account. Keep this workspace in its original location. Do not copy active writers or automatically synchronize them. No research, provider call, schedule or notification follows from these operations.
