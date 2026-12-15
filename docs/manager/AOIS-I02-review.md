# AOIS-I02 · Local storage review

15 December 2026. The owner accepted I01 and authorized merging PR #2 at fc3c4a5036766ecd9487a831b1544abb2243895e. Base main is f4ca9703e9d1d62d03880c2e43d0b57715524f65. Review the exact I02 pull request head independently. Codex self-checks do not establish independent approval.

## Scope and evidence

- Local CLI and per-device root, case/profile/run IDs, immutable SHA-256 snapshots, atomic manifest, process locking, expected revisions, backup and recovery. See the [runbook](../runbooks/private-storage.md).
- Run `python3 -B -m unittest discover -s tests -v` and `git diff --check f4ca9703e9d1d62d03880c2e43d0b57715524f65 HEAD`. Inspect the diff for private files. Exercise new, export, backup and restore with the synthetic I01 fixture.
- Local Linux tests cover stale and concurrent writes, old lock timestamps, interrupted publication, tampering, malformed and missing manifests, unsafe paths and restoration into both healthy and empty stores. A synthetic backup was uploaded privately, downloaded as original bytes, SHA-256 verified and restored in a fresh root. The exported JSON matched the original.
- Open checks include Windows locking and filesystem behavior, second computer, cloud-only sessions, and power-loss tests on each filesystem. No live CV or academic data. No automatic transfer or scheduler. Backups depend on user-provided encrypted storage for confidentiality.

Next after owner review is I03 for research and evidence contracts. Shared ownership transfer remains I10.
