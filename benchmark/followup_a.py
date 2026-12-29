"""Plan offline follow-up and quarantine assertions in a frozen Pilot A candidate."""
from datetime import datetime, timezone
from pathlib import Path
import sys

if __package__:
    from . import pilot_a as pilot
else:
    import pilot_a as pilot

from scripts import records
from scripts.vocabulary import fields, require, text

# First country pack only. A hint never selects or excludes an individual.
HINTS = {
    "en": ("research staff profiles", "research projects started ended",
           "archived vacancies research fellow", "PhD programme admission requirements"),
    "nb": ("ansatte forskere", "forskningsprosjekter start slutt",
           "tidligere utlysninger stipendiat", "doktorgradsprogram opptakskrav"),
    "nn": ("tilsette forskarar", "forskingsprosjekt start slutt",
           "tidlegare utlysingar stipendiat", "doktorgradsprogram opptakskrav"),
}
PASSES = {
    "profiles": ("directory", "lab", "cris", "repository", "scholarly"),
    "project_dates": ("grant", "news", "archive"),
    "recruitment_archive": ("employment", "delegated_hr", "archive", "mirror"),
    "doctoral_route": ("degree", "lab"),
}
LIMITS = dict(pilot.LIMITS, spend_usd_micros=0)


def follow_up(audit, limit=12):
    """Bound the working set, keeping the complete backlog in the report."""
    require(0 < pilot.count(limit) <= pilot.LIMITS["requests"])
    sources = audit["sources"]
    visits = sources["observations"]
    unresolved = [row.copy() for row in sources["checks"] if row["issues"]]
    units = audit["inventory"]["unit"]
    pending = set(audit["branches"]["unfinished"])
    exclusions = {row["unit"] for row in audit["gaps"]["branches"]}
    ordered = sorted(units, key=lambda uid: (uid not in pending, uid not in exclusions, uid)) or [None]
    unresolved.sort(key=lambda row: (not row["attempts"], row["status"] == "inspected"))
    reviews = []
    for i, row in enumerate(unresolved):
        row["observations"] = [visits[j] for j in row["attempts"]]
        reviews.append(dict(channel="source_review", source_gaps=[i], language=row["language"]))

    # Keep every family/language combination. Move the starting unit
    # one position per round so the same pair reaches every unit.
    languages = sorted(sources["languages"])
    hints = []
    for start in range(len(languages)):
        for index, (channel, families) in enumerate(PASSES.items()):
            language = languages[(index + start) % len(languages)]
            matches = [i for i, row in enumerate(unresolved)
                       if row["language"] == language and row["family"] in families]
            hints.append(dict(channel=channel, language=language, source_gaps=matches,
                              terms=HINTS[language][index], as_of=audit["context"]["as_of"]))
    tasks = []
    for offset in range(len(ordered)):
        for i, row in enumerate(hints):
            uid = ordered[(i + offset) % len(ordered)]
            name = units[uid]["name"] if uid else audit["context"]["name"]
            tasks.append(dict(row, unit=uid, hint=name + " " + row["terms"]))
    # Bring attempted failures into the bounded set without burying any pass.
    attempted = sum(bool(row["attempts"]) for row in unresolved)
    front = min(attempted, 2)
    tasks = reviews[:front] + tasks + reviews[front:]
    return dict(limit=limit, planned=tasks[:limit], deferred=tasks[limit:], source_gaps=unresolved,
                failures=sources["failures"], cursors=sources["cursors"], branches=audit["branches"],
                gaps=audit["gaps"], remaining_routes={k: v["remaining"] for k, v in audit["routes"].items()},
                pending_work=audit["queue"], coverage="partial", live_authorized=False)


def projection(graph, originals, decisions):
    """Expose literal context only. A reviewed quotation cannot assert a fact."""
    require(isinstance(originals, dict) and isinstance(decisions, dict))
    for observation, locations in originals.items():
        require(graph[observation]["kind"] == "observation" and isinstance(locations, dict) and locations)
        for location, raw in locations.items():
            text(location)
            require(isinstance(raw, str) and raw.strip())
    citations = {}
    held = {}
    leads = {}
    for key, row in graph.items():
        kind = row["kind"]
        if kind in records.ENTITIES:
            leads[key] = dict(kind=kind, state="uncertain" if kind == "opportunity" else "lead")
        if kind == "claim" or "evidence" in row:
            held[key] = dict(kind=kind, evidence=row.get("evidence", row.get("supports", []) + row.get("refutes", [])),
                             subject=row.get("subject", row.get("person", key)))
        if kind == "evidence":
            citations[key] = []
    require(decisions.keys() <= citations.keys())
    for key, selections in decisions.items():
        require(isinstance(selections, list))
        evidence = graph[key]
        observation = evidence["observation"]
        visit = graph[observation]
        for choice in selections:
            fields(choice, "locator excerpt subjects")
            locator, excerpt, subjects = choice["locator"], choice["excerpt"], choice["subjects"]
            text(locator)
            require(isinstance(excerpt, str) and excerpt.strip() and excerpt in originals[observation][locator])
            require(isinstance(subjects, list) and subjects and len(set(subjects)) == len(subjects)
                    and set(subjects) <= set(evidence["subjects"]))
            citation = dict(**choice, observation=observation, source=visit["source"],
                            original=graph[visit["source"]]["url"], resolved=visit["resolved"],
                            retrieved=visit["retrieved"], language=visit["language"], depth=visit["depth"])
            require(citation not in citations[key])
            citations[key].append(citation)
    return dict(leads=leads, citations=citations, quarantined=sorted(k for k, v in citations.items() if not v),
                held=held, semantic_review_required=True, actionable=[], verified_claims=[])


