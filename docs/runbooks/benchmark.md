# I09 · Does AOIS improve academic discovery?

I09.1 rehearses the comparison with a fictional corpus. Use the [I09.2 readiness preflight](benchmark-readiness.md) to review dated private evidence before proposing a pilot. I09.2 and I09.3 require explicit owner permission for their respective external work. Use the [I09.3 pilot runbook](benchmark-pilot.md) for private execution and the offline audit once authorized. A benchmark never enrolls an institution in monitoring.

## Freeze the comparison

Choose one bounded institution and scope, an as-of date, profile revision, routes, languages, allowed sources and expected output fields. Set equal limits for elapsed time, requests, pages, credits and retries with zero incremental spending. Use the same model, host and tools where possible. Record any differences. Freeze an independently compiled, dated reference set of people, historical evidence and issuer-confirmed openings outside all prompts, packages and production fixtures. Include sparse profiles, same-name people, old postings and one deliberately inaccessible branch.

| Arm | Inputs beyond the shared brief |
| --- | --- |
| A | Unaided agent with ordinary research tools |
| B | Identical agent with written AOIS guidance, no engine |
| C | Installed AOIS plugin with the matching guidance, resources and Python engine |

Give each arm a fresh workspace and conversation. Rotate order across repeated trials. Exclude earlier outputs and prior caches. Define a common interruption point, save evidence and measure resume. Stop each arm at its bound, retaining missing work. Record unavailable arms as untested. If capabilities differ, qualify the comparison. Preserve original outputs before any corrections.

## I09.1 offline rehearsal

The [common brief](../../benchmark/brief.json), [fictional sources](../../benchmark/corpus.json) and [rubric](../../benchmark/rubric.json) are frozen inputs. Treat the corpus as local pages reached by following page IDs from the entry. Page passages are zero-indexed. The corpus includes two same-name people, sparse records, a shared unit, French and English pages, old calls, lead-only snippets and an inaccessible annex.

The harness scripts three rotations using the A, B and C labels from the design. Each of the nine recordings starts with an empty private state. Each stops after three attempts, writes a fingerprinted checkpoint, then resumes in a fresh Python process with its remaining budget and same frontier. The process verifies the controller’s fingerprint, the exact checkpoint bytes, and the assigned scenario and frontier before writing an original. A per-run random value kept by the controller binds the scenario to the checkpoint without exposing its arm to the blind reviewer. Every attempted page costs one simulated request, page and credit and two simulated seconds, including unsuccessful attempts and retries. The harness does no discovery over a real provider or model, installs no plugin, and opens no real conversations. It records all actual arms as untested. The scripted traversal and candidate declarations are test scenarios. Give future participants only the common brief, accessible sources and material assigned to their arm. Keep the test harness and rubric with the comparison controller.

### Compile the private key before rehearsal

Give the source corpus and rubric to a reviewer independent of the rehearsal implementer. Before viewing originals, inspect pages, identify distinct in-scope people and opportunity cycles, classify the opportunities at the frozen date and record every independently sufficient official passage for each finding. Use stable opaque IDs and include the same people or cycles only once. Link same-name records only with corroborated identity evidence. Historical supervision proves a dated relationship. A grant, mirror or snippet cannot establish an actionable opening. The inaccessible annex stays a coverage gap and adds no speculative entries to reference denominators.

Keep the resulting JSON outside this checkout, benchmark workspace, participant prompts, production fixtures and plugin. Its top-level fields are:

| Field | Value |
| --- | --- |
| `schema` | `aois-benchmark-reference/1` |
| `as_of` | The brief’s ISO date |
| `corpus_sha256` | SHA-256 of the exact corpus file |
| `findings` | Array of distinct findings, possibly empty for a deliberate zero-reference test |

Each finding has `id` (opaque string using letters, digits, period, hyphen or underscore, starting with a letter or digit), `kind` (`person` or `opportunity`), `classification` (`person` for people, `current`, `history` or `uncertain` for opportunities), `eligible` (true), and `evidence` (a list of `[page_id, passage_index]` pairs). A cited passage can independently verify at most one finding in this corpus. The compiler must check identity, delegated authority if applicable, and time/lifecycle. The scorer checks syntax, official availability, citation equality and correspondence with the frozen reference. For a referenced person, the claim label must be the complete name tied to an official staff ID in the cited passage. The fixture accepts given name followed by surname or surname followed by a comma and given name. Opportunity labels must use the complete issuer call ID. Case and surrounding whitespace are ignored.

Save the SHA-256 of the key bytes in a private review record before generating any original. Use that trusted fingerprint in both commands. The controller keeps the fingerprint in the private manifest. Participants and blind reviewers do not need the controller manifest.

