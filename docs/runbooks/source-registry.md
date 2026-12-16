# I06 · Offline source registry

Use the same approved commit on every client. I06 prepares a checklist and audits recorded observations. It has no network operations or scheduling. The initial pack covers Norway only. No institution, person, project or opportunity has been investigated by this step.

## Inspect without searching

From the AOIS resource root run

```sh
python3 -B scripts/aois.py sources --offline --country no
```

The blank baseline contains 20 source entries and three language checks per entry. All 60 are unresolved. English, Norwegian Bokmål and Norwegian Nynorsk are review targets. No translation or page availability is assumed. The count measures planned checks, never universities or opportunities. Add concrete instances for every relevant directory, unit, portal and filter scope. This can increase the denominator.

The [registry](../../config/sources/registry.json) separates retrieval providers and I01 readiness checks from source families, authority, permitted interpretations and traversal guidance. The [country pack](../../config/countries/no.json) records candidate hosts and hints, review gaps, language variants, route sources and questions to verify. The eight routes cover doctoral, joint and industrial pathways, Master's and thesis work, research jobs, teaching and combined assistantships, funding, visiting arrangements and later careers. Keep people and institutional mapping independent of vacancy routes. Terms are discovery suggestions. Preserve original titles without assigning legal equivalence.

The source list draws on [Plan §6](../architecture/implementation-plan-v2.2.md) and the Norway scope of [legacy task 07](../archive/implementation-blueprint-v1.md). Its authorship date is not a provider verification date. No external sources were checked for this release. Names and candidate domains are unverified leads. Derive an actual entry point only from inspected evidence in a later authorized run. Never infer an API from a product name.

## Save a blank ledger or audit a private copy

Use unique paths outside Git on a restricted private volume. These commands create two new JSON files. They need no CV, API key, account or institution.

```sh
python3 -B scripts/aois.py sources --offline --country no --output "$LEDGER"
python3 -B scripts/aois.py sources --offline --country no --ledger "$LEDGER" --output "$AUDIT"
```

Keep the ledger and its audit together. The ledger pins both resources by SHA-256. The audit pins the ledger by its canonical JSON hash. A different pack needs a new ledger and explicit reconciliation. Attach both JSON files to the [I10 handoff](handoff.md) and record the country version if transferring an authorized investigation. This CLI cannot change an accepted checkpoint.

## Recording observations later

Keep a separate private ledger per investigation scope. Use a copy and retain all previous observations. In a future authorized run, fill scope with the investigation reference and include the following fields in the generated ledger. This example uses a fictional directory and shows a blocked operation without touching any site.

```json
{
  "scope": "fictional-run-1",
  "instances": {
    "arts": {"source": "staff", "url": "https://example.org/staff", "original": null}
  },
  "access": {},
  "observations": [
    {
      "instance": "arts", "language": "nb", "observed": "2026-01-02",
      "provider": "native", "status": "budget_unknown", "reference": "gap-1",
      "pages": 0, "cursor": null, "filters": [], "years": null,
      "gap": "Free allowance not established", "access_reference": null,
      "delegation_reference": null
    }
  ]
}
```

- **Instances** use stable lowercase IDs. Preserve the actual source URL without credentials or signed parameters. For a mirror or archive, original points to the upstream instance. For delegated HR it points to the official employer entry. Leave an unknown origin null. Circular references fail. Multiple copies with the same root cannot establish independent corroboration. A known upstream link alone cannot establish delegation.
- **Access** maps a check ID to dated evidence. Use the actual I01 surface, instance, provider, checked and valid_through dates, reference to allowance evidence, terms_reference, positive integer free_units, unit, incremental_spend_usd of 0 and gap_review. The latter is null except for Apify, which requires an audited gap reference. Store the observed reset time, permit conditions, host limits, licence and retention details with the evidence. Never store secrets. An example shape using synthetic values follows below.
- **Observations** are in chronological order per instance and language. Link reference to a private research observation or failed-attempt record. Use the actual provider, filters, year range, page count, safe next cursor and outstanding gap. Every inspected page or empty result requires a matching dated access_reference. Record delegation_reference only with evidence of a delegated listing linked from the employer.
- **Status** must be inspected, partial, blocked, unavailable, language_gap, missing_years, terms_unknown, budget_unknown, rate_limited, failed, empty or retired. Only inspected can omit a gap. It requires positive pages and no remaining cursor. Report partial for unfinished pagination. Keep unsuccessful checks visible even when another route works.

```json
{
  "fixture_access": {
    "instance": "arts", "provider": "native", "surface": "local-a",
    "checked": "2026-01-02", "valid_through": "2026-01-02",
    "reference": "fixture-allowance", "terms_reference": "fixture-permissions",
    "free_units": 1, "unit": "request", "incremental_spend_usd": 0, "gap_review": null
  }
}
```

The audit links all attempts by zero-based index and shows the latest state. An inspected mirror remains a mirror, a grant remains a project signal and archived evidence remains historical. Recheck the issuer, dates, attachments, application status and linked processes separately. A row is scoped to its exact instance, language and filters. Even zero unresolved rows cannot prove exhaustive coverage.

## Remaining gate

Follow the [I01 protocol](tool-readiness.md) only after live activity is authorized. Confirm actual endpoint ownership, language coverage, terms, allowed methods and current free access for each client and provider. Stop on unknown costs. I06 checks the shape and dates of submitted evidence. It cannot authenticate it, reserve shared quota, establish current availability or permit a single request. The [I07 planner](query-planner.md) tracks offline page budgets and resumption. Never treat a ledger, CLI invocation or pack as permission to begin research.

### Reusable academic wording

The shared registry provides English route phrases independently of any country selection. The offline catalog combines those phrases with the selected pack's local wording. Keep broad terms alongside paid, salaried, scholarship and assistantship variants. An employment notice may list remuneration exclusively in its body or an attachment. Look for funding separately from the title. Record any newly encountered term with its original language and source. Shared phrases are starting points, never a complete list of local titles or current calls.
