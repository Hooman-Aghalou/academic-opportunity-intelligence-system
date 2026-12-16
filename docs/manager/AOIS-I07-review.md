# I07 · Review packet

16 December 2026. Compare the exact head recorded on the I07 pull request with main at `8f4687168250624fad3a553a66b255c0a92f3a41`. The owner accepted the offline scope subject to verification. Separate independent review was not recorded.

Use the [offline rehearsal](../runbooks/query-planner.md), `python3 -B -m unittest discover -s tests` and `git diff --check main..HEAD`. Check the full inventory against the I04 ledger and I06 route lists. Verify independent people and opportunity work, traceable terms, historical passes without a date cutoff and no network traffic. Check that the budget limits only the preview. Exercise stale inputs, cursor cycles, failure recovery, empty pages and exhaustion. Confirm profile references stay private.

Local self-tests use fictional data. During development a retry could rejoin the current batch too early. Retries now join only the next preview. Two supplied topics for one concept could collide when affiliation was missing. Held tasks now preserve the individual review values. Both cases have regression tests.

This work provides local planning and replay. No provider, cost, identity, translation, cross-client handoff or live coverage claim follows. Only the offline Norway source pack is wired. The owner has kept searches on hold. I08 covers dossier rendering and the panel.

## Closure · 16 December 2026

[PR #9](https://github.com/Hooman-Aghalou/academic-opportunity-intelligence-system/pull/9) merged at `0e30e05880b083a859d14a047f90efb66657c715` after verification of head `41b91c8b775a38acbb11eae2825b34e9ec73cd23`. All 94 offline tests and the diff check passed. A fictional plan produced 8,155 tasks, including 60 held mappings, and zero provider requests. The local merge tree matched the tested head. No live gate passed.
