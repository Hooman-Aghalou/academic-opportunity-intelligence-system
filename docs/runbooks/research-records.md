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

## Open a university or researcher dossier

For an authorized private review, confirm the owner, exact case and accepted research file. This operation reads a standalone graph. It does not select the latest checkpoint or join [local case notes](cases.md). Keep the accepted research revision and its storage pins separately. Never use a name or a matching ID across files to infer identity.

On POSIX, use absolute paths in an existing owner-only directory (mode 700) outside Git, the installation, managed stores and workspaces. Use a regular single-link input file owned by you (mode 600), fresh .json and .html outputs and no symlinks. For a synthetic rehearsal set GRAPH to a private copy of the bundled example above, with mode 600. Set JSON and HTML to fresh paths in that private directory.

```sh
python3 -B scripts/aois.py --json dossier "$GRAPH" "$JSON"
python3 -B scripts/aois.py --json panel "$JSON" "$HTML"
```

The first command validates the entire graph, then exports one university and its directory. The second embeds that projection. Open the HTML offline in a recent browser with Web Crypto available on local files, or choose **Open JSON** in the panel and select the projection. Confirm the institution ID, as-of date and full projection revision. If loading fails, check those files and regenerate from the verified original. All outputs are sensitive plaintext. Opening a file never refreshes the findings.

- Search text, case-local IDs or directly linked names and IDs. Filter by type, then sort by name, type or ID. Select **Researcher** and press Enter on a result. Use the ID to distinguish same-name people. Follow a role to its unit or a listed contact relationship to a call, cycle and programme. **University directory** returns to the filtered list.
- **Export matches CSV** writes the displayed rows in order. Reset first for the whole directory. **Export researcher CSV** writes the selected person, their roles and listed calls, plus linked cycles, programmes, units and ancestor units regardless of filters. It carries selectedResearcher on every row. A call retains its space-separated contact IDs even when other contacts are outside the export. References in filtered CSV can also point outside the selected rows.
- Choose a private download location. Import all columns as text to preserve IDs and date strings. Formula-like cells have a protective apostrophe. Unknown interval endpoints read unknown. Blank unrelated fields do not apply. Counts and missing links describe only this file. An unknown role end does not establish current employment. A contact does not prove supervision or availability. Cycle dates are neither asserted deadlines nor evidence of open recruitment.

### Projection contract

`aois-dossier/1` contains schema, revision, asOf from the run, institution ID, name, country and findings sorted by original record ID. Findings preserve id, kind and only the [listed fields](../../scripts/dossiers.py) for units, people, roles, programmes, cycles and opportunities. Researcher IDs survive name changes. No run metadata beyond asOf, private profile, assessment, coverage state, sources, evidence, claims or funding records are included. Names and titles are untrusted text and can themselves contain sensitive information. Use the original research graph to inspect evidence and dates before any decision.

The revision is SHA-256 over the projection without revision, using the canonical storage encoding (sorted keys, compact ASCII-escaped JSON and one final newline). Python and the browser check this digest. It identifies the visible data only. Changes to excluded records may leave it unchanged. It cannot authenticate the file, establish freshness or certify source accuracy. The JSON, HTML and CSV all carry this same revision.

## Review evidence and dates

Choose this more sensitive export only for a private review. Use the same approved graph and path checks as above. Review the actual free text and links for sensitive content before exporting. Use new filenames for both outputs.

```sh
python3 -B scripts/aois.py --json dossier --evidence "$GRAPH" "$JSON"
python3 -B scripts/aois.py --json panel "$JSON" "$HTML"
```

Open either view offline and confirm **Projection revision** and **As of**. Filter calls by status and sort by earliest recorded deadline or title. Open a call for all its claims and those on its cycle, including multiple deadlines and declared funding. Follow a contact to read route-specific availability. Expand **Supports**, **Refutes** or **Evidence** to read exact passages with their locator, lineage, observation dates, language and reading depth. **Claims, history & supporting records** includes events and grants even without a call. Clicking an external source leaves the offline view. Check the destination and authorization first.

### Reading the snapshot

- **Actionable** is conservative triage on the run date. Each opening statement must agree on open. It and every relevant deadline must be verified that day with full issuer or delegated evidence retrieved that day and usable original and resolved links. An earlier capture requires review. Dates must be consistent with the cycle, route and effective dates. At least one explicit future deadline is required. This rule uses no assumed shelf life. The snapshot never advances with the device clock.
- **Historical** identifies ended cycles or verified closure on the snapshot date without conflicting opening evidence. A historical event, grant, listed contact or availability statement cannot establish an opening, funding adequacy or eligibility.
- **Uncertain** includes absent, stale, disputed and conflicting evidence, upcoming calls, different deadline dates or timezones, same-day or passed deadlines and missing deadlines even on rolling calls. A passed milestone alone cannot establish that the entire call closed. Inspect the separate process claims. Dates remain date-only with no inferred time or timezone. Recheck the actual issuer before acting. Age measures calendar days to the snapshot date.
- Coverage concerns mapped units in this file only. Every unit counts once. All checks must be checked to count as inspected. An exclusively blocked unit without unfinished pages also counts as accounted for. Missing or mixed checks, pending work, pagination, an empty map or a nonempty queue force partial coverage. Otherwise gaps qualify the coverage label. Map confidence remains unknown. Even a fully checked file cannot establish exhaustive discovery.

### Data and privacy

`aois-dossier/2` extends the directory with role evidence, opportunity funding references, workflow, unfinished work as a boolean, calls and [allowlisted evidence rows](../../scripts/dossiers.py). It includes claims, history, funding terms, grant, project and output context, coverage and referenced provenance. It omits identity decisions, private profile and run identifiers, queue entries, cursor values, free-text run scope, author and investigator lists. The viewer accepts HTTP(S) links with conventional ASCII domain names, alphabetic suffixes, optional decimal ports 1–65535 without leading zeros and readable multilingual or UTF-8 escaped paths. It withholds the entire original or resolved URL for unsupported addresses, including numeric and internationalized hosts, queries, fragments, malformed escapes, hidden controls or dot segments. A withheld link cannot establish actionable status. Review those in the accepted graph. Paths, passages, gap descriptions, identifiers and other displayed text can still be sensitive. Neither validation nor a digest authenticates source content.

**Export evidence CSV** includes the full view regardless of filters. Join references by case-local IDs, split ID lists on spaces and distinguish row kinds, including assessment and missing coverage rows. Read columns as text. Nulls read unknown, withheld links are unavailable and blank fields may be unrelated or empty lists. Directory and researcher CSV exports keep their original relationship-only scope. The digest covers the projected data. Python and the browser check the digest and recompute call assessments. Keep the original private research revision for recovery.
