# Private plugin lifecycle

This describes planned acceptance checks. The current [manual procedure](../../.agents/skills/aois/SKILL.md) and CLI remain available while packaging is developed.

## Package and activate

1. Build from a pinned, clean source revision following the [OpenAI package guide](https://developers.openai.com/plugins/build/plugins). Produce a portable root manifest, a skills directory and an isolated local marketplace pointing to the generated package. Keep derived files outside Git. Only one authored AOIS skill tree is maintained.
2. Package an explicit allowlist of public runtime resources. Keep scripts, config, panel, synthetic readiness fixtures and required instructions in a consistent layout. Resolve installed paths relative to the installed skill. Include the commit and a digest inventory. Exclude workspaces, credentials, developer settings, test answers and Git metadata.
3. Check archive paths, absence of symlinks, missing references, version stamps, hashes and deterministic ordering. Verify clean builds agree. Require corrupted or incomplete packages to fail with a useful diagnostic.
4. With installation permission, use the local marketplace on a supported test client. Start a fresh conversation outside the repository. Follow the [activation tests](https://developers.openai.com/plugins/deploy/connect-chatgpt). Record actual plugin selection and resource use. Distinguish a valid ZIP, installed plugin, manual skill and successful workflow.
5. Check natural requests such as “Set up AOIS locally”, “Where are my saved universities?” and “Continue that investigation”. An unrelated writing request should leave the skill idle. An unsupported request for a recurring check must leave scheduling off. Test follow-ups with ambiguous universities and no saved profile.

## Walkthrough for I11.7

Start with a clean user. Decline Drive, create one fictional profile and approve selected claims. Exercise a no-CV path too. Use simulated [connections](connections.md), a fictional scope and two isolated fictional universities. Keep one case interrupted on a pending page. Save a separate complete sample, render each dossier and the portfolio, then close the conversation.

In a fresh session reopen without transcripts, repository access or manual JSON changes. Compare accepted revisions, pending page, event history, findings and exports. Verify the dashboard can switch universities and show source evidence, funding, deadline uncertainty and service gaps. Test disconnected and revoked providers, an interrupted save, a profile revision, a stale writer and another user. Preserve earlier records and prohibit cross-user leakage.

Rehearse optional Drive transport with fixtures. Only report actual Drive connectivity after authorized byte-for-byte verification on the specific clients. Record package, build revision, host/version, permissions, storage route, evidence and limitations in the [capability matrix](../../templates/capability-matrix.md). The [Dot connection guide](https://learn.chatgpt.com/docs/dots/computers-and-apps) explains why desktop-only dependencies need separate cloud testing.

## Update, rollback and distribution

Back up user data outside the installation. Test update and rollback on a nonempty workspace. Reject unsupported schemas safely. Verify uninstall leaves private records intact and reinstall can reopen them. A user may separately request data deletion. Explain any provider revocation still needed.

At I24 record whether local or remote MCP solves a measured gap. Recheck [submission constraints](https://developers.openai.com/plugins/deploy/submission) before committing to a listing. I30 requires tested installation routes, release hashes, privacy and retention disclosures, support instructions, license and notices, a supported-client matrix and owner authorization. No distribution or automatic update is triggered by building a package.
