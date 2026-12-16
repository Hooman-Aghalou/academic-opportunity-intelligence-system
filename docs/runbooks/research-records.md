# AOIS-I03 · Research records

The private format is `aois-research/1`. Its top-level fields are schema and records. The latter is a dictionary keyed by stable case-local IDs. Each record has a kind and exactly the fields defined in [FIELDS](../../scripts/records.py). References use IDs, never display names. An ID is an ASCII letter or digit followed by up to 127 letters, digits, dots, underscores or hyphens.

Try the [fictional graph](../../tests/fixtures/research-example.json) without modifying the bundled resources. Use a fresh private filename.

```sh
python3 -B scripts/aois.py store init
cp -n tests/fixtures/research-example.json ~/AOIS-private/example-i03.json
python3 -B scripts/aois.py validate ~/AOIS-private/example-i03.json
```

For a disposable rehearsal choose an isolated test root and follow [the storage runbook](private-storage.md). Pass the private example file to store new. Modifying the queued work and saving with the expected revision should succeed. Changing a person reference to a nonexistent ID must leave the head unchanged.

## Serialization map

All fields in the executable contract are required. The prefix ? permits explicit JSON null, * permits an empty list and + requires at least one entry. Alternatives separated by a vertical bar are enumerations. Other record kinds denote typed references. Date fields use YYYY-MM-DD. Unknown amounts and dates stay null. Amounts are decimal strings in the original currency. Never convert a missing amount to zero.

| Records | What the graph preserves |
|---|---|
| run | One investigation, institution, profile and version, workflow, scope, as-of date and remaining work |
| institution, unit | One university and a hierarchy of academic units without parent loops |
| person, role | Separate people, even with identical names, and dated affiliations |
| output, project, grant, funding | Authorship, investigators, project support and financial terms. A project grant never automatically funds a position. |
| programme, cycle, opportunity | The programme, specific intake, rolling and recurring flags, opportunity route, contacts and known funding |
| source, observation, evidence | Authority and lineage, original and resolved links, retrieval dates, language, reading depth, passages, locations and subjects |
| claim | A typed statement with subject, value, route, time, verification, confidence, supporting and refuting evidence |
| history | Dated events such as prior recruitment, supervision or reopening |
| coverage | Per-unit progress, pagination and gaps |
| identity | Dated link or separation decisions, external ID mappings and explicit undo records |

Record identifiers live inside the research state. The I02 envelope separately identifies a storage case and its revisions. Keep the research run, university, profile and profile version stable within a case. Use a separate case for a changed profile until profile migration is implemented. Ordinary saves preserve existing IDs, kinds, observations, sources, evidence, historical events and identity decisions. Add another observation or an undo decision rather than modifying the original. A verified restore can return to an earlier revision within the same research context.

## Interpretation and boundaries

Use the opening predicate only for an opportunity. Availability refers to a person or unit and records the relevant route and date. The exact wording stays in the cited passage. Record separate deadline claims for different processes, with the original date and timezone when known. Eligibility, support and general facts have their own predicates. Unknown claims have a null value. A disputed claim needs a refutation. Only verified claims with adequate current evidence are candidates for action. A verified opening requires a full issuer or delegated source. An expired intake cannot be marked open.

Validation checks structure and declared provenance. It cannot determine whether a passage is true, the issuer is genuine, the source is still current, or a proposed identity decision is correct. Review these independently. Decisions never physically merge people. This version does not reconcile conflicting claims across observations, determine completeness, rank candidates, or generate application materials.

Use private paths for all real data. Store new, save, read, backup and restore validate research states. The records field and aois-research schema prefix are reserved. Other generic I02 states remain supported. No raw graph is accepted as a panel projection. Never publish an export or a private backup. The public example is synthetic.
