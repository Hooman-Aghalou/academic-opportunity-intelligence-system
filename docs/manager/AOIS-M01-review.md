# M01 · Plan v2.2 and manager transition

16 December 2026. Compare the exact transition PR head with I07 merge `0e30e05880b083a859d14a047f90efb66657c715`. The current task covers documentation, a manual skill update, planning checks and manager setup. The plugin build is [I11.1](../tasks/AOIS-I11.1-plugin.md).

## Review

- Read [Decision 0004](../decisions/0004-aois-v2.2.md), [register](REGISTER.md) and [protocol](OPERATING_PROTOCOL.md). Confirm the manager can recover the next task and identify who authorizes assignment and merge.
- Check every I01–I31 parent and F01–F64 requirement survives. Inspect F65–F76, the ordering of I11.1–I11.7 around I08 and the I09 live boundary.
- Verify offline operation, optional Drive, separate credentials, redacted reports, rate limits, conditional MCP and public submission restrictions. Check that the CLI and existing 2.1 data contracts are unchanged.
- Run `python3 -B -m unittest discover -s tests` and `git diff --check main..HEAD`. Check relative links and scan the transition diff for private details.
- In the manager session, verify the actual checkout, revision, review findings, remaining client tests and first proposed brief. Keep the session reference and permission record private. No assignment until the owner authorizes it.

Record exact revision, outcomes, fixes, owner decision and eventual merge per the [task template](../../templates/task-record.md). This packet grants no approval.
