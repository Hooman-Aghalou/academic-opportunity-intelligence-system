# I06 · Review packet

15 December 2026. The owner accepted I05 at 132179d0a78109c6239b5c23f7fc510d810b0418 and PR #6 merged at fb9d9c330ccb79c6fa86da5ad4f31afc14ed51a9. Review the exact I06 pull request head against that merge. Independent review is pending.

Follow the [offline runbook](../runbooks/source-registry.md). Run `python3 -B -m unittest discover -s tests`, `git diff --check main..HEAD` and `python3 -B scripts/aois.py sources --offline --country no`. Verify that blank output has no target or access claims, all 60 source/language rows remain unresolved and no requests occur. Check role coverage against Plan §6 and the charter, mirror lineage, HR delegation, missing periods, retry history, version mismatch, zero-cost evidence, unknown quotas and private-only output.

During validation the visiting route contained a repeated group source. The validator rejected the duplicate. The entry was corrected and the regression case is covered. Tests use fictional observations only.

The owner deferred searches. Country leads, terminology, current source access and free provider conditions remain unverified. External validation of the I06 acceptance gate is pending separate authorization. No automatic checks or spending. I07 can develop offline against these definitions while live access remains blocked.