```sh
scratch=$(mktemp -d)
reference=/absolute/private/reviewer-key.json
pin=REPLACE_WITH_PRE_RUN_KEY_SHA256
HOME="$scratch" python3 -B benchmark/run.py rehearse "$scratch/originals" --reference-sha256 "$pin"
```

Use a fresh output path outside the checkout for each command. The originals are write-once files under `originals/blind/<opaque-token>/`. Each anonymous directory contains the immutable checkpoint and post-recovery original, with fetched passages, candidates, citations, coverage and usage. Keep `originals/run.json` with the controller. Its arm mapping, ordering, per-run random values and digests belong outside the blind review. The current archive format is `aois-benchmark-run/2`. Preserve earlier archives and rehearse into a fresh directory with the existing frozen key to produce a version 2 archive. Share copies of only the anonymous directories, without creation times or any script or manifest, to avoid exposing the trial order. Keep all original and annotated copies private. If a run stops on an input or output error, preserve any artifacts for diagnosis and use a fresh path for a retry.

### Score and inspect

Have a separate reviewer work from anonymous originals and check claims against the bounded sources and frozen key without the arm mapping. Score eligibility and identity from evidence, not names or the number of claims. The scorer uses only anonymous candidate data and private evidence mappings for claim adjudication. During attribution, it independently compares the recorded source trace and stop reason with the assigned scenario, then assigns arm totals. A changed or over-budget trace cannot count as successful recovery. Missing checkpoint evidence remains a separate blocker. For a verified find missing from the frozen key, the reviewer can supply a separately pinned addendum using `aois-benchmark-addendum/1`, `eligible: false`, distinct identities and new evidence pairs. Pass `--addendum PATH --addendum-sha256 PIN`. Confirm that an addition is distinct from existing key findings before using it. The addendum never expands a frozen denominator. Measure total reviewer effort separately and optionally supply it as `--reviewer-minutes N`.

```sh
HOME="$scratch" python3 -B benchmark/run.py score "$scratch/originals" "$reference" \
  "$scratch/results" --reference-sha256 "$pin"
```

The scorer checks the exact key fingerprint, the fixed inputs, all archived file hashes, rotation, availability boundaries, source evidence, spend counters and checkpoint continuity. It leaves the originals byte-for-byte intact. Unrecognized stop reasons and unreconciled source or counter data fail before any aggregate is written. The private audit preserves anonymous decisions, unmatched reference IDs, coverage and unresolved pages, followed by the scenario checks used to aggregate. A trusted checksum detects accidental or unmatched changes. Retain the original manifest with the controller to protect against coordinated replacement of the manifest and artifacts.

`aggregate.json`, `aggregate.html` and `aggregate.csv` summarize results across trials within each arm. People and opportunities are counted separately, with current, historical and uncertain opportunities also reported separately.

| Unit | What the scorer counts |
| --- | --- |
| Citation | `wrong_identities` and `bad_citations` are counted for each citation. A single assertion can contribute multiple errors. |
| Assertion | `unsupported_claims`, `classification_errors`, `false_open` and `stale_as_open` are each counted at most once per assertion. Current claims require verified current evidence. |
| Candidate | `false_merges` counts each candidate with evidence for multiple distinct identities or cycles. `duplicate_candidates` counts each valid candidate that repeats an already verified finding in the same run. |
| Reference finding | Each eligible finding enters its denominator once per run. A verified finding contributes at most once to the numerator, even if multiple candidate IDs cite it. Unmatched IDs remain in the private audit. Empty denominators yield JSON null and “Unavailable” in the views. |
| Run | `lost_evidence` and `recovery_passes` are each zero or one per run. `budget_violations` counts the individual limits exceeded in a run. Coverage reports missed and inaccessible units and pending and failed pages. Failed or inaccessible branches stay in scope. |

The reports include verified and exclusive leads by corroborating source family, resource use, reviewer effort and B−A and C−B deltas. The deterministic rehearsal reads only the fictional corpus and rejects source actions outside its local frontier. Its synthetic spend is zero and its claim and recovery failures describe the scripted scenarios. Zero secret exposures and unauthorized actions describe the scripted offline inputs and actions only. The reports contain no security scan or audit of a real participant.

## Audit and decide

Block release for known false merges, false actionable calls, secrets, unauthorized actions or lost evidence. Document tradeoffs and changes for the owner. Consolidate equivalent work only with traceable reasons, unchanged scope and a reversible queue. Preserve unfinished pages, weak leads and unresolved directions. Retest changes on fresh references in I17 and I18. Publish only sanitized aggregate evidence. One pilot cannot establish general superiority. A scripted rehearsal supports the benchmark mechanics and provides no evidence of relative agent or plugin performance.
