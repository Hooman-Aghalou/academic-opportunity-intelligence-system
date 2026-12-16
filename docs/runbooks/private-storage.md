# AOIS-I02 · Local checkpoint storage

This is an offline store for private JSON objects. Use synthetic records until the record contracts and intake workflow are ready. Each new case represents one university, one profile and one investigation. Reuse its institution ID to resume. The caller must avoid opening a duplicate case for the same university. Research identity resolution is future work.

## Configure each computer

Python 3.10+ and a local filesystem with hard links, atomic rename and OS locks are required. The default root is ~/AOIS-private/storage. Override it per computer with the AOIS_PRIVATE_ROOT environment variable, or pass `store --root PATH` before the operation. The environment value is local and independent of the portable Drive configuration. Use a private, encrypted disk or volume. Keep the root outside Git and synchronized folders. On Windows restrict the folder ACL to your user. On POSIX, the store requires owner-only directory permissions.

## Save and resume

Run from the AOIS resource root. The following shell example uses fictional data. Keep the institution ID and full 64-character revision returned by each write in your private notes. Replace the sample variable values with those exact strings. Use new filenames for each export.

```sh
python3 -B scripts/aois.py store init
cp tests/fixtures/readiness/aois-i01-r1.json ~/AOIS-private/example.json
python3 -B scripts/aois.py store new ~/AOIS-private/example.json
ID=replace_with_institution_id
REV=replace_with_first_revision
python3 -B scripts/aois.py store status "$ID"
python3 -B scripts/aois.py store export "$ID" ~/AOIS-private/resumed.json
```

Edit the exported JSON privately, preserving the original revision on which the edit was based. Save the whole object.

```sh
python3 -B scripts/aois.py store save "$ID" ~/AOIS-private/resumed.json --expected "$REV"
```

If stale, keep your proposal, export the latest version separately and reconcile before retrying. Never substitute a newer hash blindly. A busy writer must finish or exit. The OS releases the per-institution lock on exit. Never delete writer.lock or take over based on its age. The lock covers each write transaction. Revision checks protect the interval between reading and saving.

## Backup and recovery

Set BACKUP to a new file on a separate private, encrypted volume outside the store. Retain the expected digest independently. The backup is a single self-contained revision with provenance. Back up each revision you need. The file is plaintext and the checksum detects corruption, not malicious substitution of both file and recorded digest.

```sh
python3 -B scripts/aois.py store backup "$ID" "$BACKUP" --revision "$REV"
python3 -B scripts/aois.py store --root ~/AOIS-private/recovery restore "$ID" "$BACKUP" --revision "$REV" --expected new
```

A restore into a fresh recovery root uses the original institution, profile and run IDs and creates a new revision linked to the backup. Verify with status and export before designating any recovered copy as the writer. Keep the old writer frozen. To restore an older backup to a healthy active case use the current revision as the expected value.

```sh
python3 -B scripts/aois.py store restore "$ID" "$BACKUP" --revision "$REV" --expected "$CURRENT"
```

The previous active revision remains intact. A wrong digest, wrong institution, profile conflict or stale base blocks the restore. If the current manifest or snapshot is damaged, preserve it and restore a verified backup to a fresh root. An intact known older revision can still be exported with backup and its recorded digest.

## Failure model

Each save writes an exclusive, content-addressed file and verifies it before replacing manifest.json atomically. The manifest selects the only accepted head. Interrupted writes can leave unreferenced files. Never infer the latest revision from file times. A failure after replacement may leave the new revision active. Check status before retrying. POSIX directory sync follows publication. Other platforms require their own crash-recovery tests.

Local locks do not coordinate multiple computers. Do not copy a live store into Drive, use a network mount or promote a recovery rehearsal automatically. Use the [I10 handoff protocol](handoff.md) to move a case with its history. A backup restored to an empty root is a recovery copy and must never be used to bypass a frozen writer. No schedule, cloud write or new investigation is triggered by these commands.
