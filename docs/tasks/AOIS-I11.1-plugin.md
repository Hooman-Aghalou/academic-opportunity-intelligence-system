# I11.1 · First private AOIS plugin package

**Assigned after M01 acceptance.** Base `761204c939986428b96904907eba900d3201b7a7` on main. One Codex implementer on `aois-i11-1-private-plugin`. Return a review PR to main and stop before merge. Installation is outside this assignment. Covers F42, F43, F51 and F65. I11.2 handles deeper Python interface changes. I11.7 covers the integrated two-university experience.

## User outcome

An authorized tester can install AOIS from a private local source, start a fresh chat outside the repository and invoke the packaged skill. It identifies the build, shows available offline capabilities and opens the fictional sample without borrowing the developer checkout.

## Implementation boundary

1. Follow the [plugin lifecycle](../runbooks/plugin.md). Add a standard-library build command with an explicit destination outside the checkout. Use a fresh directory. Reject dirty or unpinned sources, existing output, escaping paths and symlinks. Emit a versioned plugin directory, reproducible ZIP, source SHA and per-resource verification report.
2. Generate a root `plugin.json` with stable name `aois` and portable `skills/aois/` from the single authored skill. Stage runtime dependencies relative to that skill. Include the offline panel and the synthetic fixtures needed by existing diagnostics. Keep developer governance out of runtime instructions. Resolve every bundled reference locally or clearly mark external documentation optional. No stale absolute paths, requirement for Git at runtime or duplicate hand-maintained skill.
3. Generate an isolated test marketplace with a relative source path. Do not alter the user's marketplace, login, plugin settings or installed components without permission. Keep the existing manual procedure usable.
4. Test direct, indirect, follow-up, unrelated and unsupported requests in a clean session on a supported test host. Identify missing Python or optional document tools and provide an actionable fallback. Record actual activation separately from build validation. If no installation route is available, mark activation blocked and return the evidence.

## Review checklist

- Build twice from the same commit and compare hashes. Extract elsewhere and verify every file. Run the existing CLI source check there. Corrupt one asset and remove another to prove detection.
- Demonstrate that private paths, credentials, local settings, answer lists and workspace contents cannot enter the artifact. Verify existing CLI, configuration and handoff tests still pass.
- Return the exact branch, base, head, PR, commands, artifact hashes, client results and limitations. Request independent review and stop before merge.
- No live research, account connections, new providers, hosted services, MCP registration, public submission, schedules or user data. Do not begin I11.2.
