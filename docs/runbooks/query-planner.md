# I07 · Plan one university offline

Use the approved commit and Python 3.10+. This command only creates private JSON. The Norway pack is the sole supported source map. Its hosts, terminology, free allowances and access conditions still need verification. Never substitute it for another country. A target preference or planned query grants no permission to contact a provider.

## Rehearse without a CV

From the AOIS resource root, choose a fresh private directory outside Git. These examples use a fictional university.

```sh
D=$(mktemp -d)
cp tests/fixtures/interests-example.json "$D/input.json"
python3 -B scripts/aois.py plan --offline start --country no \
  --institution "Example University" --budget 4 \
  "$D/input.json" "$D/first.aois-plan.json"
```

Record the printed revision privately. It hashes canonical JSON using the I04 digest. The file contains private inputs, including source references. Keep the whole file out of provider requests. For an actual case use either an [I04 interest request](field-vocabulary.md) or an [I05 scope export](profile-intake.md) from the current approved profile revision. Verify target, country and preferences manually. The institution field takes a short, unambiguous label. Each university gets its own plan. A scope selects its route groups and pins the shared wording. An interest request includes all eight groups. Use an optional private I04 field file with `--pack`.

## Read the plan

The preview is for review. Map the institution before using dependent queries in a later investigation. Look up each preview task by ID in `tasks`. Interpret every task within `inputs.institution` and the named source. Keep institution filters separate from phrases. Retain the source family’s authority and limitations, including uncertain delegation.

| Family | How to interpret it |
| --- | --- |
| institution | Inspect the entire scoped source, including staff without vacancies or publications. Check all three pack languages. |
| text | Independent topic or academic unit phrase. Follow reason → expansion query ID → reasons → concept paths → original seed and source. No required intersection with a job title, region or second topic. |
| topic | One OpenAlex topic ID and institution filter per mapping. The language code und denotes an identifier. Resolve missing IDs before this pass. |
| route | One role or funding phrase per applicable source and language. Follow the route name to route_checks. Check support separately. |
| history | All periods for sources supporting history, plus prior-cycle route phrases. Look for publication affiliations, supervision, projects, appointments and past notices. Old calls remain historical. |

Inspect `review_tasks`, `resolve_affiliation`, `gaps`, and the expansion’s review list, held queries and one-hop frontier. Unmapped and overlong phrases remain in the expansion. Every active phrase is at most 12 words and 120 characters. Local translations need verification. Keep plausible and uncertain leads. A small preview interleaves branches without deleting the rest.

If reviewed identifiers exist, supply a private `--bindings` JSON file. The following identifiers and references are fictional. Multiple mappings per concept are allowed. The planner checks shape and scope only. Independently verify work-level affiliations and current appointments.

```json
{
  "institution": "Example University",
  "affiliation": {"id": "I123", "reference": "fixture-institution"},
  "topics": {"vision": [{"id": "T12", "reference": "fixture-topic"}]}
}
```

Preserve the previous version and create a new plan for changed inputs, newly mapped concepts, revised resources or resolved IDs. Reconcile results explicitly. Tasks are scoped by the input and pack hashes.

## Record progress and resume

Budget is a cumulative count of offline page attempts for one plan, starting at zero or higher. Each submitted row consumes one slot, including a failure. The first example provides four slots. An exhausted plan retains its queue. No live quotas are reserved. Check shared provider limits, costs, authority and endpoint access separately before any future authorized retrieval. Unknown costs block metered work.

For a synthetic rehearsal use the printed revision as REV. This command increases the ceiling without recording any work.

```sh
python3 -B scripts/aois.py plan --offline resume --expected "$REV" --budget 6 \
  "$D/first.aois-plan.json" "$D/second.aois-plan.json"
```

To record a fictional page, prepare a private submission like the following. Replace both placeholders from the second plan and its printed revision.

```json
{
  "revision": "SECOND_REVISION",
  "results": [{
    "task": "TASK_ID_FROM_PROGRESS_PREVIEW", "cursor": null,
    "status": "partial", "next": "page-2", "observed": "2026-01-02",
    "reference": "fixture-observation-1", "results": ["lead-a", "lead-b"], "gap": null
  }],
  "retry": []
}
```

```sh
python3 -B scripts/aois.py plan --offline resume --expected "$SECOND_REVISION" \
  --submission "$D/page.aois-results.json" \
  "$D/second.aois-plan.json" "$D/third.aois-plan.json"
```

- Copy the exact task ID and cursor from the previous preview. Submit each at most once per batch. A higher budget applies only to the next preview. Omitting it keeps the prior ceiling.
- Use dated observation references and retain every lead ID. In future investigations link to the [source ledger](source-registry.md) and [research records](research-records.md) for provider, access, filters, period, lineage and evidence. A receipt cannot prove a claim.
- Use done with result IDs and null next and gap. Use partial with a fresh next cursor and null gap. The next page goes to the queue tail. Blocked and empty require a gap, null next and no results. They retain the last cursor until a later submission lists their IDs in retry. Never treat an empty response as proof of absence.
- The planner reconstructs the plan and replays all batches. A mismatched revision, changed pack, impossible page transition or invalid result fails before publication. Every output needs a new path. Keep the latest accepted revision with the active owner. A hash checks a selected snapshot and cannot detect a newer copy elsewhere.
- For [handoff](handoff.md) attach the reviewed JSON and supporting records to the private checkpoint and verify the revision before resuming. Even an empty queue leaves coverage partial pending evidence review. Planning never creates a watch.
