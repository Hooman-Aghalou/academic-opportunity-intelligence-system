# AOIS-I01 · Implementation review packet

15 December 2026 · Codex implementation · Independent review pending

Base main `b1365befc4e7ca2fa7acead9f114c07768dbaaac`. Review the exact published head identified by the pull request. Compare against this base. Reviewers should record the SHA they inspected and any required changes.

## Delivered

- Offline doctor with external, immutable reports and a per-operation matrix for the two local and two cloud clients.
- Pinned synthetic r1 and r2 transfer files, SHA-256 verifier, recovery rehearsal, CLI tests and optional browser checks.
- [Client and Drive protocol](../runbooks/tool-readiness.md) and [sanitized template](../../templates/capability-matrix.md). Provider and client observations remain private. The CLI never invokes external services.

## Reproduction

Run from the task checkout. Use a fresh private location outside Git.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/aois.py doctor --offline --surface local-a --private-root ~/AOIS-private/readiness
python3 -B scripts/aois.py verify-probe ~/AOIS-private/downloaded
node tests/readiness_browser.cjs
git diff --check b1365befc4e7ca2fa7acead9f114c07768dbaaac HEAD
```

The verify command needs the three downloaded synthetic files from the runbook. The optional browser test needs Playwright and a browser. The public test results cover 19 passing offline tests and one passing browser rehearsal, including invalid links, literal markup, formula-safe CSV, empty data, Unicode and narrow-screen layout. A synthetic Drive round trip and r1 recovery used raw file downloads. The revision text reader rejected application/json, so prefer comparing raw bytes. Do not copy private observations, authentication details, machine paths or folder references into the review.

## Open checks and boundaries

Local A cannot certify local B, Work web or Dot cloud. Require fresh-session evidence for instruction and skill activation, Drive restore, cloud-only operation and any metered account route before relying on them. Browser discovery on PATH is advisory. Local backup tests use one disk. No claim of off-disk recovery, automatic synchronization, uninterrupted scheduling or production readiness.

No research, CV processing, account provisioning, provider installation, paid call, scheduled task or outreach is part of this change. After independent review and owner acceptance of the local gate, I02 adds private revision manifests, atomic checkpoint writes, writer locking and restore tests. No I02 implementation is included.