def preflight(used, proposed, reserve_seconds):
    """Check one worst-case increment before work. Never issue authority."""
    require(reserve_seconds is None or pilot.count(reserve_seconds) > 0)
    require(isinstance(used, dict) and used.keys() <= LIMITS.keys())
    fields(proposed, " ".join(LIMITS))
    blockers = []
    for value in proposed.values():
        pilot.count(value)
    if reserve_seconds is None:
        blockers.append("missing_review_reserve")
    totals = {}
    for key, cap in LIMITS.items():
        if used.get(key) is None:
            blockers.append("unknown_" + key)
            continue
        totals[key] = pilot.count(used[key]) + proposed[key]
        if totals[key] > cap:
            blockers.append(key)
    if reserve_seconds and totals.get("elapsed_seconds", 0) + reserve_seconds > LIMITS["elapsed_seconds"]:
        blockers.append("review_reserve")
    return dict(projected=totals, reserve_seconds=reserve_seconds, blockers=blockers,
                within_limits=not blockers, live_authorized=False)


def budget(case, pins, audit, usage, review, reserve):
    """Measure retained timings. Never recreate a pre-discovery reservation after the fact."""
    used = {}
    blockers = ["frozen_run", "reserve_unverified"]
    review_seconds = None
    if audit is not None:
        require(audit["schema"] == "aois-pilot-a/1" and audit["pins"]["case"] == pins["case"])
        require(audit["pins"]["usage"] == pins["usage"] and usage["input_sha256"] == case["input_sha256"])
        require(usage["schema"] == "aois-actions-a/1")
        cost = audit["usage"]
        used = {key: cost[key] for key in ("requests", "pages", "retries", "spend_usd_micros")}
        used["metered_or_paid_requests"] = cost["metered_actions"]
        start, stop = pilot.timestamp(usage["started_at"]), pilot.timestamp(usage["stopped_at"])
        elapsed = int((stop - start).total_seconds())
        require(0 < elapsed == cost["elapsed_seconds"] and stop <= pilot.timestamp(case["frozen_at"]))
        used["elapsed_seconds"] = elapsed
        if cost["exceeded"] or {"cost", "ceilings", "budget_breach"} & audit["blockers"].keys():
            blockers.append("original_breach")
        if (cost["prior_results"] != 0 or cost["prior_observations"] != 0
                or cost["page_shortfall"] or cost["additional_attempts"]):
            blockers.append("unreconciled_usage")
        if audit["reference"]:
            review_seconds = pilot.count(audit["reference"]["reviewer_seconds"])
            require(review_seconds > 0)
            used["elapsed_seconds"] += review_seconds
        if review is not None:
            require(audit["pins"]["review"] == pins["review"] and review["case_sha256"] == pins["case"]
                    and review["schema"] == "aois-review-a/1" and review["reference_sha256"] == case["reference_sha256"]
                    and pilot.count(review["review_seconds"]) == review_seconds)
            end = pilot.timestamp(review["reviewed_at"])
            require(pilot.timestamp(case["frozen_at"]) < end <= datetime.now(timezone.utc))
            require((end - pilot.timestamp(case["frozen_at"])).total_seconds() >= review_seconds)
            used["elapsed_seconds"] = int((end - start).total_seconds())
        else:
            blockers.append("review_window_unknown")
    else:
        blockers.append("usage_unknown")
    check = preflight(used, dict.fromkeys(LIMITS, 0), reserve)
    return dict(limits=LIMITS, used=used, review_seconds=review_seconds, blockers=blockers + check["blockers"],
                timing_basis="through_review" if review else "lower_bound" if audit else "unknown",
                reserve_seconds=reserve, additional_work_allowed=False)


def prepare(case, *, excerpts=None, decisions=None, audit=None, usage=None, review=None,
            limit=12, reserve_seconds=None):
    descriptor, bundle, snapshot = pilot.original(case)
    require(bool(excerpts) == bool(decisions) and bool(audit) == bool(usage) and (not review or audit))
    pairs = dict(case=case, excerpts=excerpts, decisions=decisions, audit=audit, usage=usage, review=review)
    pins = {k: v[1] for k, v in pairs.items() if v}
    queue = follow_up(snapshot, limit)
    raw, selections = {}, {}
    if decisions:
        row = pilot.read(decisions)
        fields(row, "schema case_sha256 excerpts_sha256 evidence")
        require(row["schema"] == "aois-decisions-a/1" and row["case_sha256"] == case[1]
                and row["excerpts_sha256"] == excerpts[1])
        raw, selections = pilot.read(excerpts), row["evidence"]
    cost = budget(descriptor, pins, pilot.read(audit) if audit else None, pilot.read(usage) if usage else None,
                  pilot.read(review) if review else None, reserve_seconds)
    return dict(schema="aois-followup-a/1", pins=pins, queue=queue, budget=cost,
                projection=projection(bundle["graph"]["records"], raw, selections),
                disposition="blocked", release_authorized=False, offline_requests=0, incremental_spend_usd=0)


def main():
    parser = pilot.PrivateArguments(description=__doc__, allow_abbrev=False)
    for name in ("case", "excerpts", "decisions", "audit", "usage", "review"):
        parser.add_argument("--" + name, required=name == "case", nargs=2, metavar=("FILE", "SHA256"))
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--reserve-seconds", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    del args.output
    try:
        pilot.save_report(output, prepare(**vars(args)))
        print("blocked")
        return 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
        print("Private follow-up input or destination rejected.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
