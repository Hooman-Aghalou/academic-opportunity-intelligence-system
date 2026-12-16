# I07 · Review packet

16 December 2026. Compare the exact head recorded on the I07 pull request with main at `8f4687168250624fad3a553a66b255c0a92f3a41`. Owner acceptance and independent review are pending.

Use the [offline rehearsal](../runbooks/query-planner.md), `python3 -B -m unittest discover -s tests` and `git diff --check main..HEAD`. Check the full inventory against the I04 ledger and I06 route lists. Verify independent people and opportunity work, traceable terms, historical passes without a date cutoff and no network traffic. Check that the budget limits only the preview. Exercise stale inputs, cursor cycles, failure recovery, empty pages and exhaustion. Confirm profile references stay private.

Local self-tests use fictional data. During development a retry could rejoin the current batch too early. Retries now join only the next preview. Two supplied topics for one concept could collide when affiliation was missing. Held tasks now preserve the individual review values. Both cases have regression tests.

This work provides local planning and replay. No provider, cost, identity, translation, cross-client handoff or live coverage claim follows. Only the offline Norway source pack is wired. The owner has kept searches on hold. I08 covers dossier rendering and the panel.
