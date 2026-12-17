# I11.2 · Shared Python operations and portable resources

## Assignment

Phase B, F66, Plan v2.2 §2. The owner accepted the offline scope of [I11.1](AOIS-I11.1-plugin.md) in [PR #11](https://github.com/Hooman-Aghalou/academic-opportunity-intelligence-system/pull/11) and assigned one Codex implementer. Start from `Hooman-Aghalou/academic-opportunity-intelligence-system` main at `ec4e22da19b7c3e35a79c77e66ed67010be0bfb1` on `aois-i11-2-python-operations`.

Give the CLI and extracted plugin a shared [offline operation interface](../runbooks/operations.md). Return structured results, redacted errors and next steps for profiles, planning, validation, storage, recovery and views. Preserve text commands, private destinations, exclusive writes, revision and ownership checks, disabled defaults and 2.1 data contracts. Retain the previous verified build for rollback. No data migration.

Use synthetic inputs only. Exclude onboarding, account connections, installation, live research, providers, MCP, distribution, scheduling, extra sessions and merges. Stop on changed authority or unexpected commits.

## Worker return and review

- Run `python3 -B -m unittest discover -s tests` and `git diff --check ec4e22da19b7c3e35a79c77e66ed67010be0bfb1 HEAD`. Repeat at the actual PR head.
- Follow the [plugin runbook](../runbooks/plugin.md) twice at the same clean revision. Compare the builds, verify the ZIP and extracted files outside Git, compare versions and data hashes, and exercise both interfaces with isolated synthetic settings. Check failures, write refusal, recovery, changed resources and privacy canaries.
- Return the review PR to main, exact head and tree, command results, digests, limitations and any unresolved findings to the manager. Record head-specific evidence with the PR and handoff.
- Independent review and owner disposition are pending. The manager coordinates review of the exact revision. Record findings, severity, fixes and retests before acceptance. No installed, cloud or second-machine readiness claim.
