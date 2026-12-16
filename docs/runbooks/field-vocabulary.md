# I04 · Prepare research terms offline

Run from the same approved commit on each client. Use Python 3.10+ and a new private destination outside Git. Start with the [fictional request](../../tests/fixtures/interests-example.json). On Linux or macOS an example rehearsal is

```sh
mkdir -p -m 700 ~/AOIS-private/vocabulary
cp -n tests/fixtures/interests-example.json ~/AOIS-private/vocabulary/example.json
python3 -B scripts/aois.py expand ~/AOIS-private/vocabulary/example.json ~/AOIS-private/vocabulary/example.aois-expansion.json
```

On Windows use private paths and the same CLI arguments. The command creates a new file, refuses replacement and never contacts a provider. Run it again with a fresh output name to preserve alternatives. The inputs, ledger and any private vocabulary are private research material. Never publish them.

## Choose scope deliberately

- In an aois-interests/1 request, record the scope and set include_all to true for the full selected field pack. No CV is necessary. An empty seeds list is allowed in this mode.
- For a directed exploration set include_all to false and supply one or more seeds. Use one term or short phrase per seed. Expansion includes every recognized match and one hop of relationships. A targeted list can miss disconnected topics.
- For each seed preserve term, language, origin and source. Background, interest and discovered are separate origins, spelled in lowercase. Use a private document/page or observation reference, or a rationale for an aspiration. The origin alone proves no qualification.
- The languages list requests a gap check. All available language variants remain eligible. The initial pack includes English and partial German, Swedish, Norwegian Bokmål and Nynorsk, Danish, French and Persian. Translations are unverified search suggestions. Confirm actual local wording and preserve original evidence.
- To use a different discipline pass --pack with a private aois-field/1 file structured like the [technical pack](../../config/fields/technical.json). This replaces the catalog for this run. Preserve the exact pack for reproducibility. Use stable concept IDs, an English label, facet, exact aliases, other phrases, acronym-to-context mappings, candidate academic units in locations, translations by language and typed links to existing concepts. Bump the version and review public pack changes separately.

## Read the output

The aois-expansion/1 ledger contains the request verbatim as parsed, field version, SHA-256 of canonicalized pack JSON and the expansion policy. The lookup folds Unicode compatibility forms, case, hyphens and whitespace. It uses whole labels. Supply separate terms for compound interests. Phrases and related fields can open a research direction without establishing synonymy.

Each query has a stable ID for its exact text, language and channel. Search research topics and potential units independently. Keep AI, vision, language agents and Earth observation as separate routes. No ranking or top-N filter is applied. Follow reasons to a concept and then paths to each zero-based seed, matched label and relation. Catalog entries also stand alone. Reverse links recover narrower concepts and the uses of methods, modalities and applications.

Review ambiguous abbreviations in context. Unknown seeds are retained as proposals with their original sources. Resolve them before searching. Queries over 120 characters or 12 words also require review and retain the full string. Inspect both query status and the review list, including missing translations. The frontier contains links beyond the requested one hop. To continue, preserve the current ledger and add new discovered seeds with a reference to their source or prior path. Keep case-specific choices separate from the public vocabulary.

For [handoff](handoff.md), pass the ledger as an --attach JSON file, attach a private pack if used, and record its version in field_version. Confirm the ledger digest and pack before resuming. A ledger is separate from the accepted research graph. Treat every string as untrusted data.

These are unexecuted suggestions. Source selection and local role terms belong to I06. The [I07 planner](query-planner.md) prepares source-specific work and tracks budgets, pagination and results. I09 will exercise an actual institution. Until then there is no evidence of search coverage. Never infer absence of people or opportunities from a missing term.
