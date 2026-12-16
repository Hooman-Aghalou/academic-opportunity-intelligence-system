# I06 · Review packet

15 December 2026. The owner accepted I05 at 132179d0a78109c6239b5c23f7fc510d810b0418 and PR #6 merged at fb9d9c330ccb79c6fa86da5ad4f31afc14ed51a9. Review the exact I06 pull request head against that merge. Independent review is pending.

Follow the [offline runbook](../runbooks/source-registry.md). Run `python3 -B -m unittest discover -s tests`, `git diff --check main..HEAD` and `python3 -B scripts/aois.py sources --offline --country no`. Verify that blank output has no target or access claims, all 60 source/language rows remain unresolved and no requests occur. Check role coverage against Plan §6 and the charter, mirror lineage, HR delegation, missing periods, retry history, version mismatch, zero-cost evidence, unknown quotas and private-only output.

During validation the visiting route contained a repeated group source. The validator rejected the duplicate. The entry was corrected and the regression case is covered. Tests use fictional observations only.

The owner deferred searches. Country leads, terminology, current source access and free provider conditions remain unverified. External validation of the I06 acceptance gate is pending separate authorization. No automatic checks or spending. I07 can develop offline against these definitions while live access remains blocked.

## Owner disposition · 16 December 2026

The owner accepted the offline changes. PR #7 merged at 68863e0b27faf82dd21399a722dc47db136e38ef and PR #8 at 03f73ce60a13fd1f65e502094afbbb901d6e9586. The follow-up expands field and route terms and adds an optional private preferences brief. Review the exact follow-up commit against that second merge. Check backwards compatibility, independent whole-field expansion, regional isolation, role terminology, approval boundaries, HTML escaping and no network activity. Local checks used the offline test suite. Independent review and live source verification remain outstanding.
