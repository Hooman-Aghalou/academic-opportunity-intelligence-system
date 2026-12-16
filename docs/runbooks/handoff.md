# I10 · Private handoff via Google Drive

Move one research case between **two distinct persistent AOIS roots** on the same approved commit. Keep a single active writer. Check the latest ownership with the owner before accepting any transfer. The CLI works offline. Transfer files through the authorized Drive connector or private uploads and original downloads. Do not copy the live store or the endpoint identifier file. Older clients do not enforce freezing.

The bundle holds the entire accepted parent chain including past observations, exclusions, corrections, gaps, uncertain researchers and queued work. It also includes transferred attachments, versions, endpoint IDs, transfer history and a one-time commitment. It covers the chosen case only. Unaccepted drafts, other case folders and attachments never explicitly supplied are outside that chain. A prior single-snapshot recovery cannot recover history missing from its store. Bundles are plaintext and must fit in memory.

## 1. Prepare

Compare the approved source SHA on both clients using the package build record or the manual revision. On the destination run `python3 -B scripts/aois.py handoff endpoint` and provide the resulting ID privately to the source as TO. Select the root through AOIS_PRIVATE_ROOT or the handoff --root option. Keep it stable. On the source obtain the institution ID from the [checkpoint](private-storage.md) and its current revision from status. Shell variables below represent those exact values. Use fresh private paths outside Git for every output.

```sh
python3 -B scripts/aois.py handoff status "$ID"
python3 -B scripts/aois.py handoff prepare "$BUNDLE" --key "$ID" --expected "$REV" --to "$TO"
```

Record the printed SHA-256 as HASH. Include each reviewed private JSON, HTML or CSV artifact with a separate --attach option. Never attach credentials, raw configuration or unrelated profiles. Artifact hashes cover the name and original bytes. To record resource versions and usage pass --metadata with a private JSON file containing field_version, country_version, policy_version, budget and health. Versions are strings, policy_version is "2.1", and budget and health are objects. Unknown values other than policy_version may be null. Metadata is inherited on subsequent transfers unless replaced. Preserve earlier bundles and attach prior usage logs when needed.

## 2. Verify original bytes before freezing

Using the private configuration verify the owner's Drive root, the runs child ID and owner-only permissions. Create a fresh private transfer folder inside runs. Upload the bundle as application/json with no conversion. Record the exact file reference privately. Download the original to a separate private location on both clients. Use raw downloads if JSON revision text reading fails. Check the digest received independently from the sender. Never choose by name or modification date alone.

```sh
python3 -B scripts/aois.py handoff verify "$DOWNLOADED" --sha256 "$HASH"
python3 -B scripts/aois.py handoff extract "$DOWNLOADED" --sha256 "$HASH" --output "$FRESH_DIRECTORY"
```

Extraction is optional. It creates a review copy of state.json plus hash-named artifacts. Inspect evidence and queue continuity, account, profile, workflow and target endpoint before proceeding. Treat HTML and all external content as untrusted. If verification fails or the receiving client cannot persist state, stop here. The original owner can continue.

## 3. Release and accept

Only after a successful readback and target confirmation, run this on the source.

```sh
python3 -B scripts/aois.py handoff release "$DOWNLOADED" --sha256 "$HASH" --receipt "$RECEIPT"
```

This checks the base again, freezes source writes under the same lock as save and restore, then returns the receipt digest. Record it as PROOF. If receipt creation fails after freezing, retry release with the identical bundle and a new receipt path. Never remove the source's private release file or change its manifest. Upload the receipt to the same restricted folder as a separate original JSON file. Download it on the target. Confirm the sender is frozen and communicate both hashes privately.

On the designated recipient set EXPECTED to new for a first import, otherwise the recipient's own last frozen head. Then run

```sh
python3 -B scripts/aois.py handoff accept "$DOWNLOADED" --sha256 "$HASH" --receipt "$RECEIVED_RECEIPT" --receipt-sha "$PROOF" --expected "$EXPECTED"
python3 -B scripts/aois.py handoff status "$ID"
```

The receipt reveals the precommitted random value. It is not a digital signature. Trust the approved source and verify the current epoch separately. Accept checks the addressed endpoint, compatible versions, lineage, hashes, expected local head and receipt before publishing the new manifest. Retry an interrupted import with identical files. Use the same procedure with roles reversed to return. A stale base or competing local authority requires reconciliation, never a timeout takeover. Recovery from lost endpoints requires owner review, confirmed writer shutdown and verified backups.

## Fresh cloud session test

With both local computers offline, start a new Work or Dot cloud session. Load the same verified package or pinned manual resources and retrieve the original bundle from the confirmed private Drive folder with the expected digest. Run verify and extract in a new private directory. Compare every revision, queue, coverage cursor, profile version and attachment to the recorded baseline. Record the client, commit, UTC and evidence privately. A temporary cloud session may review or prepare proposals only. Do not release to it. Only a proven durable unique endpoint may take ownership. Drive cannot enforce a distributed lock or prevent an administrator from cloning a store. No scheduled tasks are needed.
