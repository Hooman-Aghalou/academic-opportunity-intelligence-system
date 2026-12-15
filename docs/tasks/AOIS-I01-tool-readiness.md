# AOIS-I01 · Tool and runtime readiness

**Issued 15 December 2026.** See the [review packet](../manager/AOIS-I01-review.md) and [runbook](../runbooks/tool-readiness.md). Repository [Hooman-Aghalou/academic-opportunity-intelligence-system](https://github.com/Hooman-Aghalou/academic-opportunity-intelligence-system). Inspect current main with Plan v2.1, the manual AOIS skill, private setup command and portfolio viewer. Record the exact base SHA and preserve local changes. Read AGENTS.md, README, the plan, roadmap, protocol and workspace runbook.

## Scope

Extend the existing Python CLI with an offline diagnostic, synthetic test fixtures, a repeatable web protocol and a sanitized capability matrix. Maintain one source of configuration and one skill. Use a bounded task branch such as `aois/i01-tool-readiness`. No production research, real CV ingestion, scheduler, reminders, billing, account changes, new providers, outreach or submission.

## Acceptance

- Record separate rows for local A, local B, ChatGPT Work web and Dot cloud. Record UTC time, actual version where known, operator, exact workflow revision, operation, status, evidence, limitation and next action. Use passed, failed, blocked, not-tested or not-applicable. A client on one machine cannot certify another.
- Verify direct AGENTS and skill resource discovery separately from explicit manual loading. Check repository read, private config validity, root access, search and browser availability. Never expose credentials, paths or private Drive identifiers in public artifacts.
- Offline mode must make zero network calls. Cover external paths, symlink escape, malformed config, missing runtime, redaction, immutable writes, corruption and restoration with nonpersonal samples. Keep actual diagnostics private.
- Test cloud saving of synthetic JSON and HTML without file conversion, reload and verify content hashes, resume in a fresh chat, restore an older revision and test failure behavior. Verify both local machines can be off for the cloud test. Test the portfolio with valid, empty and hostile inputs. Record missing permissions accurately.
- Inspect scheduling availability only. No live or test schedule. Optional approved read-only probes may use up to three nonpersonal OpenAlex requests and one known public Firecrawl page within proven free allowances. No Apify Actor run. Unknown costs stop the probe.
- Run the offline suite, diff and privacy checks. Document exact commands, skips, SHA and limitations. Return a sanitized review packet and local-only private report location. Submit changes for review under the operating protocol. Stop after I01.

A green local test allows local development to continue. Claim cross-device readiness only after the actual remote checks succeed.
